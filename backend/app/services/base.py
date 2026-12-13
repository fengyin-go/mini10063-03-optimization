"""模块服务基类：状态机、幂等重放、跨模块读写骨架。

各模块文件只声明自己的字段、允许的前置状态和业务校验，通用流程留在这里：
登记时先查业务键是否已存在（重复提交按原记录返回），动作时先看是否已经处于目标状态
（重复送达不重复执行副作用），再按模块自己写的规则校验，最后由模块自己决定要回写哪些
下游模块。
"""

from __future__ import annotations

from typing import Any

from app.store import store

# 每份样本的采样成本：把课题经费额度折算成可派发的采样数量上限。
SAMPLE_UNIT_COST = 200


class BaseModuleService:
    MODULE = ""
    ENTITY = ""
    LIST_FIELDS: list[str] = []
    REQUIRED_FIELDS: list[str] = []
    STATUS_ORDER: list[str] = []
    ACTION_RULES: dict[str, str] = {}
    ALLOWED_FROM: dict[str, tuple[str, ...]] = {}
    NEGATIVE_ACTIONS: tuple[str, ...] = ()
    KEY_FIELD = ""
    # 本模块动作可能回写的其他模块；事务会把它们一起载入并在提交时写回。
    TOUCHED_MODULES: tuple[str, ...] = ()

    # ---------------------------------------------------------------- 查询
    def list_entries(
        self,
        *,
        filters: dict[str, str] | None = None,
        keyword: str | None = None,
        status: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        rows = sorted(store.rows(self.MODULE), key=lambda row: int(row.get("id", 0)))
        for field, expected in (filters or {}).items():
            if field in self.LIST_FIELDS:
                rows = [
                    row for row in rows
                    if expected.casefold() in str(row.get(field, "")).casefold()
                ]
        if keyword and self.LIST_FIELDS:
            field = self.LIST_FIELDS[0]
            rows = [row for row in rows if keyword.casefold() in str(row.get(field, "")).casefold()]
        if status:
            rows = [row for row in rows if row.get("status") == status]
        total = len(rows)
        start = (page - 1) * size
        return rows[start:start + size], total

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        return store.find(self.MODULE, entry_id)

    # ---------------------------------------------------------------- 登记
    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
        with store.transaction(self.MODULE, *self.TOUCHED_MODULES):
            return self._create_entry(values)

    def _create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
        missing = [
            field for field in self.REQUIRED_FIELDS
            if not str(values.get(field) or "").strip()
        ]
        if missing:
            return None, f"缺少必填字段：{'、'.join(missing)}"
        if self.KEY_FIELD:
            duplicate = store.find_by(self.MODULE, self.KEY_FIELD, values.get(self.KEY_FIELD))
            if duplicate is not None:
                return duplicate, f"{self.ENTITY}编号已存在，按原记录返回，未重复登记"
        problem = self.validate_create(values)
        if problem:
            return None, problem
        rows = store.rows(self.MODULE)
        entry: dict[str, Any] = {"id": max((int(row.get("id", 0)) for row in rows), default=0) + 1}
        entry.update({field: values.get(field) for field in self.LIST_FIELDS})
        entry["status"] = self.STATUS_ORDER[0]
        entry["pending"] = True
        entry["abnormal"] = False
        entry["revision"] = 1
        rows.append(entry)
        self.after_create(entry, values)
        return entry, f"{self.ENTITY}已登记"

    def validate_create(self, values: dict[str, Any]) -> str | None:
        """模块自己的登记规则；返回拒绝原因或 None。"""
        return None

    def after_create(self, entry: dict[str, Any], values: dict[str, Any]) -> None:
        """登记成功后要派生或回写的下游记录。"""
        return None

    # ---------------------------------------------------------------- 动作
    def run_action(
        self,
        entry_id: int,
        action: str,
        remark: str = "",
        values: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        with store.transaction(self.MODULE, *self.TOUCHED_MODULES):
            return self._run_action(entry_id, action, remark, values or {})

    def _run_action(
        self,
        entry_id: int,
        action: str,
        remark: str,
        values: dict[str, Any],
    ) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在"
        target = self.ACTION_RULES.get(action)
        if target is None:
            return None, f"动作「{action}」不属于{self.ENTITY}可执行范围"
        if entry.get("status") == target:
            return entry, f"{self.ENTITY}已处于「{target}」，重复送达不重复执行"
        allowed = self.ALLOWED_FROM.get(action)
        if allowed and entry.get("status") not in allowed:
            return None, f"{self.ENTITY}当前为「{entry.get('status')}」，不能执行「{action}」"
        # 补录字段先只在候选视图里生效；校验不通过时原记录一个字段都不能变。
        staged = {field: values[field] for field in self.LIST_FIELDS if field in values}
        problem = self.validate_action({**entry, **staged}, action, target, remark, values)
        if problem:
            return None, problem
        entry.update(staged)
        entry["status"] = target
        entry["revision"] = int(entry.get("revision", 1)) + 1
        entry["pending"] = target != self.STATUS_ORDER[-1]
        entry["abnormal"] = action in self.NEGATIVE_ACTIONS
        if remark and "备注" in self.LIST_FIELDS:
            entry["备注"] = f"{entry.get('备注') or ''}｜{remark}".strip("｜")
        self.after_action(entry, action, target, remark, values)
        return entry, f"{self.ENTITY}已{action}"

    def validate_action(
        self,
        entry: dict[str, Any],
        action: str,
        target: str,
        remark: str,
        values: dict[str, Any],
    ) -> str | None:
        """模块自己的动作前置条件；返回拒绝原因或 None。"""
        return None

    def after_action(
        self,
        entry: dict[str, Any],
        action: str,
        target: str,
        remark: str,
        values: dict[str, Any],
    ) -> None:
        """动作生效后要回写的下游模块记录。"""
        return None

    # ---------------------------------------------------------------- 改字段
    def update_entry(
        self,
        entry_id: int,
        values: dict[str, Any],
        expected_revision: int | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        with store.transaction(self.MODULE, *self.TOUCHED_MODULES):
            return self._update_entry(entry_id, values, expected_revision)

    def _update_entry(
        self,
        entry_id: int,
        values: dict[str, Any],
        expected_revision: int | None,
    ) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return None, f"{self.ENTITY} {entry_id} 不存在"
        current = int(entry.get("revision", 1))
        if expected_revision is not None and int(expected_revision) != current:
            return None, (
                f"{self.ENTITY}已被他人修改到第 {current} 版，"
                f"你提交的是第 {int(expected_revision)} 版，请刷新后重试"
            )
        if entry.get("status") != self.STATUS_ORDER[0]:
            return None, f"{self.ENTITY}已进入「{entry.get('status')}」，字段不再允许修改"
        problem = self.validate_update(entry, values)
        if problem:
            return None, problem
        for field in self.LIST_FIELDS:
            if field in values:
                entry[field] = values[field]
        entry["revision"] = current + 1
        self.after_update(entry, values)
        return entry, f"{self.ENTITY}已更新到第 {current + 1} 版"

    def validate_update(self, entry: dict[str, Any], values: dict[str, Any]) -> str | None:
        """模块自己的改字段规则；返回拒绝原因或 None。"""
        return None

    def after_update(self, entry: dict[str, Any], values: dict[str, Any]) -> None:
        """改字段后要回写的下游记录。"""
        return None

    # ---------------------------------------------------------------- 汇总
    def domain_snapshot(self) -> dict[str, Any]:
        """返回本模块的状态统计与业务对象，供其他模块和总览读取。"""
        rows = store.rows(self.MODULE)
        by_status = {
            status: sum(1 for row in rows if row.get("status") == status)
            for status in self.STATUS_ORDER
        }
        return {
            "module": self.MODULE,
            "entity": self.ENTITY,
            "artifact": f"{self.ENTITY}状态记录",
            "count": len(rows),
            "by_status": by_status,
            "abnormal": sum(1 for row in rows if row.get("abnormal")),
        }


# ---------------------------------------------------------------- 共享小工具
def as_int(value: Any, default: int = 0) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return default


def is_date(value: Any) -> bool:
    text = str(value or "").strip()
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        return False
    parts = text.split("-")
    return all(part.isdigit() for part in parts) and 1 <= int(parts[1]) <= 12 and 1 <= int(parts[2]) <= 31


def date_range(value: Any) -> tuple[str, str] | None:
    """解析「起~止」形式的区间字段。"""
    text = str(value or "").strip()
    for sep in ("~", "至", "—", "到"):
        if sep in text:
            start, _, end = text.partition(sep)
            start, end = start.strip(), end.strip()
            if is_date(start) and is_date(end):
                return start, end
            return None
    return None


def append_row(module: str, values: dict[str, Any], status: str) -> dict[str, Any]:
    """在事务内给下游模块追加一条记录。"""
    rows = store.rows(module)
    entry: dict[str, Any] = {"id": max((int(row.get("id", 0)) for row in rows), default=0) + 1}
    entry.update(values)
    entry["status"] = status
    entry["pending"] = True
    entry["abnormal"] = False
    entry["revision"] = 1
    rows.append(entry)
    return entry
