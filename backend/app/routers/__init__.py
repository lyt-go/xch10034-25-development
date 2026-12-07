"""业务路由汇总：固定业务路径先注册，通用模块动态路由兜底。"""
from __future__ import annotations

from app.routers import mailing, resource

# mailing 含 /api/mailing/* 固定路径，必须排在动态 /api/{module} 之前。
ROUTERS = [mailing, resource]
