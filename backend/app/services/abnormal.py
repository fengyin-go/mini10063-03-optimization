"""异常处理领域服务：闭环要回写样本的异常标记，升级必须写明升级理由。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService
from app.store import store

CODE_RE = re.compile(r"^ABNO-\d{4}(-\d{2})?$")
ABNORMAL_TYPES = ("破损", "泄漏", "超温", "标签不清", "结果异常", "仪器故障")


class AbnormalService(BaseModuleService):
    MODULE = "abnormal"
    ENTITY = "异常单"
    KEY_FIELD = "异常单号"
    LIST_FIELDS = ["异常单号", "样本编号", "异常类型", "发生环节", "处理人", "处理结论", "备注"]
    REQUIRED_FIELDS = ["异常单号", "样本编号", "异常类型", "发生环节"]
    STATUS_ORDER = ["待处理", "处理中", "已闭环", "已升级"]
    ACTION_RULES = {"接手处理": "处理中", "闭环异常": "已闭环", "升级异常": "已升级"}
    ALLOWED_FROM = {
        "接手处理": ("待处理",),
        "闭环异常": ("处理中",),
        "升级异常": ("处理中",),
    }
    NEGATIVE_ACTIONS = ("升级异常",)
    TOUCHED_MODULES = ("sample",)

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("异常单号") or "").strip()):
            return "异常单号必须写成 ABNO- 加四位数字，可带两位序号"
        sample = store.find_by("sample", "样本编号", values.get("样本编号"))
        if sample is None:
            return f"样本编号 {values.get('样本编号')} 没有登记过"
        if values.get("异常类型") not in ABNORMAL_TYPES:
            return f"异常类型必须是 {'、'.join(ABNORMAL_TYPES)} 之一"
        open_orders = [
            row["异常单号"] for row in store.rows("abnormal")
            if row.get("样本编号") == sample["样本编号"]
            and row.get("异常类型") == values.get("异常类型")
            and row.get("status") in ("待处理", "处理中")
        ]
        if open_orders:
            return f"样本 {sample['样本编号']} 已有同类未结异常单 {'、'.join(open_orders)}"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "异常单号" in values and str(values["异常单号"]) != entry["异常单号"]:
            return "异常单号是下游引用键，不能改"
        if "样本编号" in values and str(values["样本编号"]) != entry["样本编号"]:
            return "异常单绑定的样本不能改"
        if "异常类型" in values and values["异常类型"] not in ABNORMAL_TYPES:
            return f"异常类型必须是 {'、'.join(ABNORMAL_TYPES)} 之一"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "接手处理":
            if not str(entry.get("处理人") or values.get("处理人") or "").strip():
                return "接手处理前必须写明处理人"
            return None
        if action == "闭环异常":
            conclusion = str(entry.get("处理结论") or values.get("处理结论") or "").strip()
            if len(conclusion) < 4:
                return "闭环异常必须写明不少于四个字的处理结论"
            return self._residual_problem(entry)
        if action == "升级异常":
            if len(str(remark or "").strip()) < 4:
                return "升级异常必须写明不少于四个字的升级理由"
            return None
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        if action == "接手处理":
            entry["处理人"] = str(entry.get("处理人") or values.get("处理人") or "")
            return
        if action == "闭环异常":
            entry["处理结论"] = str(entry.get("处理结论") or values.get("处理结论") or "")
            self._clear_sample_flag(entry)

    def _residual_problem(self, entry: dict[str, Any]) -> str | None:
        """闭环前确认同一样本没有别的未结异常单，否则样本异常标记会误清。"""
        others = [
            row["异常单号"] for row in store.rows("abnormal")
            if row["id"] != entry["id"]
            and row.get("样本编号") == entry.get("样本编号")
            and row.get("status") in ("待处理", "处理中")
        ]
        if others:
            return f"同一样本还有未结异常单 {'、'.join(others)}，本单不能单独闭环"
        return None

    def _clear_sample_flag(self, entry: dict[str, Any]) -> None:
        sample = store.find_by("sample", "样本编号", entry.get("样本编号"))
        if sample is None:
            return
        sample["abnormal"] = False
        sample["revision"] = int(sample.get("revision", 1)) + 1
        sample["备注"] = f"{sample.get('备注') or ''}｜异常单 {entry['异常单号']} 已闭环".strip("｜")
