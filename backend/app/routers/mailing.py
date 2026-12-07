"""联合寄送续办路由：批次/寄件/续办凭证的查询与续办动作。

固定业务路径，须在通用资源动态路由 /{module} 之前注册。
路由层不做业务判断，全部状态流转交给 MailingService。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.schemas import ActionResult, AddressPayload, NotePayload
from app.services.mailing import mailing_service

router = APIRouter(prefix="/api/mailing", tags=["联合寄送续办"])


def _result(payload: tuple[dict[str, Any] | None, str]) -> ActionResult:
    entry, message = payload
    if entry is None:
        return ActionResult(ok=False, message=message, entry=None)
    return ActionResult(ok=True, message=message, entry=entry)


@router.get("/batches")
def list_batches() -> dict[str, Any]:
    return {"items": mailing_service.list_batches()}


@router.get("/batches/{batch_id}")
def batch_detail(batch_id: int) -> dict[str, Any]:
    detail = mailing_service.batch_detail(batch_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"寄送批次 {batch_id} 不存在或已归档")
    return detail


@router.get("/items")
def list_items(batch_no: str | None = None) -> dict[str, Any]:
    return {"items": mailing_service.list_items(batch_no)}


@router.get("/vouchers")
def list_vouchers(batch_no: str | None = None) -> dict[str, Any]:
    return {"items": mailing_service.list_vouchers(batch_no)}


@router.post("/items/{item_id}/address", response_model=ActionResult)
def supplement_address(item_id: int, payload: AddressPayload) -> ActionResult:
    return _result(mailing_service.supplement_address(item_id, payload.address))


@router.post("/batches/{batch_id}/reopen", response_model=ActionResult)
def reopen_batch(batch_id: int) -> ActionResult:
    return _result(mailing_service.reopen_batch(batch_id))


@router.post("/vouchers/{voucher_id}/issue", response_model=ActionResult)
def issue_voucher(voucher_id: int) -> ActionResult:
    return _result(mailing_service.issue_voucher(voucher_id))


@router.post("/vouchers/{voucher_id}/trace-original", response_model=ActionResult)
def trace_original(voucher_id: int) -> ActionResult:
    return _result(mailing_service.trace_original(voucher_id))


@router.post("/vouchers/{voucher_id}/station-receipt", response_model=ActionResult)
def station_receipt(voucher_id: int, payload: NotePayload) -> ActionResult:
    return _result(mailing_service.register_station_receipt(voucher_id, payload.note))


@router.post("/vouchers/{voucher_id}/signoff", response_model=ActionResult)
def signoff(voucher_id: int, payload: NotePayload) -> ActionResult:
    return _result(mailing_service.confirm_supplement_signoff(voucher_id, payload.note))
