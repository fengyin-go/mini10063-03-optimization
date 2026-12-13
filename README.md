# 实验室样本流转台

采样员、检测员与审核人围绕样本从采集到报告签发逐环交接，任何复测和销毁都要有可回查的记录。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8020/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5193/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8020`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 课题登记 | `project` | 课题 | 课题编号、课题名称、委托单位 |
| 采样任务 | `task` | 采样任务 | 任务编号、课题编号、采样地点 |
| 样本登记 | `sample` | 样本 | 样本编号、任务编号、样本类型 |
| 接收单 | `receive` | 接收单 | 接收单号、样本编号、接收人 |
| 检测项目 | `item` | 检测项目 | 项目编号、样本编号、项目名称 |
| 仪器排程 | `instrument` | 仪器 | 仪器编号、仪器名称、所在实验室 |
| 试剂领用 | `reagent` | 试剂领用 | 领用单号、试剂名称、批号 |
| 质控记录 | `qc` | 质控记录 | 质控编号、项目编号、质控品批号 |
| 结果审核 | `result` | 结果单 | 结果单号、项目编号、检测数值 |
| 报告签发 | `report` | 报告 | 报告编号、课题编号、报告版本 |
| 复测申请 | `retest` | 复测单 | 复测单号、结果单号、复测原因 |
| 存储位置 | `storage` | 存储位 | 位置编号、样本编号、冷柜编号 |
| 交接记录 | `handover` | 交接单 | 交接单号、样本编号、交出人 |
| 异常处理 | `abnormal` | 异常单 | 异常单号、样本编号、异常类型 |
| 留样管理 | `retain` | 留样 | 留样编号、样本编号、留样量 |
| 样本销毁 | `dispose` | 销毁单 | 销毁单号、样本编号、销毁方式 |
| 方法版本 | `method` | 方法 | 方法编号、方法名称、版本号 |
| 检测批次 | `batch` | 检测批次 | 批次编号、仪器编号、批次数量 |
| 设备校准 | `calibration` | 校准记录 | 校准编号、仪器编号、校准项目 |
| 归档单 | `archive` | 归档单 | 归档单号、课题编号、归档内容 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
