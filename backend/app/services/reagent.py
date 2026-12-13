"""试剂领用领域服务：同批号领用量有上限，报废只允许对已过期试剂。"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from app.services.base import BaseModuleService, as_int, is_date
from app.store import store

CODE_RE = re.compile(r"^REAG-\d{4}$")
# 同一个批号在实验室里最多能领用的总量。
BATCH_LIMIT = 1000


class ReagentService(BaseModuleService):
    MODULE = "reagent"
    ENTITY = "试剂领用"
    KEY_FIELD = "领用单号"
    LIST_FIELDS = ["领用单号", "试剂名称", "批号", "领用量", "领用人", "有效期至", "备注"]
    REQUIRED_FIELDS = ["领用单号", "试剂名称", "批号", "领用量", "领用人", "有效期至"]
    STATUS_ORDER = ["待审批", "已领用", "已归还", "已报废"]
    ACTION_RULES = {"批准领用": "已领用", "归还试剂": "已归还", "报废试剂": "已报废"}
    ALLOWED_FROM = {
        "批准领用": ("待审批",),
        "归还试剂": ("已领用",),
        "报废试剂": ("已领用",),
    }
    NEGATIVE_ACTIONS = ("报废试剂",)

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("领用单号") or "").strip()):
            return "领用单号必须写成 REAG- 加四位数字"
        if as_int(values.get("领用量"), 0) <= 0:
            return "领用量必须是大于 0 的整数"
        if not is_date(values.get("有效期至")):
            return "有效期至必须写成 2027-03-01 这样的日期"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "领用单号" in values and str(values["领用单号"]) != entry["领用单号"]:
            return "领用单号是下游引用键，不能改"
        if "批号" in values and str(values["批号"]) != entry["批号"]:
            return "试剂批号不能改，换批号请重新开领用单"
        if "领用量" in values and as_int(values["领用量"], 0) <= 0:
            return "领用量必须是大于 0 的整数"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "批准领用":
            if str(entry.get("有效期至")) <= date.today().isoformat():
                return f"试剂 {entry['试剂名称']} 批号 {entry['批号']} 已过有效期，不得批准领用"
            used = 0
            for row in store.rows("reagent"):
                if row.get("批号") != entry["批号"]:
                    continue
                if row.get("status") in ("已领用", "已报废"):
                    used += as_int(row.get("领用量"), 0)
            total = used + as_int(entry.get("领用量"), 0)
            if total > BATCH_LIMIT:
                return (
                    f"批号 {entry['批号']} 已领用 {used}，加上本单 {entry.get('领用量')} "
                    f"共 {total}，超出该批号上限 {BATCH_LIMIT}"
                )
            return None
        if action == "报废试剂":
            if str(entry.get("有效期至")) > date.today().isoformat():
                return f"试剂 {entry['试剂名称']} 仍在有效期内，只能归还不能报废"
            if len(str(remark or "").strip()) < 4:
                return "报废试剂必须写明不少于四个字的报废原因"
            return None
        return None
