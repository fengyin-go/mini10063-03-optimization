"""报告签发领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ReportService(BaseModuleService):
    MODULE = "report"
    ENTITY = "报告"
    OPERATION_TERM = "提交签发"
    ACTION_HOLD = None
    LIST_FIELDS = ["报告编号", "课题编号", "报告版本", "签发人", "签发时间", "送达对象", "备注"]
    REQUIRED_FIELDS = ["报告编号", "课题编号", "报告版本"]
    STATUS_ORDER = ["草稿", "待签发", "已签发", "已作废"]
    ACTION_RULES = {"提交签发": "待签发", "签发报告": "已签发", "作废报告": "已作废"}
    NEGATIVE_ACTIONS = ["作废报告"]
