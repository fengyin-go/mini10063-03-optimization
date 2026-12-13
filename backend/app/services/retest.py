"""复测申请领域服务：批准后把检测项目退回待检测，驳回必须写明结论。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService
from app.store import store

CODE_RE = re.compile(r"^RETE-\d{4}$")


class RetestService(BaseModuleService):
    MODULE = "retest"
    ENTITY = "复测单"
    KEY_FIELD = "复测单号"
    LIST_FIELDS = ["复测单号", "结果单号", "复测原因", "复测项目", "申请人", "审批结论", "备注"]
    REQUIRED_FIELDS = ["复测单号", "结果单号", "复测原因", "复测项目", "申请人"]
    STATUS_ORDER = ["待审批", "已批准", "已驳回", "已完成"]
    ACTION_RULES = {"批准复测": "已批准", "驳回复测": "已驳回", "完成复测": "已完成"}
    ALLOWED_FROM = {
        "批准复测": ("待审批",),
        "驳回复测": ("待审批",),
        "完成复测": ("已批准",),
    }
    NEGATIVE_ACTIONS = ("驳回复测",)
    TOUCHED_MODULES = ("item", "result")

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("复测单号") or "").strip()):
            return "复测单号必须写成 RETE- 加四位数字"
        result = store.find_by("result", "结果单号", values.get("结果单号"))
        if result is None:
            return f"结果单号 {values.get('结果单号')} 没有登记过"
        if result.get("status") not in ("待审核", "已退回", "已复测"):
            return f"结果单 {result['结果单号']} 当前为「{result.get('status')}」，不能申请复测"
        if len(str(values.get("复测原因") or "").strip()) < 4:
            return "复测原因必须不少于四个字"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "复测单号" in values and str(values["复测单号"]) != entry["复测单号"]:
            return "复测单号是下游引用键，不能改"
        if "结果单号" in values and str(values["结果单号"]) != entry["结果单号"]:
            return "复测单绑定的结果单不能改"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "批准复测":
            item = self._item_of(entry)
            if item is None:
                return f"复测单 {entry['复测单号']} 关联的检测项目已不存在，无法批准"
            blocked = [
                row["质控编号"] for row in store.rows("qc")
                if row.get("项目编号") == item["项目编号"] and row.get("status") == "失控"
            ]
            if blocked:
                return f"项目 {item['项目编号']} 的质控 {blocked[0]} 仍失控，需先处理失控才能批准复测"
            return None
        if action == "驳回复测":
            if len(str(values.get("审批结论") or entry.get("审批结论") or remark or "").strip()) < 4:
                return "驳回复测必须写明不少于四个字的审批结论"
            return None
        if action == "完成复测":
            item = self._item_of(entry)
            if item is None:
                return f"复测单 {entry['复测单号']} 关联的检测项目已不存在"
            if item.get("status") not in ("已出值", "已复测"):
                return f"项目 {item['项目编号']} 当前为「{item.get('status')}」，复测尚未出值不能完成"
            return None
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        item = self._item_of(entry)
        result = store.find_by("result", "结果单号", entry.get("结果单号"))
        if action == "批准复测":
            entry["审批结论"] = str(values.get("审批结论") or entry.get("审批结论") or "同意复测")
            if item is not None:
                item["status"] = "待检测"
                item["pending"] = True
                item["abnormal"] = False
                item["revision"] = int(item.get("revision", 1)) + 1
                item["备注"] = (
                    f"{item.get('备注') or ''}｜复测单 {entry['复测单号']} 已批准，重新安排检测".strip("｜")
                )
        elif action == "驳回复测":
            entry["审批结论"] = str(values.get("审批结论") or entry.get("审批结论") or remark or "驳回")
            if result is not None:
                result["备注"] = f"{result.get('备注') or ''}｜复测申请被驳回，维持原值".strip("｜")
        elif action == "完成复测" and result is not None:
            result["备注"] = f"{result.get('备注') or ''}｜复测单 {entry['复测单号']} 已完成".strip("｜")

    def _item_of(self, entry: dict[str, Any]) -> dict[str, Any] | None:
        result = store.find_by("result", "结果单号", entry.get("结果单号"))
        if result is None:
            return None
        return store.find_by("item", "项目编号", result.get("项目编号"))
