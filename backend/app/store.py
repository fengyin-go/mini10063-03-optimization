"""模块记录的持久化仓库：一次事务可以同时载入并写回多个模块的记录快照。

每个模块对应 modules 表里的一行 JSON。事务开始时锁定数据库并把本次要改的模块整体读进
内存，业务规则在内存快照上读写，退出时把快照整体写回；中途抛错则整批回滚，因此跨模块
写入要么全部生效、要么全部不生效。
"""

from contextlib import closing, contextmanager
from contextvars import ContextVar
import json
import os
from pathlib import Path
import sqlite3

from app.seed import SEED_ROWS


class Store:
    def __init__(self):
        self.path = Path(os.environ.get("WORKBENCH_DB", "runtime/workbench.sqlite3"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.active: ContextVar = ContextVar("workbench_transaction", default=None)
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS modules (name TEXT PRIMARY KEY, records TEXT NOT NULL)"
            )
            db.executemany(
                "INSERT OR IGNORE INTO modules VALUES (?,?)",
                [
                    (name, json.dumps(rows, ensure_ascii=False))
                    for name, rows in SEED_ROWS.items()
                ],
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    @contextmanager
    def transaction(self, *modules):
        """锁定并载入指定模块；退出时把所有载入过的模块整体写回。"""
        names = tuple(dict.fromkeys(modules))
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            snapshot = {name: self.read(db, name) for name in names}
            token = self.active.set((db, snapshot))
            try:
                yield snapshot
                for name, rows in snapshot.items():
                    db.execute(
                        "UPDATE modules SET records=? WHERE name=?",
                        (json.dumps(rows, ensure_ascii=False), name),
                    )
            finally:
                self.active.reset(token)

    @contextmanager
    def edit(self, module):
        with self.transaction(module) as snapshot:
            yield snapshot[module]

    @staticmethod
    def read(db, module):
        row = db.execute(
            "SELECT records FROM modules WHERE name=?", (module,)
        ).fetchone()
        return json.loads(row[0]) if row else []

    def module_names(self):
        return sorted(SEED_ROWS)

    def rows(self, module):
        """返回该模块的可变记录列表；事务内读到的是同一份内存快照。"""
        active = self.active.get()
        if active:
            db, snapshot = active
            if module not in snapshot:
                snapshot[module] = self.read(db, module)
            return snapshot[module]
        with closing(self.connect()) as db:
            return self.read(db, module)

    def find(self, module, entry_id):
        return next((row for row in self.rows(module) if row["id"] == entry_id), None)

    def find_by(self, module, field, value):
        """按业务键查唯一记录；业务键由各模块自己声明。"""
        if value in (None, ""):
            return None
        return next(
            (row for row in self.rows(module) if str(row.get(field, "")) == str(value)),
            None,
        )

    def count_by(self, module, **conditions):
        total = 0
        for row in self.rows(module):
            if all(str(row.get(field, "")) == str(value) for field, value in conditions.items()):
                total += 1
        return total

    def overview(self):
        with closing(self.connect()) as db:
            modules = []
            for key, encoded in db.execute(
                "SELECT name, records FROM modules ORDER BY name"
            ):
                rows = json.loads(encoded)
                modules.append(
                    dict(
                        name=key,
                        created=len(rows),
                        pending=sum(bool(r.get("pending")) for r in rows),
                        abnormal=sum(bool(r.get("abnormal")) for r in rows),
                    )
                )
        cards = [{"label": "业务模块", "value": len(modules)}]
        for field, label in [
            ("created", "记录总数"),
            ("pending", "待处理"),
            ("abnormal", "异常量"),
        ]:
            cards.append({"label": label, "value": sum(row[field] for row in modules)})
        return {"cards": cards, "modules": modules}


store = Store()
