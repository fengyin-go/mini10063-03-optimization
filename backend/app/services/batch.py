"""检测批次领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class BatchService(BaseModuleService):
    MODULE = "batch"
    ENTITY = "检测批次"
    OPERATION_TERM = "开始批次"
    ACTION_HOLD = None
    LIST_FIELDS = ["批次编号", "仪器编号", "批次数量", "开始时间", "结束时间", "操作人", "备注"]
    REQUIRED_FIELDS = ["批次编号", "仪器编号", "批次数量"]
    STATUS_ORDER = ["待开始", "运行中", "已完成", "已中止"]
    ACTION_RULES = {"开始批次": "运行中", "完成批次": "已完成", "中止批次": "已中止"}
    NEGATIVE_ACTIONS = []
