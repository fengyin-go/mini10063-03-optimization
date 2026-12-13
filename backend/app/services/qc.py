"""质控记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class QcService(BaseModuleService):
    MODULE = "qc"
    ENTITY = "质控记录"
    OPERATION_TERM = "判定在控"
    ACTION_HOLD = None
    LIST_FIELDS = ["质控编号", "项目编号", "质控品批号", "质控结果", "判定结论", "操作人", "备注"]
    REQUIRED_FIELDS = ["质控编号", "项目编号", "质控品批号"]
    STATUS_ORDER = ["待判定", "在控", "失控", "已处理"]
    ACTION_RULES = {"判定在控": "在控", "判定失控": "失控", "处理失控": "已处理"}
    NEGATIVE_ACTIONS = []
