"""设备校准领域服务：校准结论回写仪器，超期会中止挂在仪器上的运行批次。"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from app.services.base import BaseModuleService, is_date
from app.store import store

CODE_RE = re.compile(r"^CALI-\d{4}$")
RESULTS = ("合格", "不合格")


class CalibrationService(BaseModuleService):
    MODULE = "calibration"
    ENTITY = "校准记录"
    KEY_FIELD = "校准编号"
    LIST_FIELDS = ["校准编号", "仪器编号", "校准项目", "校准结果", "校准人", "下次校准日", "备注"]
    REQUIRED_FIELDS = ["校准编号", "仪器编号", "校准项目", "校准人", "下次校准日"]
    STATUS_ORDER = ["待校准", "已校准", "已超期", "已停用"]
    ACTION_RULES = {"完成校准": "已校准", "标记超期": "已超期", "停用仪器": "已停用"}
    ALLOWED_FROM = {
        "完成校准": ("待校准",),
        "标记超期": ("待校准", "已校准"),
        "停用仪器": ("已超期",),
    }
    NEGATIVE_ACTIONS = ("标记超期", "停用仪器")
    TOUCHED_MODULES = ("instrument", "batch")

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("校准编号") or "").strip()):
            return "校准编号必须写成 CALI- 加四位数字"
        instrument = store.find_by("instrument", "仪器编号", values.get("仪器编号"))
        if instrument is None:
            return f"仪器编号 {values.get('仪器编号')} 没有登记过"
        if not is_date(values.get("下次校准日")):
            return "下次校准日必须写成 2026-11-01 这样的日期"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "校准编号" in values and str(values["校准编号"]) != entry["校准编号"]:
            return "校准编号是下游引用键，不能改"
        if "仪器编号" in values and str(values["仪器编号"]) != entry["仪器编号"]:
            return "校准记录绑定的仪器不能改"
        if "下次校准日" in values and not is_date(values["下次校准日"]):
            return "下次校准日必须写成 2026-11-01 这样的日期"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "完成校准":
            outcome = str(entry.get("校准结果") or values.get("校准结果") or "").strip()
            if outcome not in RESULTS:
                return f"校准结果必须填写 {' 或 '.join(RESULTS)}"
            return None
        if action == "标记超期":
            if str(entry.get("下次校准日") or "") > date.today().isoformat():
                return f"下次校准日 {entry.get('下次校准日')} 还没到，不能标记超期"
            return None
        if action == "停用仪器":
            if len(str(remark or "").strip()) < 4:
                return "停用仪器必须写明不少于四个字的停用原因"
            return None
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        instrument = store.find_by("instrument", "仪器编号", entry.get("仪器编号"))
        if action == "完成校准":
            entry["校准结果"] = str(entry.get("校准结果") or values.get("校准结果") or "合格")
            if instrument is not None and entry["校准结果"] == "不合格":
                instrument["status"] = "已停用"
                instrument["abnormal"] = True
                instrument["当前占用"] = ""
                instrument["revision"] = int(instrument.get("revision", 1)) + 1
                instrument["备注"] = (
                    f"{instrument.get('备注') or ''}｜校准 {entry['校准编号']} 不合格，仪器停用".strip("｜")
                )
            return
        if instrument is None:
            return
        if action == "标记超期":
            instrument["abnormal"] = True
            instrument["revision"] = int(instrument.get("revision", 1)) + 1
            instrument["备注"] = (
                f"{instrument.get('备注') or ''}｜校准 {entry['校准编号']} 超期，不得排程".strip("｜")
            )
            self._abort_running_batches(instrument, entry)
        elif action == "停用仪器":
            instrument["status"] = "已停用"
            instrument["pending"] = False
            instrument["abnormal"] = True
            instrument["当前占用"] = ""
            instrument["revision"] = int(instrument.get("revision", 1)) + 1
            instrument["备注"] = (
                f"{instrument.get('备注') or ''}｜因校准 {entry['校准编号']} 停用：{remark}".strip("｜")
            )
            self._abort_running_batches(instrument, entry)

    def _abort_running_batches(self, instrument: dict[str, Any], entry: dict[str, Any]) -> None:
        for row in store.rows("batch"):
            if row.get("仪器编号") != instrument["仪器编号"]:
                continue
            if row.get("status") != "运行中":
                continue
            row["status"] = "已中止"
            row["pending"] = False
            row["abnormal"] = True
            row["结束时间"] = date.today().isoformat()
            row["revision"] = int(row.get("revision", 1)) + 1
            row["备注"] = (
                f"{row.get('备注') or ''}｜因校准 {entry['校准编号']} 超期中止".strip("｜")
            )
