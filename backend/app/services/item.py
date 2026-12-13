"""检测项目领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ItemService(BaseModuleService):
    MODULE = "item"
    ENTITY = "检测项目"
    OPERATION_TERM = "开始检测"
    ACTION_HOLD = None
    LIST_FIELDS = ["项目编号", "样本编号", "项目名称", "方法编号", "检测人", "预计工时", "备注"]
    REQUIRED_FIELDS = ["项目编号", "样本编号", "项目名称"]
    STATUS_ORDER = ["待检测", "检测中", "已出值", "已复测"]
    ACTION_RULES = {"开始检测": "检测中", "登记数值": "已出值", "发起复测": "已复测"}
    NEGATIVE_ACTIONS = []
