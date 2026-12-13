"""质控记录领域服务：质控结果落在允许区间才能判在控，失控会卡住项目出值。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService, append_row, as_float
from app.store import store

CODE_RE = re.compile(r"^QC-\d{4}$")
# 质控结果相对标准值的允许区间（百分回收率）。
CONTROL_LOW = 95.0
CONTROL_HIGH = 105.0


class QcService(BaseModuleService):
    MODULE = "qc"
    ENTITY = "质控记录"
    KEY_FIELD = "质控编号"
    LIST_FIELDS = ["质控编号", "项目编号", "质控品批号", "质控结果", "判定结论", "操作人", "备注"]
    REQUIRED_FIELDS = ["质控编号", "项目编号", "质控品批号", "质控结果", "操作人"]
    STATUS_ORDER = ["待判定", "在控", "失控", "已处理"]
    ACTION_RULES = {"判定在控": "在控", "判定失控": "失控", "处理失控": "已处理"}
    ALLOWED_FROM = {
        "判定在控": ("待判定",),
        "判定失控": ("待判定",),
        "处理失控": ("失控",),
    }
    NEGATIVE_ACTIONS = ("判定失控",)
    TOUCHED_MODULES = ("item", "abnormal")

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("质控编号") or "").strip()):
            return "质控编号必须写成 QC- 加四位数字"
        item = store.find_by("item", "项目编号", values.get("项目编号"))
        if item is None:
            return f"项目编号 {values.get('项目编号')} 没有登记过"
        if item.get("status") not in ("待检测", "检测中"):
            return f"项目 {item['项目编号']} 当前为「{item.get('status')}」，不再接受新的质控记录"
        if as_float(values.get("质控结果"), -1) <= 0:
            return "质控结果必须是大于 0 的数值"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "质控编号" in values and str(values["质控编号"]) != entry["质控编号"]:
            return "质控编号是下游引用键，不能改"
        if "项目编号" in values and str(values["项目编号"]) != entry["项目编号"]:
            return "质控记录绑定的检测项目不能改"
        if "质控结果" in values and as_float(values["质控结果"], -1) <= 0:
            return "质控结果必须是大于 0 的数值"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        measured = as_float(entry.get("质控结果"), 0)
        if action == "判定在控":
            if not CONTROL_LOW <= measured <= CONTROL_HIGH:
                return (
                    f"质控结果 {measured} 落在允许区间 {CONTROL_LOW}~{CONTROL_HIGH} 之外，"
                    "不能判在控，请判定失控并暂停出值"
                )
            return None
        if action == "判定失控":
            if CONTROL_LOW <= measured <= CONTROL_HIGH:
                return (
                    f"质控结果 {measured} 仍在允许区间 {CONTROL_LOW}~{CONTROL_HIGH} 内，"
                    "没有失控依据不能判失控"
                )
            return None
        if action == "处理失控":
            conclusion = str(values.get("处理结论") or entry.get("判定结论") or "").strip()
            if len(conclusion) < 4:
                return "处理失控必须写明不少于四个字的处理结论"
            return None
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        item = store.find_by("item", "项目编号", entry.get("项目编号"))
        if action == "判定在控":
            entry["判定结论"] = "在控"
            if item is not None:
                item["备注"] = f"{item.get('备注') or ''}｜质控 {entry['质控编号']} 在控".strip("｜")
        elif action == "判定失控":
            entry["判定结论"] = "失控"
            if item is not None:
                item["abnormal"] = True
                item["revision"] = int(item.get("revision", 1)) + 1
                item["备注"] = (
                    f"{item.get('备注') or ''}｜质控 {entry['质控编号']} 失控，暂停出值".strip("｜")
                )
            self._open_abnormal(entry)
        elif action == "处理失控":
            entry["判定结论"] = str(values.get("处理结论") or entry.get("判定结论") or "已处理")
            if item is not None:
                item["abnormal"] = False
                item["revision"] = int(item.get("revision", 1)) + 1
                item["备注"] = (
                    f"{item.get('备注') or ''}｜质控 {entry['质控编号']} 已处理，解除出值限制".strip("｜")
                )

    def _open_abnormal(self, entry: dict[str, Any]) -> None:
        """失控即开一张待处理的异常单，同一质控只开一张。"""
        note = f"质控 {entry['质控编号']} 失控"
        for row in store.rows("abnormal"):
            if note in str(row.get("备注") or ""):
                return
        append_row(
            "abnormal",
            {
                "异常单号": f"ABNO-{entry['质控编号'][-4:]}-{len(store.rows('abnormal')) + 1:02d}",
                "样本编号": self._sample_code(entry.get("项目编号")),
                "异常类型": "结果异常",
                "发生环节": "质控判定",
                "处理人": "",
                "处理结论": "",
                "备注": f"{note}，质控结果 {entry.get('质控结果')}",
            },
            "待处理",
        )

    def _sample_code(self, item_code: Any) -> str:
        item = store.find_by("item", "项目编号", item_code)
        return str(item.get("样本编号")) if item else ""
