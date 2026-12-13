"""样本销毁领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DisposeService(BaseModuleService):
    MODULE = "dispose"
    ENTITY = "销毁单"
    OPERATION_TERM = "批准销毁"
    ACTION_HOLD = None
    LIST_FIELDS = ["销毁单号", "样本编号", "销毁方式", "销毁数量", "申请人", "审批结论", "备注"]
    REQUIRED_FIELDS = ["销毁单号", "样本编号", "销毁方式"]
    STATUS_ORDER = ["待审批", "已批准", "已销毁", "已驳回"]
    ACTION_RULES = {"批准销毁": "已批准", "执行销毁": "已销毁", "驳回销毁": "已驳回"}
    NEGATIVE_ACTIONS = ["驳回销毁"]
