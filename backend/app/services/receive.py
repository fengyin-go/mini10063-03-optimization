"""接收单领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ReceiveService(BaseModuleService):
    MODULE = "receive"
    ENTITY = "接收单"
    OPERATION_TERM = "确认接收"
    ACTION_HOLD = None
    LIST_FIELDS = ["接收单号", "样本编号", "接收人", "接收时间", "外观检查", "拒收理由", "备注"]
    REQUIRED_FIELDS = ["接收单号", "样本编号", "接收人"]
    STATUS_ORDER = ["待核验", "已接收", "已拒收", "已补采"]
    ACTION_RULES = {"确认接收": "已接收", "拒收样本": "已拒收", "要求补采": "已补采"}
    NEGATIVE_ACTIONS = []
