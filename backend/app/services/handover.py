"""交接记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class HandoverService(BaseModuleService):
    MODULE = "handover"
    ENTITY = "交接单"
    OPERATION_TERM = "发起交接"
    ACTION_HOLD = None
    LIST_FIELDS = ["交接单号", "样本编号", "交出人", "接收人", "交接时间", "交接内容", "备注"]
    REQUIRED_FIELDS = ["交接单号", "样本编号", "交出人"]
    STATUS_ORDER = ["待交接", "已交接", "已确认", "已撤回"]
    ACTION_RULES = {"发起交接": "已交接", "确认接收": "已确认", "撤回交接": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回交接"]
