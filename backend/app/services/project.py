"""课题登记领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ProjectService(BaseModuleService):
    MODULE = "project"
    ENTITY = "课题"
    OPERATION_TERM = "提交立项"
    ACTION_HOLD = None
    LIST_FIELDS = ["课题编号", "课题名称", "委托单位", "负责人", "起止日期", "经费额度", "备注"]
    REQUIRED_FIELDS = ["课题编号", "课题名称", "委托单位"]
    STATUS_ORDER = ["草稿", "已立项", "执行中", "已结题"]
    ACTION_RULES = {"提交立项": "已立项", "开始执行": "执行中", "结题课题": "已结题"}
    NEGATIVE_ACTIONS = []
