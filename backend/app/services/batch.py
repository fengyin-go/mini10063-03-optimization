"""检测批次领域服务：开始批次要占用仪器并复核校准，结束或中止都会释放仪器。"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from app.services.base import BaseModuleService, as_int, is_date
from app.store import store

CODE_RE = re.compile(r"^BATC-\d{4}$")
BLOCKED_CALIBRATION = ("已超期", "已停用")


class BatchService(BaseModuleService):
    MODULE = "batch"
    ENTITY = "检测批次"
    KEY_FIELD = "批次编号"
    LIST_FIELDS = ["批次编号", "仪器编号", "批次数量", "开始时间", "结束时间", "操作人", "备注"]
    REQUIRED_FIELDS = ["批次编号", "仪器编号", "批次数量", "操作人"]
    STATUS_ORDER = ["待开始", "运行中", "已完成", "已中止"]
    ACTION_RULES = {"开始批次": "运行中", "完成批次": "已完成", "中止批次": "已中止"}
    ALLOWED_FROM = {
        "开始批次": ("待开始",),
        "完成批次": ("运行中",),
        "中止批次": ("运行中",),
    }
    NEGATIVE_ACTIONS = ("中止批次",)
    TOUCHED_MODULES = ("instrument",)

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("批次编号") or "").strip()):
            return "批次编号必须写成 BATC- 加四位数字"
        instrument = store.find_by("instrument", "仪器编号", values.get("仪器编号"))
        if instrument is None:
            return f"仪器编号 {values.get('仪器编号')} 没有登记过"
        if instrument.get("status") == "已停用":
            return f"仪器 {instrument['仪器编号']} 已停用，不能挂检测批次"
        if as_int(values.get("批次数量"), 0) <= 0:
            return "批次数量必须是大于 0 的整数"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "批次编号" in values and str(values["批次编号"]) != entry["批次编号"]:
            return "批次编号是下游引用键，不能改"
        if "仪器编号" in values and str(values["仪器编号"]) != entry["仪器编号"]:
            return "批次绑定的仪器不能改，换仪器请重新开批次"
        if "批次数量" in values and as_int(values["批次数量"], 0) <= 0:
            return "批次数量必须是大于 0 的整数"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "开始批次":
            instrument = store.find_by("instrument", "仪器编号", entry.get("仪器编号"))
            if instrument is None:
                return f"仪器编号 {entry.get('仪器编号')} 没有登记过"
            if instrument.get("status") == "已停用":
                return f"仪器 {instrument['仪器编号']} 已停用，批次不能开始"
            latest = self._latest_calibration(instrument["仪器编号"])
            if latest is None:
                return f"仪器 {instrument['仪器编号']} 还没有校准记录，批次不能开始"
            if latest.get("status") in BLOCKED_CALIBRATION:
                return (
                    f"仪器 {instrument['仪器编号']} 的校准 {latest['校准编号']} 当前为"
                    f"「{latest.get('status')}」，超期或停用期间批次不能开始"
                )
            return None
        if action == "中止批次":
            if len(str(remark or "").strip()) < 4:
                return "中止批次必须写明不少于四个字的中止原因"
            return None
        if action == "完成批次":
            if str(entry.get("结束时间") or "") and not is_date(entry.get("结束时间")):
                return "结束时间必须写成 2026-05-15 这样的日期"
            return None
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        instrument = store.find_by("instrument", "仪器编号", entry.get("仪器编号"))
        if action == "开始批次":
            entry["开始时间"] = str(entry.get("开始时间") or "") or date.today().isoformat()
            if instrument is not None:
                instrument["status"] = "运行中"
                instrument["当前占用"] = entry["批次编号"]
                instrument["pending"] = True
                instrument["revision"] = int(instrument.get("revision", 1)) + 1
        elif action in ("完成批次", "中止批次"):
            entry["结束时间"] = str(entry.get("结束时间") or "") or date.today().isoformat()
            if instrument is not None and instrument.get("当前占用") == entry["批次编号"]:
                instrument["status"] = "空闲"
                instrument["当前占用"] = ""
                instrument["revision"] = int(instrument.get("revision", 1)) + 1

    def _latest_calibration(self, instrument_code: str) -> dict[str, Any] | None:
        records = [
            row for row in store.rows("calibration")
            if row.get("仪器编号") == instrument_code
        ]
        if not records:
            return None
        return max(records, key=lambda row: int(row.get("id", 0)))
