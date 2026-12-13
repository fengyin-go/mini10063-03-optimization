"""试剂领用领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ReagentService(BaseModuleService):
    MODULE = "reagent"
    ENTITY = "试剂领用"
    OPERATION_TERM = "批准领用"
    ACTION_HOLD = None
    LIST_FIELDS = ["领用单号", "试剂名称", "批号", "领用量", "领用人", "有效期至", "备注"]
    REQUIRED_FIELDS = ["领用单号", "试剂名称", "批号"]
    STATUS_ORDER = ["待审批", "已领用", "已归还", "已报废"]
    ACTION_RULES = {"批准领用": "已领用", "归还试剂": "已归还", "报废试剂": "已报废"}
    NEGATIVE_ACTIONS = []
