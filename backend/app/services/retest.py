"""复测申请领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RetestService(BaseModuleService):
    MODULE = "retest"
    ENTITY = "复测单"
    OPERATION_TERM = "批准复测"
    ACTION_HOLD = None
    LIST_FIELDS = ["复测单号", "结果单号", "复测原因", "复测项目", "申请人", "审批结论", "备注"]
    REQUIRED_FIELDS = ["复测单号", "结果单号", "复测原因"]
    STATUS_ORDER = ["待审批", "已批准", "已驳回", "已完成"]
    ACTION_RULES = {"批准复测": "已批准", "驳回复测": "已驳回", "完成复测": "已完成"}
    NEGATIVE_ACTIONS = ["驳回复测"]
