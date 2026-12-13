"""方法版本领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class MethodService(BaseModuleService):
    MODULE = "method"
    ENTITY = "方法"
    OPERATION_TERM = "发布方法"
    ACTION_HOLD = None
    LIST_FIELDS = ["方法编号", "方法名称", "版本号", "适用范围", "维护人", "生效日期", "备注"]
    REQUIRED_FIELDS = ["方法编号", "方法名称", "版本号"]
    STATUS_ORDER = ["草稿", "已发布", "已停用", "已替代"]
    ACTION_RULES = {"发布方法": "已发布", "停用方法": "已停用", "替代方法": "已替代"}
    NEGATIVE_ACTIONS = ["停用方法"]
