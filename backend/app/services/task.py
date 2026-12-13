"""采样任务领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TaskService(BaseModuleService):
    MODULE = "task"
    ENTITY = "采样任务"
    OPERATION_TERM = "派发任务"
    ACTION_HOLD = None
    LIST_FIELDS = ["任务编号", "课题编号", "采样地点", "采样数量", "计划日期", "执行人", "备注"]
    REQUIRED_FIELDS = ["任务编号", "课题编号", "采样地点"]
    STATUS_ORDER = ["待派发", "已派发", "已完成", "已取消"]
    ACTION_RULES = {"派发任务": "已派发", "完成任务": "已完成", "取消任务": "已取消"}
    NEGATIVE_ACTIONS = []
