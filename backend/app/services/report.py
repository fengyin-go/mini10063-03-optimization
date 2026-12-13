"""报告签发领域服务：提交签发要求课题下结果全部通过，签发后同一课题只留一份生效报告。"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from app.services.base import BaseModuleService
from app.store import store

CODE_RE = re.compile(r"^REPO-\d{4}$")
VERSION_RE = re.compile(r"^v\d+$")


class ReportService(BaseModuleService):
    MODULE = "report"
    ENTITY = "报告"
    KEY_FIELD = "报告编号"
    LIST_FIELDS = ["报告编号", "课题编号", "报告版本", "签发人", "签发时间", "送达对象", "备注"]
    REQUIRED_FIELDS = ["报告编号", "课题编号", "报告版本", "送达对象"]
    STATUS_ORDER = ["草稿", "待签发", "已签发", "已作废"]
    ACTION_RULES = {"提交签发": "待签发", "签发报告": "已签发", "作废报告": "已作废"}
    ALLOWED_FROM = {
        "提交签发": ("草稿",),
        "签发报告": ("待签发",),
        "作废报告": ("待签发", "已签发"),
    }
    NEGATIVE_ACTIONS = ("作废报告",)

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("报告编号") or "").strip()):
            return "报告编号必须写成 REPO- 加四位数字"
        project = store.find_by("project", "课题编号", values.get("课题编号"))
        if project is None:
            return f"课题编号 {values.get('课题编号')} 没有登记过"
        if not VERSION_RE.match(str(values.get("报告版本") or "").strip()):
            return "报告版本必须写成 v1、v2 这样的版本号"
        for row in store.rows("report"):
            if row.get("课题编号") == project["课题编号"] and row.get("报告版本") == values.get("报告版本"):
                return f"课题 {project['课题编号']} 已有 {values.get('报告版本')} 版报告，不能重复开版"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "报告编号" in values and str(values["报告编号"]) != entry["报告编号"]:
            return "报告编号是下游引用键，不能改"
        if "课题编号" in values and str(values["课题编号"]) != entry["课题编号"]:
            return "报告所属课题不能改"
        if "报告版本" in values:
            if not VERSION_RE.match(str(values["报告版本"] or "").strip()):
                return "报告版本必须写成 v1、v2 这样的版本号"
            for row in store.rows("report"):
                if row["id"] == entry["id"]:
                    continue
                if row.get("课题编号") == entry["课题编号"] and row.get("报告版本") == values["报告版本"]:
                    return f"课题 {entry['课题编号']} 已有 {values['报告版本']} 版报告"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "提交签发":
            return self._result_gate(entry["课题编号"])
        if action == "签发报告":
            signer = str(entry.get("签发人") or values.get("签发人") or "").strip()
            if not signer:
                return "签发报告必须填写签发人"
            for row in store.rows("report"):
                if row["id"] == entry["id"]:
                    continue
                if row.get("课题编号") == entry["课题编号"] and row.get("status") == "已签发":
                    return (
                        f"课题 {entry['课题编号']} 已有生效报告 {row['报告编号']}，"
                        "需先作废旧版才能签发新版"
                    )
            return None
        if action == "作废报告" and entry.get("status") == "已签发":
            if len(str(remark or "").strip()) < 4:
                return "作废已签发的报告必须写明不少于四个字的作废原因"
            return None
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        if action != "签发报告":
            return
        entry["签发人"] = str(entry.get("签发人") or values.get("签发人") or "")
        entry["签发时间"] = str(values.get("签发时间") or "") or date.today().isoformat()
        entry["备注"] = f"{entry.get('备注') or ''}｜{entry['报告版本']} 版已签发".strip("｜")

    def _result_gate(self, project_code: str) -> str | None:
        """课题 → 采样任务 → 样本 → 检测项目 → 结果单，逐层确认都已收口。"""
        task_codes = {
            row["任务编号"] for row in store.rows("task")
            if row.get("课题编号") == project_code
        }
        sample_codes = {
            row["样本编号"] for row in store.rows("sample")
            if row.get("任务编号") in task_codes
        }
        if not sample_codes:
            return f"课题 {project_code} 下还没有登记样本，无法提交签发"
        item_codes = {
            row["项目编号"] for row in store.rows("item")
            if row.get("样本编号") in sample_codes
        }
        unfinished = [
            row["结果单号"] for row in store.rows("result")
            if row.get("项目编号") in item_codes and row.get("status") in ("待审核", "已退回")
        ]
        if unfinished:
            return f"课题 {project_code} 还有未通过审核的结果单：{'、'.join(unfinished)}，不能提交签发"
        approved = [
            row["结果单号"] for row in store.rows("result")
            if row.get("项目编号") in item_codes and row.get("status") == "已通过"
        ]
        if not approved:
            return f"课题 {project_code} 下没有任何已通过审核的结果单，不能提交签发"
        return None
