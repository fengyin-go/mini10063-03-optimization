"""样本登记领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SampleService(BaseModuleService):
    MODULE = "sample"
    ENTITY = "样本"
    OPERATION_TERM = "接收样本"
    ACTION_HOLD = None
    LIST_FIELDS = ["样本编号", "任务编号", "样本类型", "采集时间", "采样人", "保存条件", "备注"]
    REQUIRED_FIELDS = ["样本编号", "任务编号", "样本类型"]
    STATUS_ORDER = ["待接收", "已接收", "检测中", "已归档"]
    ACTION_RULES = {"接收样本": "已接收", "开始检测": "检测中", "归档样本": "已归档"}
    NEGATIVE_ACTIONS = []
