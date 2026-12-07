import { fetchJson, request } from './client'
import { moduleMeta } from '@/data/modules'
import type { ActionResult, EntryRow, OverviewResult, PageResult } from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

// ── 联合寄送续办（年报投递失败后按联防联合寄送件续办）──

export type MailingBatch = {
  id: number
  status: string
  批次编号: string
  材料名称: string
  材料版本: string
  关联总结: string
  发起秘书: string
  发起日期: string
  备注说明: string
  [field: string]: string | number | boolean
}

export type MailingItem = {
  id: number
  status: string
  批次编号: string
  单位名称: string
  联防组织: string
  投递状态: string
  原始地址: string
  当前地址: string
  原寄件编号: string
  签收件: string
  是否已投递: boolean
  续办说明: string
  [field: string]: string | number | boolean
}

export type RenewalVoucher = {
  id: number
  status: string
  凭证编号: string
  批次编号: string
  材料名称: string
  材料版本: string
  单位名称: string
  联防组织: string
  关联寄件id: number
  原寄件编号: string
  续办地址: string
  新寄件编号: string
  签收件: string
  收发登记: string
  处理方式: string
  [field: string]: string | number | boolean
}

export type BatchDetail = {
  batch: MailingBatch
  items: MailingItem[]
  vouchers: RenewalVoucher[]
  eligible_units: number
  no_org_units: string[]
  delivered_units: string[]
  voucher_summary: Record<string, number>
}

async function mailingAction(path: string, body?: Record<string, string>): Promise<ActionResult> {
  const response = await request(`/api/mailing${path}`, {
    method: 'POST',
    body: JSON.stringify(body ?? {}),
  })
  return await response.json()
}

export async function fetchBatchDetail(batchId: number): Promise<BatchDetail> {
  return fetchJson<BatchDetail>(`/api/mailing/batches/${batchId}`)
}

export const supplementAddress = (itemId: number, address: string) =>
  mailingAction(`/items/${itemId}/address`, { address })

export const reopenBatch = (batchId: number) => mailingAction(`/batches/${batchId}/reopen`)

export const issueVoucher = (voucherId: number) => mailingAction(`/vouchers/${voucherId}/issue`)

export const traceOriginal = (voucherId: number) =>
  mailingAction(`/vouchers/${voucherId}/trace-original`)

export const registerStationReceipt = (voucherId: number, note: string) =>
  mailingAction(`/vouchers/${voucherId}/station-receipt`, { note })

export const signoffVoucher = (voucherId: number, note: string) =>
  mailingAction(`/vouchers/${voucherId}/signoff`, { note })
