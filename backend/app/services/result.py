"""结果审核领域服务：通过、退回与复测分别回写检测项目，并派生复测单。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService, append_row, as_float
from app.store import store

CODE_RE = re.compile(r"^RESU-\d{4}$")


class ResultService(BaseModuleService):
    MODULE = "result"
    ENTITY = "结果单"
    KEY_FIELD = "结果单号"
    LIST_FIELDS = ["结果单号", "项目编号", "检测数值", "单位", "审核人", "审核结论", "备注"]
    REQUIRED_FIELDS = ["结果单号", "项目编号", "检测数值", "单位"]
    STATUS_ORDER = ["待审核", "已通过", "已退回", "已复测"]
    ACTION_RULES = {"通过审核": "已通过", "退回结果": "已退回", "发起复测": "已复测"}
    ALLOWED_FROM = {
        "通过审核": ("待审核",),
        "退回结果": ("待审核",),
        "发起复测": ("待审核", "已退回"),
    }
    NEGATIVE_ACTIONS = ("退回结果",)
    TOUCHED_MODULES = ("item", "retest")

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("结果单号") or "").strip()):
            return "结果单号必须写成 RESU- 加四位数字"
        item = store.find_by("item", "项目编号", values.get("项目编号"))
        if item is None:
            return f"项目编号 {values.get('项目编号')} 没有登记过"
        if item.get("status") != "已出值":
            return f"项目 {item['项目编号']} 当前为「{item.get('status')}」，只有已出值的项目才能开结果单"
        open_orders = [
            row["结果单号"] for row in store.rows("result")
            if row.get("项目编号") == item["项目编号"] and row.get("status") == "待审核"
        ]
        if open_orders:
            return f"项目 {item['项目编号']} 已有待审核的结果单 {'、'.join(open_orders)}，不能重复开单"
        if as_float(values.get("检测数值"), -1) < 0:
            return "检测数值必须是非负数值"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "结果单号" in values and str(values["结果单号"]) != entry["结果单号"]:
            return "结果单号是下游引用键，不能改"
        if "项目编号" in values and str(values["项目编号"]) != entry["项目编号"]:
            return "结果单绑定的检测项目不能改"
        if "检测数值" in values and as_float(values["检测数值"], -1) < 0:
            return "检测数值必须是非负数值"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action in ("通过审核", "退回结果"):
            if not str(entry.get("审核人") or values.get("审核人") or "").strip():
                return f"{action}必须先填写审核人"
            if len(str(entry.get("审核结论") or values.get("审核结论") or "").strip()) < 4:
                return f"{action}必须写明不少于四个字的审核结论"
            if action == "退回结果":
                item = store.find_by("item", "项目编号", entry.get("项目编号"))
                blocked = [
                    row["质控编号"] for row in store.rows("qc")
                    if row.get("项目编号") == entry.get("项目编号") and row.get("status") == "失控"
                ]
                if blocked:
                    return f"项目 {entry.get('项目编号')} 的质控 {blocked[0]} 仍失控，需先处理失控再退回"
                if item is None:
                    return f"项目编号 {entry.get('项目编号')} 没有登记过"
            return None
        if action == "发起复测":
            if len(str(entry.get("复测原因") or values.get("复测原因") or remark or "").strip()) < 4:
                return "发起复测必须写明不少于四个字的复测原因"
            return None
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        item = store.find_by("item", "项目编号", entry.get("项目编号"))
        if action == "通过审核" and item is not None:
            item["备注"] = f"{item.get('备注') or ''}｜结果 {entry['结果单号']} 已通过审核".strip("｜")
        elif action == "退回结果" and item is not None:
            item["status"] = "检测中"
            item["pending"] = True
            item["abnormal"] = True
            item["revision"] = int(item.get("revision", 1)) + 1
            item["备注"] = f"{item.get('备注') or ''}｜结果 {entry['结果单号']} 退回，需重新检测".strip("｜")
        elif action == "发起复测":
            self._open_retest(entry, values, remark)

    def _open_retest(self, entry: dict[str, Any], values: dict[str, Any], remark: str) -> None:
        """发起复测即开一张待审批复测单；同一结果单不会开第二张未结复测单。"""
        for row in store.rows("retest"):
            if row.get("结果单号") == entry["结果单号"] and row.get("status") == "待审批":
                return
        item = store.find_by("item", "项目编号", entry.get("项目编号"))
        append_row(
            "retest",
            {
                "复测单号": f"RETE-{entry['结果单号'][-4:]}-{len(store.rows('retest')) + 1:02d}",
                "结果单号": entry["结果单号"],
                "复测原因": str(values.get("复测原因") or remark or "审核未通过"),
                "复测项目": str(item.get("项目名称")) if item else "",
                "申请人": str(entry.get("审核人") or ""),
                "审批结论": "",
                "备注": f"由结果单 {entry['结果单号']} 发起",
            },
            "待审批",
        )
