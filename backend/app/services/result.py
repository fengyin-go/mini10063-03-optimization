"""结果审核领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ResultService(BaseModuleService):
    MODULE = "result"
    ENTITY = "结果单"
    OPERATION_TERM = "通过审核"
    ACTION_HOLD = None
    LIST_FIELDS = ["结果单号", "项目编号", "检测数值", "单位", "审核人", "审核结论", "备注"]
    REQUIRED_FIELDS = ["结果单号", "项目编号", "检测数值"]
    STATUS_ORDER = ["待审核", "已通过", "已退回", "已复测"]
    ACTION_RULES = {"通过审核": "已通过", "退回结果": "已退回", "发起复测": "已复测"}
    NEGATIVE_ACTIONS = []
