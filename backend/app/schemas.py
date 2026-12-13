"""通用接口契约；模块字段由领域服务持有，不再为每个模块复制一份模型类。"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = 1
    size: int = 20


class ActionResult(BaseModel):
    ok: bool
    message: str
    entry: dict[str, Any] | None = None


class EntryPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None


class UpdatePayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    # 调用方读到的记录版本；与库中版本不一致时拒绝写入。
    expected_revision: int | None = None


class ActionPayload(BaseModel):
    action: str
    remark: str | None = None
    # 动作执行时一并补录的字段，例如登记数值时给出的检测数值与单位。
    values: dict[str, Any] = Field(default_factory=dict)
