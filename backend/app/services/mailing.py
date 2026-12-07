"""联合寄送续办领域服务。

年报投递失败后，经办人按联防联合寄送件续办：为原寄件批次重开续办轮次，
对每个联防单位生成一张可逐个核销的寄送续办凭证。

业务约束：
- 续办签领仅对原寄件批次内“联防组织非空”的单位有效；联防组织为空的单位
  本轮无件可寄，不产生续办凭证、不产生寄件。
- 已投递材料保留当时地址和签收件；后续补地址只解决未投递件，已投递件不再寄。
- 地址补登时旧发件回包可能仍在途，重开处理只能为每个联防单位发出一次有效的
  同版材料：凭证核销一次后不能再发；办事员可恢复未发件，或查得在途旧件。
- 跨境联防工作台用原寄送续办凭证登记本站收发并完成补寄签认。
"""
from __future__ import annotations

from typing import Any

from app.store import store

BATCH_MODULE = "mailing_batch"
ITEM_MODULE = "mailing_item"
VOUCHER_MODULE = "renewal_voucher"

# 凭证状态：待续办 → 已发件 → 已签认；查得旧件走“关联旧件”，不重复发件。
VOUCHER_PENDING = "待续办"
VOUCHER_SENT = "已发件"
VOUCHER_SIGNED = "已签认"
VOUCHER_OLD = "关联旧件"

BATCH_REOPENED = "续办中"
BATCH_DONE = "续办完成"


def _next_id(rows: list[dict[str, Any]]) -> int:
    return max((int(row.get("id", 0)) for row in rows), default=0) + 1


class MailingService:
    """联合寄送批次、寄件与续办凭证的领域服务（状态流转统一在此处）。"""

    # ── 查询 ───────────────────────────────────────────────────────────
    def list_batches(self) -> list[dict[str, Any]]:
        return list(store.rows(BATCH_MODULE))

    def get_batch(self, batch_id: int) -> dict[str, Any] | None:
        return store.find(BATCH_MODULE, batch_id)

    def get_batch_by_no(self, batch_no: str) -> dict[str, Any] | None:
        return next(
            (row for row in store.rows(BATCH_MODULE) if row.get("批次编号") == batch_no),
            None,
        )

    def list_items(self, batch_no: str | None = None) -> list[dict[str, Any]]:
        rows = store.rows(ITEM_MODULE)
        if batch_no:
            rows = [row for row in rows if row.get("批次编号") == batch_no]
        return rows

    def list_vouchers(self, batch_no: str | None = None) -> list[dict[str, Any]]:
        rows = store.rows(VOUCHER_MODULE)
        if batch_no:
            rows = [row for row in rows if row.get("批次编号") == batch_no]
        return rows

    def _find_item(self, item_id: int) -> dict[str, Any] | None:
        return store.find(ITEM_MODULE, item_id)

    def _find_voucher(self, voucher_id: int) -> dict[str, Any] | None:
        return store.find(VOUCHER_MODULE, voucher_id)

    def batch_detail(self, batch_id: int) -> dict[str, Any] | None:
        batch = self.get_batch(batch_id)
        if batch is None:
            return None
        batch_no = batch["批次编号"]
        items = self.list_items(batch_no)
        vouchers = self.list_vouchers(batch_no)
        eligible = [item for item in items if str(item.get("联防组织") or "").strip()]
        no_org = [item for item in items if not str(item.get("联防组织") or "").strip()]
        return {
            "batch": batch,
            "items": items,
            "vouchers": vouchers,
            "eligible_units": len(eligible),
            "no_org_units": [item["单位名称"] for item in no_org],
            "delivered_units": [item["单位名称"] for item in items if item.get("是否已投递")],
            "voucher_summary": self._voucher_summary(vouchers),
        }

    @staticmethod
    def _voucher_summary(vouchers: list[dict[str, Any]]) -> dict[str, int]:
        summary = {VOUCHER_PENDING: 0, VOUCHER_SENT: 0, VOUCHER_SIGNED: 0, VOUCHER_OLD: 0}
        for voucher in vouchers:
            summary[voucher["status"]] = summary.get(voucher["status"], 0) + 1
        return summary

    # ── 地址补登（只解决未投递件，已投递件保留当时地址与签收件）────────
    def supplement_address(self, item_id: int, address: str) -> tuple[dict[str, Any] | None, str]:
        address = (address or "").strip()
        with store.edit_many([ITEM_MODULE]):
            item = self._find_item(item_id)
            if item is None:
                return None, f"寄件 {item_id} 不存在或已归档"
            if not address:
                return None, "补登地址不能为空"
            if item.get("是否已投递"):
                # 已投递材料保留当时地址和签收件，补地址不作用于已投递件。
                return None, "该单位首轮已投递并保留当时地址与签收件，无需补登地址"
            if not str(item.get("联防组织") or "").strip():
                return None, "该单位没有联防组织，本轮无件可寄，补登地址不产生寄件"
            item["当前地址"] = address
            if not str(item.get("原始地址") or "").strip():
                item["原始地址"] = ""  # 甲类：原本无地址，原始地址保持空留痕
            item["续办说明"] = f"{item.get('续办说明', '')}；已补登地址：{address}".strip("；")
            return item, f"单位「{item['单位名称']}」地址已补登，等待续办发件"

    # ── 重开续办：逐个联防单位生成可核销凭证 ──────────────────────────
    def reopen_batch(self, batch_id: int) -> tuple[dict[str, Any] | None, str]:
        with store.edit_many([BATCH_MODULE, ITEM_MODULE, VOUCHER_MODULE]):
            batch = self.get_batch(batch_id)
            if batch is None:
                return None, f"寄送批次 {batch_id} 不存在或已归档"
            batch_no = batch["批次编号"]
            items = self.list_items(batch_no)
            vouchers = self.list_vouchers(batch_no)

            eligible = [
                item for item in items
                if str(item.get("联防组织") or "").strip() and not item.get("是否已投递")
            ]
            no_org = [
                item for item in items
                if not str(item.get("联防组织") or "").strip()
            ]

            existing_keys = {
                (v.get("批次编号"), v.get("联防组织")) for v in vouchers
            }
            created: list[dict[str, Any]] = []
            voucher_rows = store.rows(VOUCHER_MODULE)
            for item in eligible:
                key = (batch_no, item["联防组织"])
                if key in existing_keys:
                    # 已生成过凭证的联防单位不重复发凭证，保证每单位一次有效同版材料。
                    continue
                voucher = {
                    "id": _next_id(voucher_rows),
                    "status": VOUCHER_PENDING,
                    "pending": True,
                    "abnormal": False,
                    "凭证编号": f"RX-{batch_no}-U{item['id']}",
                    "批次编号": batch_no,
                    "材料名称": batch["材料名称"],
                    "材料版本": batch["材料版本"],
                    "单位名称": item["单位名称"],
                    "联防组织": item["联防组织"],
                    "关联寄件id": item["id"],
                    "原寄件编号": item.get("原寄件编号", ""),
                    "续办地址": item.get("当前地址", ""),
                    "新寄件编号": "",
                    "签收件": "",
                    "收发登记": "",
                    "处理方式": "",
                    "备注说明": "原寄送续办凭证：仅对原批次联防组织有效，限发一次同版材料",
                }
                voucher_rows.append(voucher)
                created.append(voucher)

            for item in no_org:
                # 组织为空：本轮无件可寄，不产生凭证、不产生寄件，仅在寄件上留痕。
                if "本轮无件可寄" not in str(item.get("续办说明", "")):
                    item["续办说明"] = (
                        f"{item.get('续办说明', '')}；续办轮次：联防组织为空，本轮无件可寄且不产生寄件"
                    ).strip("；")

            all_vouchers = self.list_vouchers(batch_no)
            if all_vouchers and all(v["status"] == VOUCHER_SIGNED for v in all_vouchers):
                batch["status"] = BATCH_DONE
                batch["pending"] = False
            elif not all_vouchers and not eligible:
                # 没有可续办单位（均已投递或无联防组织）：本轮无件可寄，直接收尾不产生寄件。
                batch["status"] = BATCH_DONE
                batch["pending"] = False
            else:
                batch["status"] = BATCH_REOPENED
                batch["pending"] = True
            batch["abnormal"] = False
            message = (
                f"批次 {batch_no} 已重开续办：为 {len(created)} 个联防单位生成续办凭证"
            )
            if no_org:
                message += f"；{len(no_org)} 个单位无联防组织，本轮无件可寄且不产生寄件"
            if batch["status"] == BATCH_DONE:
                message += "；本轮无待办寄件，批次续办完成"
            return batch, message

    # ── 续办发件：每个联防单位仅一次有效同版材料 ──────────────────────
    def issue_voucher(self, voucher_id: int) -> tuple[dict[str, Any] | None, str]:
        with store.edit_many([BATCH_MODULE, ITEM_MODULE, VOUCHER_MODULE]):
            voucher = self._find_voucher(voucher_id)
            if voucher is None:
                return None, f"续办凭证 {voucher_id} 不存在或已核销归档"
            if voucher["status"] in (VOUCHER_SENT, VOUCHER_SIGNED):
                return None, "该联防单位的同版材料已发出，续办凭证已核销，不能重复发件"
            if voucher["status"] == VOUCHER_OLD:
                return None, "该凭证已关联在途旧件，无需重复发件，可直接登记收发"

            item = self._find_item(int(voucher["关联寄件id"]))
            address = str(voucher.get("续办地址") or (item.get("当前地址") if item else "")).strip()
            if not address:
                return None, (
                    f"单位「{voucher['单位名称']}」尚未登记地址，请先补登地址再续办发件"
                )

            batch_no = voucher["批次编号"]
            new_mail_no = f"{batch_no}-RX-U{item['id']}"
            voucher["status"] = VOUCHER_SENT
            voucher["pending"] = True
            voucher["新寄件编号"] = new_mail_no
            voucher["续办地址"] = address
            voucher["处理方式"] = "续办发件"
            if item is not None:
                item["当前地址"] = address
                item["投递状态"] = "续办已发件"
                item["status"] = "续办发件中"
                item["pending"] = True
                item["abnormal"] = False
            self._refresh_batch(batch_no)
            return voucher, f"已向联防组织「{voucher['联防组织']}」发出一次同版材料（{new_mail_no}），凭证待签认"

    # ── 查得旧件：在途旧发件可查，不重复发件 ──────────────────────────
    def trace_original(self, voucher_id: int) -> tuple[dict[str, Any] | None, str]:
        with store.edit_many([BATCH_MODULE, ITEM_MODULE, VOUCHER_MODULE]):
            voucher = self._find_voucher(voucher_id)
            if voucher is None:
                return None, f"续办凭证 {voucher_id} 不存在或已核销归档"
            original_no = str(voucher.get("原寄件编号") or "").strip()
            if not original_no:
                return None, f"单位「{voucher['单位名称']}」没有关联的原寄件（首轮未发件），应走续办发件"
            if voucher["status"] in (VOUCHER_SENT, VOUCHER_SIGNED):
                return voucher, f"已续办发件，原寄件 {original_no} 仅作留痕查询"
            # 旧发件回包仍在途：查得旧件，凭证挂关联旧件，不再发第二次同版材料。
            voucher["status"] = VOUCHER_OLD
            voucher["pending"] = True
            voucher["处理方式"] = "查得在途旧件"
            item = self._find_item(int(voucher["关联寄件id"]))
            if item is not None:
                item["投递状态"] = "旧件在途可查"
                item["status"] = "在途无响应"
            self._refresh_batch(voucher["批次编号"])
            return voucher, f"已查得单位「{voucher['单位名称']}」关联的原寄件 {original_no}，旧件在途，不重复发件"

    # ── 跨境联防：用原凭证登记本站收发并完成补寄签认 ──────────────────
    def register_station_receipt(
        self, voucher_id: int, receipt_note: str
    ) -> tuple[dict[str, Any] | None, str]:
        receipt_note = (receipt_note or "").strip()
        with store.edit_many([VOUCHER_MODULE]):
            voucher = self._find_voucher(voucher_id)
            if voucher is None:
                return None, f"续办凭证 {voucher_id} 不存在或已核销归档"
            if not receipt_note:
                return None, "本站收发登记内容不能为空"
            voucher["收发登记"] = receipt_note
            return voucher, f"联防组织「{voucher['联防组织']}」本站收发已登记"

    def confirm_supplement_signoff(
        self, voucher_id: int, signoff: str
    ) -> tuple[dict[str, Any] | None, str]:
        signoff = (signoff or "").strip()
        with store.edit_many([BATCH_MODULE, ITEM_MODULE, VOUCHER_MODULE]):
            voucher = self._find_voucher(voucher_id)
            if voucher is None:
                return None, f"续办凭证 {voucher_id} 不存在或已核销归档"
            if voucher["status"] == VOUCHER_SIGNED:
                return None, "该续办凭证已完成补寄签认，不能重复签认"
            if voucher["status"] == VOUCHER_PENDING:
                return None, "凭证尚未发件或未关联旧件，不能签认"
            if not signoff:
                return None, "补寄签认内容不能为空"

            mail_no = voucher.get("新寄件编号") or voucher.get("原寄件编号")
            voucher["status"] = VOUCHER_SIGNED
            voucher["pending"] = False
            voucher["abnormal"] = False
            voucher["签收件"] = signoff
            item = self._find_item(int(voucher["关联寄件id"]))
            if item is not None:
                item["签收件"] = signoff
                item["投递状态"] = "已投递"
                item["status"] = "已投递"
                item["是否已投递"] = True
                item["pending"] = False
                item["abnormal"] = False
            self._refresh_batch(voucher["批次编号"])
            return voucher, f"联防组织「{voucher['联防组织']}」已凭原凭证完成补寄签认（{mail_no}）"

    # ── 批次状态汇总：所有有效凭证签认后整批完成 ──────────────────────
    def _refresh_batch(self, batch_no: str) -> None:
        batch = self.get_batch_by_no(batch_no)
        if batch is None:
            return
        vouchers = self.list_vouchers(batch_no)
        if vouchers and all(v["status"] == VOUCHER_SIGNED for v in vouchers):
            batch["status"] = BATCH_DONE
            batch["pending"] = False
            batch["abnormal"] = False
        else:
            batch["status"] = BATCH_REOPENED
            batch["pending"] = True


mailing_service = MailingService()
