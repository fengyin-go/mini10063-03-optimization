"""留样管理领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RetainService(BaseModuleService):
    MODULE = "retain"
    ENTITY = "留样"
    OPERATION_TERM = "办理留样"
    ACTION_HOLD = None
    LIST_FIELDS = ["留样编号", "样本编号", "留样量", "留样位置", "留样期限", "管理人", "备注"]
    REQUIRED_FIELDS = ["留样编号", "样本编号", "留样量"]
    STATUS_ORDER = ["待留样", "已留样", "已到期", "已处置"]
    ACTION_RULES = {"办理留样": "已留样", "标记到期": "已到期", "处置留样": "已处置"}
    NEGATIVE_ACTIONS = []
