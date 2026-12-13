"""样本销毁领域服务：批准前要确认检测与存储都已收口，执行后释放存储并处置留样。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService, as_int
from app.store import store

CODE_RE = re.compile(r"^DISP-\d{4}$")
DISPOSE_METHODS = ("高温灭菌", "化学降解", "焚烧", "深埋")


class DisposeService(BaseModuleService):
    MODULE = "dispose"
    ENTITY = "销毁单"
    KEY_FIELD = "销毁单号"
    LIST_FIELDS = ["销毁单号", "样本编号", "销毁方式", "销毁数量", "申请人", "审批结论", "备注"]
    REQUIRED_FIELDS = ["销毁单号", "样本编号", "销毁方式", "销毁数量", "申请人"]
    STATUS_ORDER = ["待审批", "已批准", "已销毁", "已驳回"]
    ACTION_RULES = {"批准销毁": "已批准", "执行销毁": "已销毁", "驳回销毁": "已驳回"}
    ALLOWED_FROM = {
        "批准销毁": ("待审批",),
        "执行销毁": ("已批准",),
        "驳回销毁": ("待审批",),
    }
    NEGATIVE_ACTIONS = ("驳回销毁",)
    TOUCHED_MODULES = ("storage", "retain", "sample")

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("销毁单号") or "").strip()):
            return "销毁单号必须写成 DISP- 加四位数字"
        sample = store.find_by("sample", "样本编号", values.get("样本编号"))
        if sample is None:
            return f"样本编号 {values.get('样本编号')} 没有登记过"
        if values.get("销毁方式") not in DISPOSE_METHODS:
            return f"销毁方式必须是 {'、'.join(DISPOSE_METHODS)} 之一"
        if as_int(values.get("销毁数量"), 0) <= 0:
            return "销毁数量必须是大于 0 的整数"
        open_orders = [
            row["销毁单号"] for row in store.rows("dispose")
            if row.get("样本编号") == sample["样本编号"] and row.get("status") in ("待审批", "已批准")
        ]
        if open_orders:
            return f"样本 {sample['样本编号']} 已有未结的销毁单 {'、'.join(open_orders)}"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "销毁单号" in values and str(values["销毁单号"]) != entry["销毁单号"]:
            return "销毁单号是下游引用键，不能改"
        if "样本编号" in values and str(values["样本编号"]) != entry["样本编号"]:
            return "销毁单绑定的样本不能改"
        if "销毁方式" in values and values["销毁方式"] not in DISPOSE_METHODS:
            return f"销毁方式必须是 {'、'.join(DISPOSE_METHODS)} 之一"
        if "销毁数量" in values and as_int(values["销毁数量"], 0) <= 0:
            return "销毁数量必须是大于 0 的整数"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "批准销毁":
            return self._approval_problem(entry)
        if action == "驳回销毁":
            if len(str(values.get("审批结论") or entry.get("审批结论") or remark or "").strip()) < 4:
                return "驳回销毁必须写明不少于四个字的审批结论"
            return None
        if action == "执行销毁":
            if not str(entry.get("审批结论") or values.get("审批结论") or "").strip():
                return "执行销毁前必须有明确的审批结论"
            return None
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        if action == "批准销毁":
            entry["审批结论"] = str(values.get("审批结论") or entry.get("审批结论") or "同意销毁")
            return
        if action == "驳回销毁":
            entry["审批结论"] = str(values.get("审批结论") or entry.get("审批结论") or remark or "驳回")
            return
        if action != "执行销毁":
            return
        code = entry["样本编号"]
        for row in store.rows("storage"):
            if row.get("样本编号") != code:
                continue
            if row.get("status") in ("在库", "已取出"):
                row["status"] = "已释放"
                row["pending"] = False
                row["revision"] = int(row.get("revision", 1)) + 1
                row["备注"] = f"{row.get('备注') or ''}｜随销毁单 {entry['销毁单号']} 释放".strip("｜")
        for row in store.rows("retain"):
            if row.get("样本编号") != code:
                continue
            if row.get("status") in ("已留样", "已到期"):
                row["status"] = "已处置"
                row["pending"] = False
                row["revision"] = int(row.get("revision", 1)) + 1
                row["备注"] = f"{row.get('备注') or ''}｜随销毁单 {entry['销毁单号']} 处置".strip("｜")
        sample = store.find_by("sample", "样本编号", code)
        if sample is not None:
            sample["abnormal"] = False
            sample["revision"] = int(sample.get("revision", 1)) + 1
            sample["备注"] = f"{sample.get('备注') or ''}｜已按 {entry['销毁单号']} 销毁".strip("｜")

    def _approval_problem(self, entry: dict[str, Any]) -> str | None:
        code = entry["样本编号"]
        unfinished = [
            row["项目编号"] for row in store.rows("item")
            if row.get("样本编号") == code and row.get("status") in ("待检测", "检测中")
        ]
        if unfinished:
            return f"样本 {code} 还有未出值的检测项目 {'、'.join(unfinished)}，不能批准销毁"
        item_codes = {
            row["项目编号"] for row in store.rows("item") if row.get("样本编号") == code
        }
        pending = [
            row["结果单号"] for row in store.rows("result")
            if row.get("项目编号") in item_codes and row.get("status") == "待审核"
        ]
        if pending:
            return f"样本 {code} 还有待审核的结果单 {'、'.join(pending)}，不能批准销毁"
        return None
