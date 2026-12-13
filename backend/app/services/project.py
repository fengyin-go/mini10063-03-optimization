"""课题登记领域服务：立项派生采样任务，结题要求下游采样与报告全部收口。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService, append_row, as_float, date_range
from app.store import store

CODE_RE = re.compile(r"^PROJ-\d{4}$")


class ProjectService(BaseModuleService):
    MODULE = "project"
    ENTITY = "课题"
    KEY_FIELD = "课题编号"
    LIST_FIELDS = ["课题编号", "课题名称", "委托单位", "负责人", "起止日期", "经费额度", "备注"]
    REQUIRED_FIELDS = ["课题编号", "课题名称", "委托单位", "负责人", "起止日期", "经费额度"]
    STATUS_ORDER = ["草稿", "已立项", "执行中", "已结题"]
    ACTION_RULES = {"提交立项": "已立项", "开始执行": "执行中", "结题课题": "已结题"}
    ALLOWED_FROM = {
        "提交立项": ("草稿",),
        "开始执行": ("已立项",),
        "结题课题": ("执行中",),
    }
    TOUCHED_MODULES = ("task",)

    def validate_create(self, values: dict[str, Any]) -> str | None:
        code = str(values.get("课题编号") or "").strip()
        if not CODE_RE.match(code):
            return "课题编号必须写成 PROJ- 加四位数字"
        if as_float(values.get("经费额度"), -1) <= 0:
            return "经费额度必须是不小于 0 的正数金额"
        if date_range(values.get("起止日期")) is None:
            return "起止日期必须写成 2026-03-01~2026-12-31 这样的区间"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "课题编号" in values and str(values["课题编号"]) != entry["课题编号"]:
            return "课题编号是下游引用键，立项前也不能改"
        if "经费额度" in values and as_float(values["经费额度"], -1) <= 0:
            return "经费额度必须是不小于 0 的正数金额"
        if "起止日期" in values and date_range(values["起止日期"]) is None:
            return "起止日期必须写成 2026-03-01~2026-12-31 这样的区间"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action != "结题课题":
            return None
        code = entry["课题编号"]
        open_tasks = [
            row["任务编号"] for row in store.rows("task")
            if row.get("课题编号") == code and row.get("status") in ("待派发", "已派发")
        ]
        if open_tasks:
            return f"课题下还有未收口的采样任务：{'、'.join(open_tasks)}，不能结题"
        open_reports = [
            row["报告编号"] for row in store.rows("report")
            if row.get("课题编号") == code and row.get("status") in ("草稿", "待签发")
        ]
        if open_reports:
            return f"课题下还有未签发的报告：{'、'.join(open_reports)}，不能结题"
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        if action == "提交立项":
            self._derive_first_task(entry)
        elif action == "结题课题":
            entry["备注"] = f"{entry.get('备注') or ''}｜已结题，采样与报告均已收口".strip("｜")

    def _derive_first_task(self, entry: dict[str, Any]) -> None:
        """立项即派生一张待派发的采样任务；重复立项不会派生第二张。"""
        code = entry["课题编号"]
        task_code = f"TASK-{code[-4:]}-01"
        if store.find_by("task", "任务编号", task_code) is not None:
            return
        span = date_range(entry.get("起止日期"))
        append_row(
            "task",
            {
                "任务编号": task_code,
                "课题编号": code,
                "采样地点": f"{entry['委托单位']}现场",
                "采样数量": "1",
                "计划日期": span[0] if span else "",
                "执行人": entry["负责人"],
                "备注": f"由课题 {code} 立项派生，采样地点与数量待负责人补全",
            },
            "待派发",
        )
