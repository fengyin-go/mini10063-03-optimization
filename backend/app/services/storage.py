"""存储位置领域服务：冷柜层架位置互斥，取出必须凭已确认的交接单。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService, is_date
from app.store import store

CODE_RE = re.compile(r"^STOR-\d{4}(-\d{2})?$")


class StorageService(BaseModuleService):
    MODULE = "storage"
    ENTITY = "存储位"
    KEY_FIELD = "位置编号"
    LIST_FIELDS = ["位置编号", "样本编号", "冷柜编号", "层架位置", "入库人", "入库时间", "备注"]
    REQUIRED_FIELDS = ["位置编号", "样本编号"]
    STATUS_ORDER = ["待入库", "在库", "已取出", "已释放"]
    ACTION_RULES = {"办理入库": "在库", "取出样本": "已取出", "释放位置": "已释放"}
    ALLOWED_FROM = {
        "办理入库": ("待入库",),
        "取出样本": ("在库",),
        "释放位置": ("已取出",),
    }
    TOUCHED_MODULES = ("handover",)

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("位置编号") or "").strip()):
            return "位置编号必须写成 STOR- 加四位数字，可带两位序号"
        sample = store.find_by("sample", "样本编号", values.get("样本编号"))
        if sample is None:
            return f"样本编号 {values.get('样本编号')} 没有登记过"
        if sample.get("status") not in ("已接收", "检测中", "已归档"):
            return f"样本 {sample['样本编号']} 当前为「{sample.get('status')}」，不能开存储位"
        return self._slot_problem(values, exclude_id=None)

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "位置编号" in values and str(values["位置编号"]) != entry["位置编号"]:
            return "位置编号是下游引用键，不能改"
        if "样本编号" in values and str(values["样本编号"]) != entry["样本编号"]:
            return "存储位上的样本不能改"
        merged = {**{field: entry.get(field) for field in self.LIST_FIELDS}, **values}
        return self._slot_problem(merged, exclude_id=entry["id"])

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "办理入库":
            if not str(entry.get("冷柜编号") or "").strip():
                return "入库前必须先填冷柜编号"
            if not str(entry.get("层架位置") or "").strip():
                return "入库前必须先填层架位置"
            if not str(entry.get("入库人") or values.get("入库人") or "").strip():
                return "入库前必须先填入库人"
            slot = self._slot_problem(entry, exclude_id=entry["id"])
            if slot:
                return slot
            if str(entry.get("入库时间") or "") and not is_date(entry.get("入库时间")):
                return "入库时间必须写成 2026-05-13 这样的日期"
            return None
        if action == "取出样本":
            confirmed = [
                row for row in store.rows("handover")
                if row.get("样本编号") == entry["样本编号"] and row.get("status") == "已确认"
            ]
            if not confirmed:
                return f"样本 {entry['样本编号']} 还没有已确认的交接单，不能直接从冷柜取出"
            return None
        if action == "释放位置":
            if str(entry.get("备注") or "").find("销毁") >= 0:
                return "已登记销毁的存储位不能再释放"
            return None
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        if action == "办理入库":
            entry["入库人"] = str(entry.get("入库人") or values.get("入库人") or "")
            if not str(entry.get("入库时间") or "").strip():
                entry["入库时间"] = str(values.get("入库时间") or "")
        elif action == "取出样本":
            for row in store.rows("handover"):
                if row.get("样本编号") != entry["样本编号"]:
                    continue
                if row.get("status") != "已确认":
                    continue
                row["备注"] = f"{row.get('备注') or ''}｜样本已从 {entry['位置编号']} 取出".strip("｜")

    def _slot_problem(self, values: dict[str, Any], exclude_id: Any) -> str | None:
        """同一个冷柜层架位置同时只能放一份样本。"""
        freezer = str(values.get("冷柜编号") or "").strip()
        shelf = str(values.get("层架位置") or "").strip()
        if not freezer or not shelf:
            return None
        for row in store.rows("storage"):
            if exclude_id is not None and row["id"] == exclude_id:
                continue
            if row.get("status") not in ("待入库", "在库"):
                continue
            if row.get("冷柜编号") == freezer and row.get("层架位置") == shelf:
                return f"冷柜 {freezer} 的 {shelf} 已被位置 {row['位置编号']} 占用"
        return None
