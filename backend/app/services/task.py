"""采样任务领域服务：派发要占用课题经费额度，完成要求样本数量收齐。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import (
    BaseModuleService,
    SAMPLE_UNIT_COST,
    as_float,
    as_int,
    is_date,
)
from app.store import store

CODE_RE = re.compile(r"^TASK-\d{4}(-\d{2})?$")


class TaskService(BaseModuleService):
    MODULE = "task"
    ENTITY = "采样任务"
    KEY_FIELD = "任务编号"
    LIST_FIELDS = ["任务编号", "课题编号", "采样地点", "采样数量", "计划日期", "执行人", "备注"]
    REQUIRED_FIELDS = ["任务编号", "课题编号", "采样地点", "采样数量", "计划日期"]
    STATUS_ORDER = ["待派发", "已派发", "已完成", "已取消"]
    ACTION_RULES = {"派发任务": "已派发", "完成任务": "已完成", "取消任务": "已取消"}
    ALLOWED_FROM = {
        "派发任务": ("待派发",),
        "完成任务": ("已派发",),
        "取消任务": ("待派发", "已派发"),
    }
    NEGATIVE_ACTIONS = ("取消任务",)
    TOUCHED_MODULES = ("project",)

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("任务编号") or "").strip()):
            return "任务编号必须写成 TASK- 加四位数字，可带两位序号"
        project = store.find_by("project", "课题编号", values.get("课题编号"))
        if project is None:
            return f"课题编号 {values.get('课题编号')} 没有登记过"
        if project.get("status") not in ("已立项", "执行中"):
            return f"课题 {project['课题编号']} 当前为「{project.get('status')}」，不能派生采样任务"
        if as_int(values.get("采样数量"), 0) <= 0:
            return "采样数量必须是大于 0 的整数"
        if not is_date(values.get("计划日期")):
            return "计划日期必须写成 2026-05-12 这样的日期"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "任务编号" in values and str(values["任务编号"]) != entry["任务编号"]:
            return "任务编号是下游引用键，不能改"
        if "课题编号" in values and str(values["课题编号"]) != entry["课题编号"]:
            return "任务所属课题不能改，采样数量请重新登记任务"
        if "采样数量" in values and as_int(values["采样数量"], 0) <= 0:
            return "采样数量必须是大于 0 的整数"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "派发任务":
            if not str(entry.get("执行人") or "").strip():
                return "派发前必须先指定执行人"
            return self._quota_problem(entry)
        if action == "完成任务":
            planned = as_int(entry.get("采样数量"), 0)
            collected = store.count_by("sample", 任务编号=entry["任务编号"])
            if collected < planned:
                return f"任务计划采样 {planned} 份，已登记 {collected} 份，还差 {planned - collected} 份"
            return None
        if action == "取消任务" and entry.get("status") == "已派发":
            collected = store.count_by("sample", 任务编号=entry["任务编号"])
            if collected:
                return f"任务下已登记 {collected} 份样本，需先处置样本才能取消任务"
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        project = store.find_by("project", "课题编号", entry.get("课题编号"))
        if project is None:
            return
        if action == "派发任务":
            project["备注"] = f"{project.get('备注') or ''}｜已派发 {entry['任务编号']}".strip("｜")
        elif action == "取消任务":
            project["备注"] = f"{project.get('备注') or ''}｜{entry['任务编号']} 已取消".strip("｜")

    def _quota_problem(self, entry: dict[str, Any]) -> str | None:
        """派发时把本任务计入课题额度；额度不足则拒绝并给出缺口。"""
        project = store.find_by("project", "课题编号", entry.get("课题编号"))
        if project is None:
            return f"课题编号 {entry.get('课题编号')} 没有登记过"
        budget = as_float(project.get("经费额度"), 0)
        committed = 0
        for row in store.rows("task"):
            if row.get("课题编号") != entry["课题编号"]:
                continue
            if row.get("status") not in ("已派发", "已完成"):
                continue
            committed += as_int(row.get("采样数量"), 0)
        needed = (committed + as_int(entry.get("采样数量"), 0)) * SAMPLE_UNIT_COST
        if needed > budget:
            return (
                f"课题 {project['课题编号']} 经费额度 {budget:.0f} 元，"
                f"已派发 {committed} 份加上本任务 {entry.get('采样数量')} 份需 {needed:.0f} 元，"
                f"超出 {needed - budget:.0f} 元"
            )
        return None
