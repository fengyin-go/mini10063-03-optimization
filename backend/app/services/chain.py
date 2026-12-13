"""样本全链路视图：把一个样本从采样任务到销毁的每一环聚合成可回查的时间线。

链路上的每一环都从各自的领域表里按业务键取真实记录，并给出当前卡在哪一环、卡在谁手里、
为什么卡住，供工作台在样本详情里直接展示，也让复测和销毁的来龙去脉可以逐环回查。
"""

from __future__ import annotations

from typing import Any

from app.services import service_for
from app.store import store

# 链路顺序：上游环节在前，下游环节在后。
CHAIN_STEPS: tuple[tuple[str, str, str], ...] = (
    ("task", "采样任务", "任务编号"),
    ("receive", "接收单", "接收单号"),
    ("storage", "存储位置", "位置编号"),
    ("handover", "交接记录", "交接单号"),
    ("item", "检测项目", "项目编号"),
    ("qc", "质控记录", "质控编号"),
    ("result", "结果审核", "结果单号"),
    ("retest", "复测申请", "复测单号"),
    ("abnormal", "异常处理", "异常单号"),
    ("retain", "留样管理", "留样编号"),
    ("dispose", "样本销毁", "销毁单号"),
)


def _rows_for(step: str, sample_code: str, item_codes: set[str], result_codes: set[str]) -> list[dict[str, Any]]:
    rows = store.rows(step)
    if step in ("task",):
        sample = store.find_by("sample", "样本编号", sample_code)
        code = sample.get("任务编号") if sample else ""
        return [row for row in rows if row.get("任务编号") == code]
    if step in ("receive", "storage", "handover", "abnormal", "retain", "dispose"):
        return [row for row in rows if row.get("样本编号") == sample_code]
    if step == "item":
        return [row for row in rows if row.get("样本编号") == sample_code]
    if step == "qc":
        return [row for row in rows if row.get("项目编号") in item_codes]
    if step == "result":
        return [row for row in rows if row.get("项目编号") in item_codes]
    if step == "retest":
        return [row for row in rows if row.get("结果单号") in result_codes]
    return []


def blockers(sample_code: str) -> list[str]:
    """列出当前拦住这个样本往下走的原因，每一条都指向具体单号。"""
    problems: list[str] = []
    sample = store.find_by("sample", "样本编号", sample_code)
    if sample is None:
        return [f"样本 {sample_code} 没有登记过"]
    if sample.get("status") == "待接收":
        problems.append(f"样本 {sample_code} 还没有通过核验的接收单")
    items = [row for row in store.rows("item") if row.get("样本编号") == sample_code]
    for row in items:
        if row.get("status") in ("待检测", "检测中"):
            problems.append(f"检测项目 {row['项目编号']} 仍为「{row.get('status')}」")
    item_codes = {row["项目编号"] for row in items}
    for row in store.rows("qc"):
        if row.get("项目编号") in item_codes and row.get("status") == "失控":
            problems.append(f"质控 {row['质控编号']} 失控，暂停出值")
    for row in store.rows("result"):
        if row.get("项目编号") in item_codes and row.get("status") == "待审核":
            problems.append(f"结果单 {row['结果单号']} 待审核")
    for row in store.rows("storage"):
        if row.get("样本编号") == sample_code and row.get("status") == "在库":
            problems.append(f"样本仍占用存储位置 {row['位置编号']}")
    for row in store.rows("abnormal"):
        if row.get("样本编号") == sample_code and row.get("status") in ("待处理", "处理中"):
            problems.append(f"异常单 {row['异常单号']} 尚未闭环")
    return problems


def sample_chain(sample_code: str) -> dict[str, Any] | None:
    """返回该样本的链路时间线；样本不存在时返回 None。"""
    sample = store.find_by("sample", "样本编号", sample_code)
    if sample is None:
        return None
    task = store.find_by("task", "任务编号", sample.get("任务编号"))
    project = store.find_by("project", "课题编号", task.get("课题编号")) if task else None
    items = [row for row in store.rows("item") if row.get("样本编号") == sample_code]
    item_codes = {row["项目编号"] for row in items}
    results = [row for row in store.rows("result") if row.get("项目编号") in item_codes]
    result_codes = {row["结果单号"] for row in results}

    steps: list[dict[str, Any]] = []
    for module, title, key_field in CHAIN_STEPS:
        rows = _rows_for(module, sample_code, item_codes, result_codes)
        steps.append(
            {
                "module": module,
                "title": title,
                "key_field": key_field,
                "records": [
                    {
                        "id": row["id"],
                        "code": row.get(key_field, ""),
                        "status": row.get("status", ""),
                        "pending": bool(row.get("pending")),
                        "abnormal": bool(row.get("abnormal")),
                    }
                    for row in rows
                ],
            }
        )
    return {
        "sample": sample,
        "task": task,
        "project": project,
        "steps": steps,
        "blockers": blockers(sample_code),
    }


def module_snapshots() -> list[dict[str, Any]]:
    """所有模块的状态汇总，供总览页一次取齐。"""
    snapshots: list[dict[str, Any]] = []
    for module in store.module_names():
        service = service_for(module)
        if service is None:
            continue
        snapshots.append(service.domain_snapshot())
    return snapshots
