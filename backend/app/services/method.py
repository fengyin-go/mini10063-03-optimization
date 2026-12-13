"""方法版本领域服务：发布新版本会自动替代同名旧版本，停用前要确认没有在检项目。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService, is_date
from app.store import store

CODE_RE = re.compile(r"^METH-\d{4}$")
VERSION_RE = re.compile(r"^v\d+$")


def _version_number(value: Any) -> int:
    text = str(value or "").strip()
    return int(text[1:]) if VERSION_RE.match(text) else 0


class MethodService(BaseModuleService):
    MODULE = "method"
    ENTITY = "方法"
    KEY_FIELD = "方法编号"
    LIST_FIELDS = ["方法编号", "方法名称", "版本号", "适用范围", "维护人", "生效日期", "备注"]
    REQUIRED_FIELDS = ["方法编号", "方法名称", "版本号", "适用范围", "维护人", "生效日期"]
    STATUS_ORDER = ["草稿", "已发布", "已停用", "已替代"]
    ACTION_RULES = {"发布方法": "已发布", "停用方法": "已停用", "替代方法": "已替代"}
    ALLOWED_FROM = {
        "发布方法": ("草稿",),
        "停用方法": ("已发布",),
        "替代方法": ("已发布",),
    }
    NEGATIVE_ACTIONS = ("停用方法",)
    TOUCHED_MODULES = ()

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("方法编号") or "").strip()):
            return "方法编号必须写成 METH- 加四位数字"
        if not VERSION_RE.match(str(values.get("版本号") or "").strip()):
            return "版本号必须写成 v1、v2 这样的版本号"
        if not is_date(values.get("生效日期")):
            return "生效日期必须写成 2026-01-01 这样的日期"
        name = str(values.get("方法名称") or "").strip()
        version = str(values.get("版本号") or "").strip()
        for row in store.rows("method"):
            if str(row.get("方法名称")) == name and str(row.get("版本号")) == version:
                return f"方法「{name}」已存在 {version} 版，不能重复登记"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "方法编号" in values and str(values["方法编号"]) != entry["方法编号"]:
            return "方法编号是下游引用键，不能改"
        if "方法名称" in values and str(values["方法名称"]) != entry["方法名称"]:
            return "方法名称不能改，同名方法靠版本号区分"
        if "版本号" in values and not VERSION_RE.match(str(values["版本号"] or "").strip()):
            return "版本号必须写成 v1、v2 这样的版本号"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "发布方法":
            current = self._current_published(entry)
            if current is None:
                return None
            if _version_number(entry.get("版本号")) <= _version_number(current.get("版本号")):
                return (
                    f"方法「{entry['方法名称']}」现行版本是 {current['方法编号']} "
                    f"{current.get('版本号')}，新版本号必须高于现行版本"
                )
            return None
        if action == "停用方法":
            running = [
                row["项目编号"] for row in store.rows("item")
                if row.get("方法编号") == entry["方法编号"] and row.get("status") in ("待检测", "检测中")
            ]
            if running:
                return f"方法 {entry['方法编号']} 仍被在检项目 {'、'.join(running)} 引用，不能停用"
            return None
        if action == "替代方法":
            successor = str(values.get("替代方法编号") or remark or "").strip()
            if successor and store.find_by("method", "方法编号", successor) is None:
                return f"替代方法 {successor} 没有登记过"
            return None
        return None

    def _current_published(self, entry: dict[str, Any]) -> dict[str, Any] | None:
        for row in store.rows("method"):
            if row.get("方法名称") != entry["方法名称"]:
                continue
            if row["id"] == entry["id"] or row.get("status") != "已发布":
                continue
            return row
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        if action != "发布方法":
            return
        for row in store.rows("method"):
            if row.get("方法名称") != entry["方法名称"]:
                continue
            if row["id"] == entry["id"] or row.get("status") != "已发布":
                continue
            row["status"] = "已替代"
            row["pending"] = False
            row["revision"] = int(row.get("revision", 1)) + 1
            row["备注"] = f"{row.get('备注') or ''}｜被 {entry['方法编号']} {entry['版本号']} 替代".strip("｜")
