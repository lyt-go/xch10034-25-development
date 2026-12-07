<template>
  <section class="page mailing-page" data-testid="mailing-workbench">
    <header class="page-head">
      <div>
        <h2>联合寄送续办</h2>
        <p class="page-desc">
          年报投递失败后，按联防联合寄送件续办：重开原寄件批次，为每个联防单位生成可逐个核销的续办凭证，
          每个联防单位限发一次同版材料；无联防单位的地区本轮无件可寄且不产生寄件。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="reopen-batch" type="button" :disabled="busy" @click="onReopen">
          重开整批续办
        </button>
        <button class="btn" type="button" :disabled="busy" @click="load">刷新</button>
      </div>
    </header>

    <p v-if="message" class="mail-message" :class="messageOk ? 'ok' : 'error-text'" data-testid="mail-message">
      {{ message }}
    </p>

    <template v-if="detail">
      <!-- 批次信息 -->
      <article class="batch-card" data-testid="batch-card">
        <div class="batch-head">
          <h3>{{ detail.batch.批次编号 }} · {{ detail.batch.材料名称 }}</h3>
          <span class="batch-status" :data-status="detail.batch.status">{{ detail.batch.status }}</span>
        </div>
        <dl class="batch-meta">
          <div><dt>材料版本</dt><dd>{{ detail.batch.材料版本 }}</dd></div>
          <div><dt>发起秘书</dt><dd>{{ detail.batch.发起秘书 }}</dd></div>
          <div><dt>发起日期</dt><dd>{{ detail.batch.发起日期 }}</dd></div>
          <div><dt>可续办联防单位</dt><dd>{{ detail.eligible_units }} 个</dd></div>
        </dl>
        <p class="batch-desc">{{ detail.batch.备注说明 }}</p>
        <div class="voucher-summary">
          <span v-for="(count, status) in detail.voucher_summary" :key="status" class="summary-chip" :data-status="status">
            {{ status }}：{{ count }}
          </span>
        </div>
      </article>

      <!-- 无联防单位提示：本轮无件可寄且不产生寄件 -->
      <p v-if="detail.no_org_units.length" class="no-org-banner" data-testid="no-org-banner">
        本轮无件可寄：{{ detail.no_org_units.join('、') }} 没有联防单位，续办不产生寄件与附件。
      </p>

      <!-- 寄件清单 -->
      <h3 class="section-title">原批次寄件清单</h3>
      <div class="table-scroll"><table class="data-table">
        <thead>
          <tr>
            <th>单位名称</th><th>联防组织</th><th>投递状态</th><th>原始地址</th><th>当前地址</th>
            <th>原寄件编号</th><th>签收件</th><th>续办操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in detail.items" :key="item.id" :data-testid="`item-row-${item.id}`" :data-status="String(item.status)">
            <td>{{ item.单位名称 }}</td>
            <td>{{ item.联防组织 || '—（无联防单位）' }}</td>
            <td>{{ item.投递状态 }}</td>
            <td>{{ item.原始地址 || '—' }}</td>
            <td>{{ item.当前地址 || '—' }}</td>
            <td>{{ item.原寄件编号 || '—' }}</td>
            <td class="signoff-cell">{{ item.签收件 || '—' }}</td>
            <td class="row-actions">
              <button
                v-if="!item.是否已投递 && item.联防组织"
                class="link" type="button"
                :data-testid="`address-btn-${item.id}`"
                @click="openAddress(item)"
              >
                补登地址
              </button>
              <span v-else-if="!item.联防组织" class="muted-text">无件可寄</span>
              <span v-else class="muted-text">已投递·保留原地址与签收件</span>
            </td>
          </tr>
        </tbody>
      </table></div>

      <!-- 续办凭证（逐个联防单位核销） -->
      <h3 class="section-title">寄送续办凭证（按联防单位逐个核销）</h3>
      <div v-if="!detail.vouchers.length" class="empty-block" data-testid="voucher-empty">
        尚未重开续办，暂无续办凭证。点击右上角「重开整批续办」生成。
      </div>
      <div v-else class="table-scroll"><table class="data-table">
        <thead>
          <tr>
            <th>凭证编号</th><th>联防组织 / 单位</th><th>凭证状态</th><th>续办地址</th>
            <th>原寄件 / 新寄件</th><th>收发登记</th><th>签收件</th><th>核销操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="voucher in detail.vouchers" :key="voucher.id" :data-testid="`voucher-row-${voucher.id}`" :data-status="String(voucher.status)">
            <td>{{ voucher.凭证编号 }}</td>
            <td>{{ voucher.联防组织 }}<br /><span class="muted-text">{{ voucher.单位名称 }}</span></td>
            <td><span class="voucher-status" :data-status="voucher.status">{{ voucher.status }}</span></td>
            <td>{{ voucher.续办地址 || '—' }}</td>
            <td>
              <div>原：{{ voucher.原寄件编号 || '无（首轮未发件）' }}</div>
              <div>新：{{ voucher.新寄件编号 || '—' }}</div>
            </td>
            <td class="signoff-cell">{{ voucher.收发登记 || '—' }}</td>
            <td class="signoff-cell">{{ voucher.签收件 || '—' }}</td>
            <td class="row-actions voucher-actions">
              <template v-if="voucher.status === '待续办'">
                <button class="link" type="button" :data-testid="`issue-${voucher.id}`" @click="onIssue(voucher)">
                  确认发一次
                </button>
                <button
                  v-if="voucher.原寄件编号"
                  class="link" type="button"
                  :data-testid="`trace-${voucher.id}`"
                  @click="onTrace(voucher)"
                >
                  查询原寄件
                </button>
              </template>
              <template v-else-if="voucher.status === '已发件' || voucher.status === '关联旧件'">
                <button class="link" type="button" :data-testid="`receipt-${voucher.id}`" @click="openNote(voucher, 'receipt')">
                  登记本站收发
                </button>
                <button class="link" type="button" :data-testid="`signoff-${voucher.id}`" @click="openNote(voucher, 'signoff')">
                  补寄签认
                </button>
              </template>
              <span v-else class="muted-text">已核销完成</span>
            </td>
          </tr>
        </tbody>
      </table></div>
    </template>

    <!-- 地址补登弹窗 -->
    <div v-if="addressTarget" class="modal-backdrop" data-testid="address-modal">
      <form class="modal" @submit.prevent="submitAddress">
        <h3>补登地址 · {{ addressTarget.单位名称 }}</h3>
        <p class="muted-text">仅作用于未投递件；已投递材料保留当时地址与签收件。</p>
        <label class="create-field">
          <span>当前地址</span>
          <input v-model="addressValue" data-testid="address-input" required placeholder="补登该联防单位收发地址" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="addressTarget = null">取消</button>
          <button class="btn primary" data-testid="address-submit" type="submit" :disabled="busy">确认补登</button>
        </div>
      </form>
    </div>

    <!-- 收发登记 / 签认弹窗 -->
    <div v-if="noteTarget" class="modal-backdrop" data-testid="note-modal">
      <form class="modal" @submit.prevent="submitNote">
        <h3>{{ noteMode === 'receipt' ? '本站收发登记' : '补寄签认' }} · {{ noteTarget.联防组织 }}</h3>
        <p class="muted-text">凭原寄送续办凭证 {{ noteTarget.凭证编号 }} 登记本站收发并完成补寄签认。</p>
        <label class="create-field">
          <span>{{ noteMode === 'receipt' ? '收发登记内容' : '签认回执内容' }}</span>
          <textarea v-model="noteValue" :data-testid="noteMode === 'receipt' ? 'receipt-input' : 'signoff-input'" rows="3" required></textarea>
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="noteTarget = null">取消</button>
          <button class="btn primary" :data-testid="noteMode === 'receipt' ? 'receipt-submit' : 'signoff-submit'" type="submit" :disabled="busy">
            确认{{ noteMode === 'receipt' ? '登记' : '签认' }}
          </button>
        </div>
      </form>
    </div>

    <footer class="page-foot">
      <span>联合寄送续办工作台 · 跨境联防收发登记</span>
      <span v-if="!messageOk" class="error-text"></span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import {
  fetchBatchDetail,
  issueVoucher,
  reopenBatch,
  signoffVoucher,
  supplementAddress,
  registerStationReceipt,
  traceOriginal,
  type BatchDetail,
  type MailingItem,
  type RenewalVoucher,
} from '@/api/backend-service'

// 当前系统只有一个年报寄送批次；多批次时可由路由参数传入。
const BATCH_ID = 1

const detail = ref<BatchDetail | null>(null)
const busy = ref(false)
const message = ref('')
const messageOk = ref(true)

const addressTarget = ref<MailingItem | null>(null)
const addressValue = ref('')
const noteTarget = ref<RenewalVoucher | null>(null)
const noteValue = ref('')
const noteMode = ref<'receipt' | 'signoff'>('receipt')

function setMessage(ok: boolean, text: string) {
  messageOk.value = ok
  message.value = text
}

async function load() {
  try {
    detail.value = await fetchBatchDetail(BATCH_ID)
  } catch (error) {
    setMessage(false, error instanceof Error ? error.message : '续办数据读取失败')
  }
}

async function run(handler: () => Promise<{ ok: boolean; message: string }>) {
  busy.value = true
  try {
    const result = await handler()
    setMessage(result.ok, result.message)
    await load()
  } catch (error) {
    setMessage(false, error instanceof Error ? error.message : '操作失败')
  } finally {
    busy.value = false
  }
}

function onReopen() {
  void run(() => reopenBatch(BATCH_ID))
}

function openAddress(item: MailingItem) {
  addressTarget.value = item
  addressValue.value = String(item.当前地址 ?? '')
}

async function submitAddress() {
  if (!addressTarget.value) return
  const target = addressTarget.value
  const value = addressValue.value
  addressTarget.value = null
  await run(() => supplementAddress(Number(target.id), value))
}

function onIssue(voucher: RenewalVoucher) {
  void run(() => issueVoucher(Number(voucher.id)))
}

function onTrace(voucher: RenewalVoucher) {
  void run(() => traceOriginal(Number(voucher.id)))
}

function openNote(voucher: RenewalVoucher, mode: 'receipt' | 'signoff') {
  noteTarget.value = voucher
  noteMode.value = mode
  noteValue.value = ''
}

async function submitNote() {
  if (!noteTarget.value) return
  const target = noteTarget.value
  const mode = noteMode.value
  const value = noteValue.value
  noteTarget.value = null
  await run(() =>
    mode === 'receipt'
      ? registerStationReceipt(Number(target.id), value)
      : signoffVoucher(Number(target.id), value),
  )
}

onMounted(load)
</script>

<style scoped>
.batch-card { background: #fff; border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; margin-bottom: 14px; }
.batch-head { display: flex; justify-content: space-between; align-items: center; }
.batch-head h3 { margin: 0; font-size: 16px; }
.batch-status { padding: 2px 10px; border-radius: 999px; background: #eef2ff; color: #3730a3; font-size: 12px; }
.batch-meta { display: flex; flex-wrap: wrap; gap: 24px; margin: 10px 0 6px; }
.batch-meta dt { font-size: 12px; color: var(--muted); }
.batch-meta dd { margin: 2px 0 0; font-size: 13px; }
.batch-desc { color: var(--muted); font-size: 12px; margin: 4px 0 10px; }
.voucher-summary { display: flex; gap: 8px; flex-wrap: wrap; }
.summary-chip { font-size: 12px; padding: 2px 8px; border-radius: 6px; background: #f1f5f9; }
.no-org-banner { background: #fffbeb; border: 1px solid #fde68a; color: #92400e; padding: 8px 12px; border-radius: 8px; font-size: 13px; }
.section-title { font-size: 14px; margin: 18px 0 8px; }
.muted-text { color: var(--muted); font-size: 12px; }
.signoff-cell { max-width: 220px; font-size: 12px; }
.voucher-actions { flex-direction: column; align-items: flex-start; gap: 4px; }
.voucher-status { padding: 2px 8px; border-radius: 6px; font-size: 12px; background: #f1f5f9; }
.voucher-status[data-status='已签认'] { background: #dcfce7; color: #166534; }
.voucher-status[data-status='已发件'] { background: #dbeafe; color: #1e40af; }
.voucher-status[data-status='关联旧件'] { background: #fef3c7; color: #92400e; }
.mail-message.ok { color: #166534; }
.empty-block { background: #fff; border: 1px dashed var(--border); border-radius: 8px; padding: 20px; text-align: center; color: var(--muted); font-size: 13px; }
textarea { width: 100%; box-sizing: border-box; border: 1px solid var(--border); border-radius: 6px; padding: 8px; font-family: inherit; }
</style>
