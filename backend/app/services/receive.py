"""接收单领域服务：核验结论回写样本状态，并派生存储位或异常单。"""

from __future__ import annotations

import re
from typing import Any

from app.services.base import BaseModuleService, append_row, is_date
from app.store import store

CODE_RE = re.compile(r"^RECE-\d{4}$")
# 外观检查里出现这些词就不能确认接收，必须走拒收或补采。
REJECT_WORDS = ("破损", "泄漏", "松动", "模糊", "污染")


class ReceiveService(BaseModuleService):
    MODULE = "receive"
    ENTITY = "接收单"
    KEY_FIELD = "接收单号"
    LIST_FIELDS = ["接收单号", "样本编号", "接收人", "接收时间", "外观检查", "拒收理由", "备注"]
    REQUIRED_FIELDS = ["接收单号", "样本编号", "接收人", "接收时间", "外观检查"]
    STATUS_ORDER = ["待核验", "已接收", "已拒收", "已补采"]
    ACTION_RULES = {"确认接收": "已接收", "拒收样本": "已拒收", "要求补采": "已补采"}
    ALLOWED_FROM = {
        "确认接收": ("待核验",),
        "拒收样本": ("待核验",),
        "要求补采": ("待核验",),
    }
    NEGATIVE_ACTIONS = ("拒收样本",)
    TOUCHED_MODULES = ("sample", "storage", "abnormal", "task")

    def validate_create(self, values: dict[str, Any]) -> str | None:
        if not CODE_RE.match(str(values.get("接收单号") or "").strip()):
            return "接收单号必须写成 RECE- 加四位数字"
        code = values.get("样本编号")
        sample = store.find_by("sample", "样本编号", code)
        if sample is None:
            return f"样本编号 {code} 没有登记过"
        if sample.get("status") != "待接收":
            return f"样本 {code} 当前为「{sample.get('status')}」，只有待接收的样本才能开接收单"
        open_orders = [
            row["接收单号"] for row in store.rows("receive")
            if row.get("样本编号") == code and row.get("status") == "待核验"
        ]
        if open_orders:
            return f"样本 {code} 已有未核验的接收单 {'、'.join(open_orders)}，不能重复开单"
        if not is_date(values.get("接收时间")):
            return "接收时间必须写成 2026-05-13 这样的日期"
        return None

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        if "接收单号" in values and str(values["接收单号"]) != entry["接收单号"]:
            return "接收单号是下游引用键，不能改"
        if "样本编号" in values and str(values["样本编号"]) != entry["样本编号"]:
            return "接收单绑定的样本不能改"
        return None

    def validate_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> str | None:
        appearance = str(entry.get("外观检查") or "")
        if action == "确认接收":
            hit = [word for word in REJECT_WORDS if word in appearance]
            if hit:
                return f"外观检查记录了「{'、'.join(hit)}」，不能确认接收，请改走拒收或补采"
            return None
        if action == "拒收样本":
            reason = str(entry.get("拒收理由") or "").strip()
            if len(reason) < 4:
                return "拒收必须写明不少于四个字的拒收理由"
            return None
        if action == "要求补采":
            if not str(entry.get("拒收理由") or "").strip():
                return "要求补采必须写明需要补采的原因"
            return None
        return None

    def after_action(self, entry: dict[str, Any], action: str, target: str, remark: str, values: dict[str, Any]) -> None:
        sample = store.find_by("sample", "样本编号", entry.get("样本编号"))
        if sample is None:
            return
        if action == "确认接收":
            sample["status"] = "已接收"
            sample["abnormal"] = False
            sample["pending"] = True
            sample["revision"] = int(sample.get("revision", 1)) + 1
            self._open_storage_slot(sample)
        elif action == "拒收样本":
            sample["abnormal"] = True
            sample["revision"] = int(sample.get("revision", 1)) + 1
            sample["备注"] = f"{sample.get('备注') or ''}｜接收单 {entry['接收单号']} 拒收".strip("｜")
            self._open_abnormal(sample, entry)
        elif action == "要求补采":
            sample["status"] = "待接收"
            sample["abnormal"] = True
            sample["revision"] = int(sample.get("revision", 1)) + 1
            sample["备注"] = f"{sample.get('备注') or ''}｜等待补采".strip("｜")
            task = store.find_by("task", "任务编号", sample.get("任务编号"))
            if task is not None:
                task["备注"] = f"{task.get('备注') or ''}｜样本 {sample['样本编号']} 需补采".strip("｜")

    def _open_storage_slot(self, sample: dict[str, Any]) -> None:
        """确认接收后开一个待入库的存储位；同一样本不会开第二个。"""
        code = sample["样本编号"]
        if any(row.get("样本编号") == code for row in store.rows("storage")):
            return
        append_row(
            "storage",
            {
                "位置编号": f"STOR-{code[-4:]}-{len(store.rows('storage')) + 1:02d}",
                "样本编号": code,
                "冷柜编号": "",
                "层架位置": "",
                "入库人": "",
                "入库时间": "",
                "备注": f"接收单核验通过后自动开出，入库前需补冷柜与层架",
            },
            "待入库",
        )

    def _open_abnormal(self, sample: dict[str, Any], entry: dict[str, Any]) -> None:
        append_row(
            "abnormal",
            {
                "异常单号": f"ABNO-{entry['接收单号'][-4:]}-{len(store.rows('abnormal')) + 1:02d}",
                "样本编号": sample["样本编号"],
                "异常类型": "破损" if "破损" in str(entry.get("外观检查") or "") else "标签不清",
                "发生环节": "样本接收",
                "处理人": "",
                "处理结论": "",
                "备注": f"接收单 {entry['接收单号']} 拒收：{entry.get('拒收理由') or ''}",
            },
            "待处理",
        )
