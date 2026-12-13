"""仪器排程领域服务：排程前必须校准合格，停用时连带中止挂在上面的批次。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService
from app.store import store

CODE_RE = re.compile(r"^INST-\d{4}$")
BLOCKED_CALIBRATION = ("已超期", "已停用")


class InstrumentService(BaseModuleService):
    MODULE = "instrument"
    ENTITY = "仪器"
    KEY_FIELD = "仪器编号"
    LIST_FIELDS = ["仪器编号", "仪器名称", "所在实验室", "可用时段", "当前占用", "管理员", "备注"]
    REQUIRED_FIELDS = ["仪器编号", "仪器名称", "所在实验室", "可用时段", "管理员"]
    STATUS_ORDER = ["空闲", "已排程", "运行中", "已停用"]
    ACTION_RULES = {"排程仪器": "已排程", "开始运行": "运行中", "停用仪器": "已停用"}
    ALLOWED_FROM = {
        "排程仪器": ("空闲",),
        "开始运行": ("已排程",),
        "停用仪器": ("空闲", "已排程", "运行中"),
    }
    NEGATIVE_ACTIONS = ("停用仪器",)
    TOUCHED_MODULES = ("batch",)

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("仪器编号") or "").strip()):
            return "仪器编号必须写成 INST- 加四位数字"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "仪器编号" in values and str(values["仪器编号"]) != entry["仪器编号"]:
            return "仪器编号是下游引用键，不能改"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "排程仪器":
            if not str(entry.get("当前占用") or "").strip():
                return "排程必须写明当前占用的项目编号或批次编号"
            latest = self._latest_calibration(entry["仪器编号"])
            if latest is None:
                return f"仪器 {entry['仪器编号']} 还没有校准记录，不能排程"
            if latest.get("status") in BLOCKED_CALIBRATION:
                return (
                    f"仪器 {entry['仪器编号']} 的校准 {latest['校准编号']} 当前为"
                    f"「{latest.get('status')}」，超期或停用期间不得排程"
                )
            return None
        if action == "开始运行":
            if not str(entry.get("当前占用") or "").strip():
                return "开始运行前必须写明当前占用"
            return None
        if action == "停用仪器":
            if not (remark or str(values.get("停用原因") or "")).strip():
                return "停用仪器必须写明停用原因"
            return None
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        if action != "停用仪器":
            return
        reason = remark or str(values.get("停用原因") or "仪器停用")
        for row in store.rows("batch"):
            if row.get("仪器编号") != entry["仪器编号"]:
                continue
            if row.get("status") != "运行中":
                continue
            row["status"] = "已中止"
            row["pending"] = False
            row["abnormal"] = True
            row["revision"] = int(row.get("revision", 1)) + 1
            row["备注"] = f"{row.get('备注') or ''}｜因仪器停用中止：{reason}".strip("｜")
        entry["当前占用"] = ""

    def _latest_calibration(self, instrument_code: str) -> dict[str, Any] | None:
        records = [
            row for row in store.rows("calibration")
            if row.get("仪器编号") == instrument_code
        ]
        if not records:
            return None
        return max(records, key=lambda row: int(row.get("id", 0)))
