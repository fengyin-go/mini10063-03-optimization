"""样本登记领域服务：登记受采样数量约束，归档要求检测、审核与存储全部收口。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService, as_int, is_date
from app.store import store

CODE_RE = re.compile(r"^SAMP-\d{4}$")
SAMPLE_TYPES = ("水样", "土壤", "空气", "食品", "血液", "其他")
STORAGE_CONDITIONS = ("冷藏", "冷冻", "常温", "避光")


class SampleService(BaseModuleService):
    MODULE = "sample"
    ENTITY = "样本"
    KEY_FIELD = "样本编号"
    LIST_FIELDS = ["样本编号", "任务编号", "样本类型", "采集时间", "采样人", "保存条件", "备注"]
    REQUIRED_FIELDS = ["样本编号", "任务编号", "样本类型", "采集时间", "采样人", "保存条件"]
    STATUS_ORDER = ["待接收", "已接收", "检测中", "已归档"]
    ACTION_RULES = {"接收样本": "已接收", "开始检测": "检测中", "归档样本": "已归档"}
    ALLOWED_FROM = {
        "接收样本": ("待接收",),
        "开始检测": ("已接收",),
        "归档样本": ("检测中",),
    }
    TOUCHED_MODULES = ("task",)

    def validate_create(self, values: dict[str, Any]) -> str | None:
        code = str(values.get("样本编号") or "").strip()
        if not CODE_RE.match(code):
            return "样本编号必须写成 SAMP- 加四位数字"
        task = store.find_by("task", "任务编号", values.get("任务编号"))
        if task is None:
            return f"任务编号 {values.get('任务编号')} 没有登记过"
        if task.get("status") != "已派发":
            return f"采样任务 {task['任务编号']} 当前为「{task.get('status')}」，只有已派发的任务才能登记样本"
        planned = as_int(task.get("采样数量"), 0)
        collected = store.count_by("sample", 任务编号=task["任务编号"])
        if collected >= planned:
            return f"任务 {task['任务编号']} 计划采样 {planned} 份已收齐，不能再登记样本"
        if values.get("样本类型") not in SAMPLE_TYPES:
            return f"样本类型必须是 {'、'.join(SAMPLE_TYPES)} 之一"
        if values.get("保存条件") not in STORAGE_CONDITIONS:
            return f"保存条件必须是 {'、'.join(STORAGE_CONDITIONS)} 之一"
        if not is_date(values.get("采集时间")):
            return "采集时间必须写成 2026-05-12 这样的日期"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "样本编号" in values and str(values["样本编号"]) != entry["样本编号"]:
            return "样本编号是下游引用键，不能改"
        if "任务编号" in values and str(values["任务编号"]) != entry["任务编号"]:
            return "样本所属采样任务不能改"
        if "样本类型" in values and values["样本类型"] not in SAMPLE_TYPES:
            return f"样本类型必须是 {'、'.join(SAMPLE_TYPES)} 之一"
        if "保存条件" in values and values["保存条件"] not in STORAGE_CONDITIONS:
            return f"保存条件必须是 {'、'.join(STORAGE_CONDITIONS)} 之一"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        code = entry["样本编号"]
        if action == "接收样本":
            accepted = [
                row for row in store.rows("receive")
                if row.get("样本编号") == code and row.get("status") == "已接收"
            ]
            if not accepted:
                return f"样本 {code} 还没有通过核验的接收单，不能直接接收"
            return None
        if action == "开始检测":
            items = [row for row in store.rows("item") if row.get("样本编号") == code]
            if not items:
                return f"样本 {code} 还没有登记检测项目，不能开始检测"
            for row in items:
                method = store.find_by("method", "方法编号", row.get("方法编号"))
                if method is None or method.get("status") != "已发布":
                    return (
                        f"检测项目 {row['项目编号']} 引用的方法 {row.get('方法编号')} "
                        f"当前为「{method.get('status') if method else '未登记'}」，不能开始检测"
                    )
            return None
        if action == "归档样本":
            return self._archive_problem(code)
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        if action == "归档样本":
            task = store.find_by("task", "任务编号", entry.get("任务编号"))
            if task is not None:
                task["备注"] = f"{task.get('备注') or ''}｜样本 {entry['样本编号']} 已归档".strip("｜")

    def _archive_problem(self, code: str) -> str | None:
        items = [row for row in store.rows("item") if row.get("样本编号") == code]
        unfinished = [row["项目编号"] for row in items if row.get("status") not in ("已出值", "已复测")]
        if unfinished:
            return f"样本 {code} 还有未出值的检测项目：{'、'.join(unfinished)}，不能归档"
        item_codes = {row["项目编号"] for row in items}
        pending = [
            row["结果单号"] for row in store.rows("result")
            if row.get("项目编号") in item_codes and row.get("status") in ("待审核", "已退回")
        ]
        if pending:
            return f"样本 {code} 还有未通过审核的结果单：{'、'.join(pending)}，不能归档"
        in_store = [
            row["位置编号"] for row in store.rows("storage")
            if row.get("样本编号") == code and row.get("status") == "在库"
        ]
        if in_store:
            return f"样本 {code} 仍占用存储位置 {'、'.join(in_store)}，需先取出或销毁才能归档"
        return None
