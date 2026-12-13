"""留样管理领域服务：留样位置互斥，到期判定按留样期限，处置必须先有销毁批准。"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from app.services.base import BaseModuleService, as_int, is_date
from app.store import store

CODE_RE = re.compile(r"^RETA-\d{4}$")


class RetainService(BaseModuleService):
    MODULE = "retain"
    ENTITY = "留样"
    KEY_FIELD = "留样编号"
    LIST_FIELDS = ["留样编号", "样本编号", "留样量", "留样位置", "留样期限", "管理人", "备注"]
    REQUIRED_FIELDS = ["留样编号", "样本编号", "留样量", "留样期限"]
    STATUS_ORDER = ["待留样", "已留样", "已到期", "已处置"]
    ACTION_RULES = {"办理留样": "已留样", "标记到期": "已到期", "处置留样": "已处置"}
    ALLOWED_FROM = {
        "办理留样": ("待留样",),
        "标记到期": ("已留样",),
        "处置留样": ("已到期",),
    }
    NEGATIVE_ACTIONS = ("标记到期",)

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("留样编号") or "").strip()):
            return "留样编号必须写成 RETA- 加四位数字"
        sample = store.find_by("sample", "样本编号", values.get("样本编号"))
        if sample is None:
            return f"样本编号 {values.get('样本编号')} 没有登记过"
        if sample.get("status") not in ("已接收", "检测中", "已归档"):
            return f"样本 {sample['样本编号']} 当前为「{sample.get('status')}」，不能留样"
        if as_int(values.get("留样量"), 0) <= 0:
            return "留样量必须是大于 0 的整数"
        if not is_date(values.get("留样期限")):
            return "留样期限必须写成 2027-05-12 这样的日期"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "留样编号" in values and str(values["留样编号"]) != entry["留样编号"]:
            return "留样编号是下游引用键，不能改"
        if "样本编号" in values and str(values["样本编号"]) != entry["样本编号"]:
            return "留样对应的样本不能改"
        if "留样量" in values and as_int(values["留样量"], 0) <= 0:
            return "留样量必须是大于 0 的整数"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "办理留样":
            slot = str(entry.get("留样位置") or values.get("留样位置") or "").strip()
            if not slot:
                return "办理留样前必须先填留样位置"
            if not str(entry.get("管理人") or values.get("管理人") or "").strip():
                return "办理留样前必须先填管理人"
            return self._slot_problem(slot, entry["id"])
        if action == "标记到期":
            if str(entry.get("留样期限") or "") > date.today().isoformat():
                return f"留样期限 {entry.get('留样期限')} 还没到，不能标记到期"
            return None
        if action == "处置留样":
            approved = [
                row["销毁单号"] for row in store.rows("dispose")
                if row.get("样本编号") == entry["样本编号"]
                and row.get("status") in ("已批准", "已销毁")
            ]
            if not approved:
                return f"样本 {entry['样本编号']} 还没有已批准的销毁单，留样不能处置"
            return None
        return None

    def _slot_problem(self, slot: str, exclude_id: Any) -> str | None:
        for row in store.rows("retain"):
            if row["id"] == exclude_id:
                continue
            if row.get("status") not in ("待留样", "已留样"):
                continue
            if str(row.get("留样位置") or "") == slot:
                return f"留样位置 {slot} 已被留样 {row['留样编号']} 占用"
        return None
