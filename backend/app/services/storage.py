"""存储位置领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class StorageService(BaseModuleService):
    MODULE = "storage"
    ENTITY = "存储位"
    OPERATION_TERM = "办理入库"
    ACTION_HOLD = None
    LIST_FIELDS = ["位置编号", "样本编号", "冷柜编号", "层架位置", "入库人", "入库时间", "备注"]
    REQUIRED_FIELDS = ["位置编号", "样本编号", "冷柜编号"]
    STATUS_ORDER = ["待入库", "在库", "已取出", "已释放"]
    ACTION_RULES = {"办理入库": "在库", "取出样本": "已取出", "释放位置": "已释放"}
    NEGATIVE_ACTIONS = []
