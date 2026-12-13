"""交接记录领域服务：交出人与接收人不能是同一人，确认后责任转移且不可撤回。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService, is_date
from app.store import store

CODE_RE = re.compile(r"^HAND-\d{4}$")


class HandoverService(BaseModuleService):
    MODULE = "handover"
    ENTITY = "交接单"
    KEY_FIELD = "交接单号"
    LIST_FIELDS = ["交接单号", "样本编号", "交出人", "接收人", "交接时间", "交接内容", "备注"]
    REQUIRED_FIELDS = ["交接单号", "样本编号", "交出人", "接收人", "交接时间", "交接内容"]
    STATUS_ORDER = ["待交接", "已交接", "已确认", "已撤回"]
    ACTION_RULES = {"发起交接": "已交接", "确认接收": "已确认", "撤回交接": "已撤回"}
    ALLOWED_FROM = {
        "发起交接": ("待交接",),
        "确认接收": ("已交接",),
        "撤回交接": ("待交接", "已交接"),
    }
    NEGATIVE_ACTIONS = ("撤回交接",)
    TOUCHED_MODULES = ("storage",)

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("交接单号") or "").strip()):
            return "交接单号必须写成 HAND- 加四位数字"
        sample = store.find_by("sample", "样本编号", values.get("样本编号"))
        if sample is None:
            return f"样本编号 {values.get('样本编号')} 没有登记过"
        if sample.get("status") == "已归档":
            return f"样本 {sample['样本编号']} 已归档，不再办理交接"
        giver = str(values.get("交出人") or "").strip()
        taker = str(values.get("接收人") or "").strip()
        if giver == taker:
            return "交出人与接收人不能是同一个人"
        if not is_date(values.get("交接时间")):
            return "交接时间必须写成 2026-05-13 这样的日期"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "交接单号" in values and str(values["交接单号"]) != entry["交接单号"]:
            return "交接单号是下游引用键，不能改"
        if "样本编号" in values and str(values["样本编号"]) != entry["样本编号"]:
            return "交接单绑定的样本不能改"
        giver = str(values.get("交出人", entry.get("交出人")) or "").strip()
        taker = str(values.get("接收人", entry.get("接收人")) or "").strip()
        if giver == taker:
            return "交出人与接收人不能是同一个人"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "发起交接":
            if entry.get("交出人") == entry.get("接收人"):
                return "交出人与接收人不能是同一个人"
            return None
        if action == "确认接收":
            if not str(entry.get("接收人") or values.get("接收人") or "").strip():
                return "确认接收前必须写明接收人"
            return None
        if action == "撤回交接":
            if entry.get("status") == "已确认":
                return "交接已确认，责任已转移，不能再撤回"
            if len(str(remark or "").strip()) < 4:
                return "撤回交接必须写明不少于四个字的撤回原因"
            return None
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        if action != "确认接收":
            return
        for row in store.rows("storage"):
            if row.get("样本编号") != entry["样本编号"]:
                continue
            if row.get("status") != "在库":
                continue
            row["备注"] = (
                f"{row.get('备注') or ''}｜交接单 {entry['交接单号']} 已确认，可办理取出".strip("｜")
            )
