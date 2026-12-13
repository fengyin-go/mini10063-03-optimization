"""仪器排程领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class InstrumentService(BaseModuleService):
    MODULE = "instrument"
    ENTITY = "仪器"
    OPERATION_TERM = "排程仪器"
    ACTION_HOLD = None
    LIST_FIELDS = ["仪器编号", "仪器名称", "所在实验室", "可用时段", "当前占用", "管理员", "备注"]
    REQUIRED_FIELDS = ["仪器编号", "仪器名称", "所在实验室"]
    STATUS_ORDER = ["空闲", "已排程", "运行中", "已停用"]
    ACTION_RULES = {"排程仪器": "已排程", "开始运行": "运行中", "停用仪器": "已停用"}
    NEGATIVE_ACTIONS = ["停用仪器"]
