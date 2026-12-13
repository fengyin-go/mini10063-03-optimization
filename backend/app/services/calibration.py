"""设备校准领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class CalibrationService(BaseModuleService):
    MODULE = "calibration"
    ENTITY = "校准记录"
    OPERATION_TERM = "完成校准"
    ACTION_HOLD = None
    LIST_FIELDS = ["校准编号", "仪器编号", "校准项目", "校准结果", "校准人", "下次校准日", "备注"]
    REQUIRED_FIELDS = ["校准编号", "仪器编号", "校准项目"]
    STATUS_ORDER = ["待校准", "已校准", "已超期", "已停用"]
    ACTION_RULES = {"完成校准": "已校准", "标记超期": "已超期", "停用仪器": "已停用"}
    NEGATIVE_ACTIONS = ["停用仪器"]
