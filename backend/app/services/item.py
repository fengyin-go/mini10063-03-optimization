"""检测项目领域服务：开始检测要占用一台校准合格的仪器，登记数值要过质控闸门。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService, append_row, as_float, as_int
from app.store import store

CODE_RE = re.compile(r"^ITEM-\d{4}$")
BLOCKED_CALIBRATION = ("已超期", "已停用")


class ItemService(BaseModuleService):
    MODULE = "item"
    ENTITY = "检测项目"
    KEY_FIELD = "项目编号"
    LIST_FIELDS = ["项目编号", "样本编号", "项目名称", "方法编号", "检测人", "预计工时", "备注"]
    REQUIRED_FIELDS = ["项目编号", "样本编号", "项目名称", "方法编号", "检测人", "预计工时"]
    STATUS_ORDER = ["待检测", "检测中", "已出值", "已复测"]
    ACTION_RULES = {"开始检测": "检测中", "登记数值": "已出值", "发起复测": "已复测"}
    ALLOWED_FROM = {
        "开始检测": ("待检测",),
        "登记数值": ("检测中",),
        "发起复测": ("已出值",),
    }
    TOUCHED_MODULES = ("sample", "instrument", "result")

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("项目编号") or "").strip()):
            return "项目编号必须写成 ITEM- 加四位数字"
        sample = store.find_by("sample", "样本编号", values.get("样本编号"))
        if sample is None:
            return f"样本编号 {values.get('样本编号')} 没有登记过"
        if sample.get("status") not in ("已接收", "检测中"):
            return f"样本 {sample['样本编号']} 当前为「{sample.get('status')}」，不能挂检测项目"
        method = store.find_by("method", "方法编号", values.get("方法编号"))
        if method is None:
            return f"方法编号 {values.get('方法编号')} 没有登记过"
        if method.get("status") != "已发布":
            return f"方法 {method['方法编号']} 当前为「{method.get('status')}」，只有已发布的方法才能被引用"
        name = str(values.get("项目名称") or "").strip()
        for row in store.rows("item"):
            if row.get("样本编号") == sample["样本编号"] and str(row.get("项目名称")) == name:
                return f"样本 {sample['样本编号']} 已登记过同名项目「{name}」，不重复立项"
        if as_int(values.get("预计工时"), 0) <= 0:
            return "预计工时必须是大于 0 的整数小时"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "项目编号" in values and str(values["项目编号"]) != entry["项目编号"]:
            return "项目编号是下游引用键，不能改"
        if "样本编号" in values and str(values["样本编号"]) != entry["样本编号"]:
            return "检测项目绑定的样本不能改"
        if "方法编号" in values:
            method = store.find_by("method", "方法编号", values["方法编号"])
            if method is None or method.get("status") != "已发布":
                return f"方法 {values['方法编号']} 当前不可引用，只有已发布的方法才能用于检测"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        if action == "开始检测":
            return self._instrument_problem()
        if action == "登记数值":
            return self._value_problem(entry, values)
        if action == "发起复测":
            return self._retest_problem(entry)
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        sample = store.find_by("sample", "样本编号", entry.get("样本编号"))
        if action == "开始检测":
            self._occupy_instrument(entry)
            if sample is not None and sample.get("status") == "已接收":
                sample["status"] = "检测中"
                sample["revision"] = int(sample.get("revision", 1)) + 1
        elif action == "登记数值":
            self._open_result(entry, values)
        elif action == "发起复测" and sample is not None:
            sample["备注"] = f"{sample.get('备注') or ''}｜项目 {entry['项目编号']} 进入复测".strip("｜")

    def _instrument_problem(self) -> str | None:
        """找一台空闲且校准合格的仪器；找不到就说明卡在哪一台。"""
        blocked: list[str] = []
        for row in store.rows("instrument"):
            if row.get("status") != "空闲":
                continue
            latest = self._latest_calibration(row["仪器编号"])
            if latest is None:
                blocked.append(f"{row['仪器编号']}（无校准记录）")
                continue
            if latest.get("status") in BLOCKED_CALIBRATION:
                blocked.append(f"{row['仪器编号']}（校准{latest.get('status')}）")
                continue
            return None
        if blocked:
            return f"没有可用的空闲仪器：{'、'.join(blocked)}"
        return "当前没有空闲仪器，请先等批次结束或释放仪器"

    def _latest_calibration(self, instrument_code: str) -> dict[str, Any] | None:
        records = [
            row for row in store.rows("calibration")
            if row.get("仪器编号") == instrument_code
        ]
        if not records:
            return None
        return max(records, key=lambda row: int(row.get("id", 0)))

    def _occupy_instrument(self, entry: dict[str, Any]) -> None:
        for row in store.rows("instrument"):
            if row.get("status") != "空闲":
                continue
            latest = self._latest_calibration(row["仪器编号"])
            if latest is None or latest.get("status") in BLOCKED_CALIBRATION:
                continue
            row["status"] = "已排程"
            row["当前占用"] = entry["项目编号"]
            row["pending"] = True
            row["revision"] = int(row.get("revision", 1)) + 1
            row["备注"] = f"{row.get('备注') or ''}｜由项目 {entry['项目编号']} 占用".strip("｜")
            return

    def _value_problem(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        measured = values.get("检测数值")
        if as_float(measured, -1) < 0:
            return "登记数值必须同时给出非负的检测数值"
        if not str(values.get("单位") or "").strip():
            return "登记数值必须同时给出单位"
        in_control = [
            row for row in store.rows("qc")
            if row.get("项目编号") == entry["项目编号"] and row.get("status") == "在控"
        ]
        if not in_control:
            return (
                f"项目 {entry['项目编号']} 没有在控的质控记录，"
                "质控未在控期间不得登记数值"
            )
        return None

    def _open_result(self, entry: dict[str, Any], values: dict[str, Any]) -> None:
        """出值即生成一张待审核结果单；同一项目不会生成第二张未结结果单。"""
        for row in store.rows("result"):
            if row.get("项目编号") == entry["项目编号"] and row.get("status") == "待审核":
                return
        append_row(
            "result",
            {
                "结果单号": f"RESU-{entry['项目编号'][-4:]}-{len(store.rows('result')) + 1:02d}",
                "项目编号": entry["项目编号"],
                "检测数值": str(values.get("检测数值")),
                "单位": str(values.get("单位")),
                "审核人": "",
                "审核结论": "",
                "备注": f"由项目 {entry['项目编号']} 登记数值生成",
            },
            "待审核",
        )

    def _retest_problem(self, entry: dict[str, Any]) -> str | None:
        result_codes = {
            row["结果单号"] for row in store.rows("result")
            if row.get("项目编号") == entry["项目编号"]
        }
        approved = [
            row for row in store.rows("retest")
            if row.get("结果单号") in result_codes and row.get("status") == "已批准"
        ]
        if not approved:
            return f"项目 {entry['项目编号']} 还没有已批准的复测单，不能直接发起复测"
        return None
