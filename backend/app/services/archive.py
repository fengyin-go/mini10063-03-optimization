"""归档单领域服务：归档前必须已有签发报告，调阅与退回都要留下登记。"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from app.services.base import BaseModuleService, is_date
from app.store import store

CODE_RE = re.compile(r"^ARCH-\d{4}$")


class ArchiveService(BaseModuleService):
    MODULE = "archive"
    ENTITY = "归档单"
    KEY_FIELD = "归档单号"
    LIST_FIELDS = ["归档单号", "课题编号", "归档内容", "归档位置", "归档人", "归档时间", "备注"]
    REQUIRED_FIELDS = ["归档单号", "课题编号", "归档内容"]
    STATUS_ORDER = ["待归档", "已归档", "已调阅", "已退回"]
    ACTION_RULES = {"执行归档": "已归档", "登记调阅": "已调阅", "退回归档": "已退回"}
    ALLOWED_FROM = {
        "执行归档": ("待归档",),
        "登记调阅": ("已归档",),
        "退回归档": ("已调阅",),
    }
    NEGATIVE_ACTIONS = ("退回归档",)
    TOUCHED_MODULES = ("report",)

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("归档单号") or "").strip()):
            return "归档单号必须写成 ARCH- 加四位数字"
        project = store.find_by("project", "课题编号", values.get("课题编号"))
        if project is None:
            return f"课题编号 {values.get('课题编号')} 没有登记过"
        open_orders = [
            row["归档单号"] for row in store.rows("archive")
            if row.get("课题编号") == project["课题编号"] and row.get("status") == "待归档"
        ]
        if open_orders:
            return f"课题 {project['课题编号']} 已有待归档的归档单 {'、'.join(open_orders)}"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "归档单号" in values and str(values["归档单号"]) != entry["归档单号"]:
            return "归档单号是下游引用键，不能改"
        if "课题编号" in values and str(values["课题编号"]) != entry["课题编号"]:
            return "归档单绑定的课题不能改"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "执行归档":
            if not str(entry.get("归档位置") or values.get("归档位置") or "").strip():
                return "执行归档前必须先填归档位置"
            if not str(entry.get("归档人") or values.get("归档人") or "").strip():
                return "执行归档前必须先填归档人"
            if str(entry.get("归档时间") or "") and not is_date(entry.get("归档时间")):
                return "归档时间必须写成 2026-03-20 这样的日期"
            signed = [
                row["报告编号"] for row in store.rows("report")
                if row.get("课题编号") == entry["课题编号"] and row.get("status") == "已签发"
            ]
            if not signed:
                return f"课题 {entry['课题编号']} 还没有已签发的报告，不能执行归档"
            return None
        if action == "登记调阅":
            if len(str(remark or "").strip()) < 4:
                return "登记调阅必须写明不少于四个字的调阅人与用途"
            return None
        if action == "退回归档":
            if len(str(remark or "").strip()) < 4:
                return "退回归档必须写明不少于四个字的退回原因"
            return None
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        if action == "执行归档":
            entry["归档人"] = str(entry.get("归档人") or values.get("归档人") or "")
            entry["归档位置"] = str(entry.get("归档位置") or values.get("归档位置") or "")
            entry["归档时间"] = str(entry.get("归档时间") or "") or date.today().isoformat()
            for row in store.rows("report"):
                if row.get("课题编号") != entry["课题编号"]:
                    continue
                if row.get("status") != "已签发":
                    continue
                row["备注"] = f"{row.get('备注') or ''}｜已随 {entry['归档单号']} 归档".strip("｜")
        elif action == "登记调阅":
            entry["备注"] = f"{entry.get('备注') or ''}｜调阅：{remark}".strip("｜")
        elif action == "退回归档":
            entry["备注"] = f"{entry.get('备注') or ''}｜退回：{remark}".strip("｜")
