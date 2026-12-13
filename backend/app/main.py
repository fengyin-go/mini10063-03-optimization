"""实验室样本流转台 后端服务入口。

启动：uvicorn app.main:app --host 127.0.0.1 --port 8020
健康检查：GET /api/health
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import ROUTERS
from app.services.chain import module_snapshots
from app.store import store

app = FastAPI(title="实验室样本流转台", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, object]:
    """健康检查：确认服务已经监听、示例数据已经就绪。"""
    return {"ok": True, "app": settings.app_name, "modules": len(store.module_names())}


@app.get("/api/overview")
def overview() -> dict[str, object]:
    """运营概览：把各业务模块的待处理量汇总成看板卡片。"""
    return store.overview()


@app.get("/api/modules")
def modules() -> dict[str, object]:
    """各模块状态汇总：每个模块在各状态下的记录数与异常量。"""
    return {"modules": module_snapshots()}


# 资源路由含 /api/{module}，必须放在 health / overview / modules 之后注册，
# 否则固定路径会被动态路径抢先匹配。
for module in ROUTERS:
    app.include_router(module.router)
