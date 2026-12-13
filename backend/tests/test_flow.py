"""跨模块业务链路断言：重复提交、额度、质控闸门、占用冲突、版本冲突与销毁留痕。

每个用例先把内存快照恢复成示例数据，再走真实的领域服务接口，最后断言数据库里的实际
记录，而不是只断言返回值或调用次数。
"""

from __future__ import annotations

import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))
os.environ.setdefault(
    "WORKBENCH_DB", str(Path(tempfile.mkdtemp(prefix="lab-flow-test-")) / "test.sqlite3")
)

from app.seed import SEED_ROWS  # noqa: E402
from app.services import service_for  # noqa: E402
from app.services.chain import blockers, sample_chain  # noqa: E402
from app.store import store  # noqa: E402


def reset_store() -> None:
    with store.transaction(*SEED_ROWS) as snapshot:
        for name, rows in SEED_ROWS.items():
            snapshot[name][:] = copy.deepcopy(rows)


def service(key: str):
    found = service_for(key)
    assert found is not None, key
    return found


def find(key: str, field: str, value: str) -> dict:
    row = store.find_by(key, field, value)
    assert row is not None, f"{key}.{field}={value} 不存在"
    return row


def patch(key: str, field: str, value: str, **changes) -> None:
    """测试夹具：在事务里把记录摆到待测的前置状态（业务接口不允许改已生效的字段）。"""
    with store.transaction(key):
        row = store.find_by(key, field, value)
        assert row is not None, f"{key}.{field}={value} 不存在"
        row.update(changes)


class FlowTestCase(unittest.TestCase):
    def setUp(self) -> None:
        reset_store()

    # ---------------------------------------------------------- 课题与任务
    def test_approval_derives_one_task_and_replay_keeps_it(self):
        projects = service("project")
        entry, message = projects.create_entry({
            "课题编号": "PROJ-0009",
            "课题名称": "城东地下水硝酸盐调查",
            "委托单位": "市生态环境局",
            "负责人": "周敏",
            "起止日期": "2026-07-01~2026-12-31",
            "经费额度": "6000",
        })
        self.assertIsNotNone(entry, message)
        entry, message = projects.run_action(entry["id"], "提交立项")
        self.assertEqual(entry["status"], "已立项", message)
        derived = find("task", "任务编号", "TASK-0009-01")
        self.assertEqual(derived["课题编号"], "PROJ-0009")
        self.assertEqual(derived["执行人"], "周敏")
        # 重复送达同一动作不重复派生
        _, message = projects.run_action(entry["id"], "提交立项")
        self.assertIn("重复送达不重复执行", message)
        self.assertEqual(store.count_by("task", 课题编号="PROJ-0009"), 1)

    def test_duplicate_business_key_returns_original_record(self):
        samples = service("sample")
        entry, message = samples.create_entry({
            "样本编号": "SAMP-0001",
            "任务编号": "TASK-0002",
            "样本类型": "水样",
            "采集时间": "2026-06-09",
            "采样人": "陈野",
            "保存条件": "冷藏",
        })
        self.assertEqual(entry["id"], find("sample", "样本编号", "SAMP-0001")["id"])
        self.assertIn("按原记录返回", message)
        self.assertEqual(store.count_by("sample", 样本编号="SAMP-0001"), 1)

    def test_dispatch_rejects_over_quota_and_completion_needs_samples(self):
        tasks = service("task")
        task = find("task", "任务编号", "TASK-0003")
        entry, message = tasks.run_action(task["id"], "派发任务")
        self.assertIsNone(entry)
        self.assertIn("执行人", message)
        patch("task", "任务编号", "TASK-0003", 执行人="赵宁")
        entry, message = tasks.run_action(task["id"], "派发任务")
        self.assertEqual(entry["status"], "已派发", message)
        project = find("project", "课题编号", "PROJ-0002")
        self.assertIn("已派发 TASK-0003", project["备注"])

        over = tasks.create_entry({
            "任务编号": "TASK-0004",
            "课题编号": "PROJ-0002",
            "采样地点": "城北水厂二泵房",
            "采样数量": "700",
            "计划日期": "2026-06-25",
            "执行人": "赵宁",
        })[0]
        entry, message = tasks.run_action(over["id"], "派发任务")
        self.assertIsNone(entry)
        self.assertIn("超出", message)

        entry, message = tasks.run_action(task["id"], "完成任务")
        self.assertIsNone(entry)
        self.assertIn("还差 3 份", message)

    def test_sample_registration_respects_task_quota(self):
        samples = service("sample")
        self.assertEqual(find("task", "任务编号", "TASK-0002")["采样数量"], "4")
        for index in (10, 11, 12):
            entry, message = samples.create_entry({
                "样本编号": f"SAMP-00{index}",
                "任务编号": "TASK-0002",
                "样本类型": "水样",
                "采集时间": "2026-06-08",
                "采样人": "陈野",
                "保存条件": "冷藏",
            })
            self.assertIsNotNone(entry, message)
        entry, message = samples.create_entry({
            "样本编号": "SAMP-0013",
            "任务编号": "TASK-0002",
            "样本类型": "水样",
            "采集时间": "2026-06-08",
            "采样人": "陈野",
            "保存条件": "冷藏",
        })
        self.assertIsNone(entry)
        self.assertIn("已收齐", message)
        self.assertEqual(store.count_by("sample", 任务编号="TASK-0002"), 4)

    # ---------------------------------------------------------- 接收与存储
    def test_accept_opens_storage_slot_and_reject_opens_abnormal(self):
        receives = service("receive")
        order = find("receive", "接收单号", "RECE-0003")
        entry, message = receives.run_action(order["id"], "确认接收")
        self.assertIsNone(entry)
        self.assertIn("不能确认接收", message)

        entry, message = receives.run_action(order["id"], "拒收样本")
        self.assertIsNone(entry)
        self.assertIn("拒收理由", message)

        patch("receive", "接收单号", "RECE-0003", 拒收理由="瓶盖松动且标签无法辨认")
        entry, message = receives.run_action(order["id"], "拒收样本")
        self.assertEqual(entry["status"], "已拒收", message)
        sample = find("sample", "样本编号", "SAMP-0003")
        self.assertTrue(sample["abnormal"])
        opened = [
            row for row in store.rows("abnormal")
            if "RECE-0003" in str(row.get("备注") or "")
        ]
        self.assertEqual(len(opened), 1)
        self.assertEqual(opened[0]["发生环节"], "样本接收")
        self.assertEqual(opened[0]["status"], "待处理")
        self.assertEqual(opened[0]["异常类型"], "标签不清")

        second = find("receive", "接收单号", "RECE-0001")
        entry, message = receives.run_action(second["id"], "确认接收")
        self.assertIn("重复送达不重复执行", message)

    def test_accept_creates_single_pending_storage_slot(self):
        receives = service("receive")
        order = find("receive", "接收单号", "RECE-0003")
        patch("receive", "接收单号", "RECE-0003", 外观检查="容器完好、标签已补贴")
        entry, message = receives.run_action(order["id"], "确认接收")
        self.assertEqual(entry["status"], "已接收", message)
        sample = find("sample", "样本编号", "SAMP-0003")
        self.assertEqual(sample["status"], "已接收")
        self.assertEqual(store.count_by("storage", 样本编号="SAMP-0003"), 1)
        slot = find("storage", "样本编号", "SAMP-0003")
        self.assertEqual(slot["status"], "待入库")

    def test_storage_slot_is_exclusive_and_removal_needs_handover(self):
        storages = service("storage")
        slot = find("storage", "位置编号", "STOR-0003")
        entry, message = storages.run_action(slot["id"], "办理入库")
        self.assertIsNone(entry)
        self.assertIn("入库人", message)
        patch("storage", "位置编号", "STOR-0003", 入库人="吴桐", 冷柜编号="CF-01", 层架位置="A-02")
        entry, message = storages.run_action(slot["id"], "办理入库")
        self.assertIsNone(entry)
        self.assertIn("已被位置 STOR-0001 占用", message)

        patch("storage", "位置编号", "STOR-0003", 层架位置="B-09")
        entry, message = storages.run_action(slot["id"], "办理入库")
        self.assertEqual(entry["status"], "在库", message)

        in_store = find("storage", "位置编号", "STOR-0002")
        entry, message = storages.run_action(in_store["id"], "取出样本")
        self.assertIsNone(entry)
        self.assertIn("已确认的交接单", message)

    def test_handover_confirmation_unlocks_removal(self):
        handovers = service("handover")
        order = find("handover", "交接单号", "HAND-0002")
        entry, message = handovers.run_action(order["id"], "确认接收")
        self.assertEqual(entry["status"], "已确认", message)
        slot = find("storage", "位置编号", "STOR-0002")
        self.assertIn("可办理取出", slot["备注"])
        entry, message = handovers.run_action(order["id"], "撤回交接")
        self.assertIsNone(entry)
        self.assertIn("不能执行「撤回交接」", message)

    # ---------------------------------------------------------- 检测与质控
    def test_start_testing_needs_free_calibrated_instrument(self):
        items = service("item")
        item = find("item", "项目编号", "ITEM-0003")
        entry, message = items.run_action(item["id"], "开始检测")
        self.assertIsNone(entry)
        self.assertIn("没有可用的空闲仪器", message)
        self.assertIn("INST-0002", message)

    def test_value_registration_is_blocked_without_in_control_qc(self):
        items = service("item")
        item = find("item", "项目编号", "ITEM-0001")
        entry, message = items.run_action(
            item["id"], "登记数值", "", {"检测数值": "0.021", "单位": "mg/L"})
        self.assertEqual(entry["status"], "已出值", message)
        results = [row for row in store.rows("result") if row["项目编号"] == "ITEM-0001"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["检测数值"], "0.021")

        patch("item", "项目编号", "ITEM-0002", status="检测中")
        blocked = find("item", "项目编号", "ITEM-0002")
        entry, message = items.run_action(
            blocked["id"], "登记数值", "", {"检测数值": "0.012", "单位": "mg/L"})
        self.assertIsNone(entry)
        self.assertIn("没有在控的质控记录", message)

    def test_qc_out_of_control_blocks_value_and_opens_abnormal(self):
        qcs = service("qc")
        record = find("qc", "质控编号", "QC-0003")
        entry, message = qcs.run_action(record["id"], "判定在控")
        self.assertEqual(entry["status"], "在控", message)
        self.assertEqual(entry["判定结论"], "在控")

        reset_store()
        record = find("qc", "质控编号", "QC-0003")
        patch("qc", "质控编号", "QC-0003", 质控结果="91.0")
        entry, message = qcs.run_action(record["id"], "判定在控")
        self.assertIsNone(entry)
        self.assertIn("不能判在控", message)
        entry, message = qcs.run_action(record["id"], "判定失控")
        self.assertEqual(entry["status"], "失控", message)
        self.assertTrue(find("item", "项目编号", "ITEM-0004")["abnormal"])
        self.assertEqual(store.count_by("abnormal", 发生环节="质控判定"), 1)

        entry, message = qcs.run_action(record["id"], "处理失控", "", {"处理结论": "已重新配制质控品并复测"})
        self.assertEqual(entry["status"], "已处理", message)
        self.assertFalse(find("item", "项目编号", "ITEM-0004")["abnormal"])

    def test_method_publish_supersedes_old_version_and_stop_is_blocked(self):
        methods = service("method")
        entry, message = methods.create_entry({
            "方法编号": "METH-0004",
            "方法名称": "水质重金属电感耦合等离子体质谱法",
            "版本号": "v3",
            "适用范围": "水样、土壤",
            "维护人": "郑楠",
            "生效日期": "2026-07-01",
        })
        self.assertIsNotNone(entry, message)
        entry, message = methods.run_action(entry["id"], "发布方法")
        self.assertEqual(entry["status"], "已发布", message)
        self.assertEqual(find("method", "方法编号", "METH-0001")["status"], "已替代")

        older, message = methods.create_entry({
            "方法编号": "METH-0005",
            "方法名称": "水质重金属电感耦合等离子体质谱法",
            "版本号": "v1",
            "适用范围": "水样、土壤",
            "维护人": "郑楠",
            "生效日期": "2026-08-01",
        })
        self.assertIsNotNone(older, message)
        entry, message = methods.run_action(older["id"], "发布方法")
        self.assertIsNone(entry)
        self.assertIn("新版本号必须高于现行版本", message)

        published = find("method", "方法编号", "METH-0002")
        entry, message = methods.run_action(published["id"], "停用方法")
        self.assertIsNone(entry)
        self.assertIn("仍被在检项目", message)

    # ---------------------------------------------------------- 审核与报告
    def test_result_actions_write_back_item_and_open_retest(self):
        results = service("result")
        order = find("result", "结果单号", "RESU-0001")
        entry, message = results.run_action(order["id"], "通过审核")
        self.assertIsNone(entry)
        self.assertIn("审核结论", message)

        patch("result", "结果单号", "RESU-0001", 审核人="沈岚", 审核结论="数值与质控记录不符")
        entry, message = results.run_action(order["id"], "退回结果")
        self.assertIsNone(entry)
        self.assertIn("仍失控", message)

        qcs = service("qc")
        qcs.run_action(find("qc", "质控编号", "QC-0002")["id"], "处理失控", "", {"处理结论": "已重新校准并复测在控"})
        entry, message = results.run_action(order["id"], "退回结果")
        self.assertEqual(entry["status"], "已退回", message)
        self.assertEqual(find("item", "项目编号", "ITEM-0002")["status"], "检测中")

        entry, message = results.run_action(order["id"], "发起复测", "退回后需重新出值")
        self.assertEqual(entry["status"], "已复测", message)
        opened = [
            row for row in store.rows("retest")
            if row["结果单号"] == "RESU-0001" and row["status"] == "待审批"
        ]
        self.assertEqual(len(opened), 1)
        self.assertEqual(opened[0]["复测单号"], "RETE-0001")
        self.assertEqual(opened[0]["复测项目"], "镉含量")

    def test_retest_approval_reopens_item(self):
        retests = service("retest")
        order = find("retest", "复测单号", "RETE-0001")
        entry, message = retests.run_action(order["id"], "批准复测")
        self.assertIsNone(entry)
        self.assertIn("仍失控", message)

        qcs = service("qc")
        qcs.run_action(find("qc", "质控编号", "QC-0002")["id"], "处理失控", "", {"处理结论": "已重新校准并复测在控"})
        entry, message = retests.run_action(order["id"], "批准复测")
        self.assertEqual(entry["status"], "已批准", message)
        self.assertEqual(find("item", "项目编号", "ITEM-0002")["status"], "待检测")

    def test_report_gate_and_single_signed_version(self):
        reports = service("report")
        report = find("report", "报告编号", "REPO-0001")
        entry, message = reports.run_action(report["id"], "提交签发")
        self.assertIsNone(entry)
        self.assertIn("未通过审核的结果单", message)

        results = service("result")
        order = find("result", "结果单号", "RESU-0001")
        patch("result", "结果单号", "RESU-0001", 审核人="沈岚", 审核结论="数值可用")
        entry, message = results.run_action(order["id"], "通过审核")
        self.assertEqual(entry["status"], "已通过", message)
        returned = find("result", "结果单号", "RESU-0003")
        entry, message = results.run_action(returned["id"], "发起复测", "培养基到货后重新出值")
        self.assertEqual(entry["status"], "已复测", message)

        entry, message = reports.run_action(report["id"], "提交签发")
        self.assertEqual(entry["status"], "待签发", message)
        entry, message = reports.run_action(report["id"], "签发报告", "", {"签发人": "沈岚"})
        self.assertEqual(entry["status"], "已签发", message)
        self.assertTrue(entry["签发时间"])

        second = find("report", "报告编号", "REPO-0003")
        patch("report", "报告编号", "REPO-0003", 课题编号="PROJ-0001", 报告版本="v2")
        entry, message = reports.run_action(second["id"], "提交签发")
        self.assertEqual(entry["status"], "待签发", message)
        entry, message = reports.run_action(second["id"], "签发报告", "", {"签发人": "沈岚"})
        self.assertIsNone(entry)
        self.assertIn("已有生效报告", message)

    def test_archive_requires_signed_report(self):
        archives = service("archive")
        order = find("archive", "归档单号", "ARCH-0002")
        patch("archive", "归档单号", "ARCH-0002", 归档位置="档案室三层", 归档人="周敏")
        entry, message = archives.run_action(order["id"], "执行归档")
        self.assertIsNone(entry)
        self.assertIn("还没有已签发的报告", message)

        signed = find("archive", "归档单号", "ARCH-0001")
        entry, message = archives.run_action(signed["id"], "登记调阅", "委托单位复查原始记录")
        self.assertEqual(entry["status"], "已调阅", message)
        self.assertIn("调阅：", entry["备注"])

    # ---------------------------------------------------------- 批次与校准
    def test_overdue_calibration_blocks_batch_and_schedule(self):
        batches = service("batch")
        batch = find("batch", "批次编号", "BATC-0002")
        entry, message = batches.run_action(batch["id"], "开始批次")
        self.assertIsNone(entry)
        self.assertIn("已超期", message)

        instruments = service("instrument")
        instrument = find("instrument", "仪器编号", "INST-0002")
        entry, message = instruments.run_action(
            instrument["id"], "排程仪器", "", {"当前占用": "BATC-0002"})
        self.assertIsNone(entry)
        self.assertIn("超期或停用期间不得排程", message)

    def test_calibration_overdue_aborts_running_batch(self):
        batches = service("batch")
        running = find("batch", "批次编号", "BATC-0001")
        batches.run_action(running["id"], "中止批次", "仪器需要重新校准")
        self.assertEqual(find("batch", "批次编号", "BATC-0001")["status"], "已中止")
        self.assertEqual(find("instrument", "仪器编号", "INST-0001")["status"], "空闲")

        reset_store()
        calibrations = service("calibration")
        record = find("calibration", "校准编号", "CALI-0001")
        patch("calibration", "校准编号", "CALI-0001", 下次校准日="2026-01-01")
        entry, message = calibrations.run_action(record["id"], "标记超期")
        self.assertEqual(entry["status"], "已超期", message)
        self.assertEqual(find("batch", "批次编号", "BATC-0001")["status"], "已中止")
        self.assertTrue(find("instrument", "仪器编号", "INST-0001")["abnormal"])

    def test_calibration_result_must_be_filled(self):
        calibrations = service("calibration")
        record, message = calibrations.create_entry({
            "校准编号": "CALI-0009",
            "仪器编号": "INST-0002",
            "校准项目": "灵敏度复校",
            "校准人": "孙鹏",
            "下次校准日": "2026-12-01",
        })
        self.assertIsNotNone(record, message)
        entry, message = calibrations.run_action(record["id"], "完成校准")
        self.assertIsNone(entry)
        self.assertIn("校准结果", message)
        entry, message = calibrations.run_action(record["id"], "完成校准", "", {"校准结果": "合格"})
        self.assertEqual(entry["status"], "已校准", message)
        self.assertEqual(find("instrument", "仪器编号", "INST-0002")["status"], "空闲")

        failed, message = calibrations.create_entry({
            "校准编号": "CALI-0010",
            "仪器编号": "INST-0002",
            "校准项目": "分辨率复校",
            "校准人": "孙鹏",
            "下次校准日": "2026-12-01",
        })
        self.assertIsNotNone(failed, message)
        entry, message = calibrations.run_action(failed["id"], "完成校准", "", {"校准结果": "不合格"})
        self.assertEqual(entry["status"], "已校准", message)
        self.assertEqual(find("instrument", "仪器编号", "INST-0002")["status"], "已停用")

    # ---------------------------------------------------------- 销毁与留样
    def test_dispose_approval_needs_closed_chain_and_execution_releases(self):
        sample, message = service("sample").create_entry({
            "样本编号": "SAMP-0011",
            "任务编号": "TASK-0002",
            "样本类型": "水样",
            "采集时间": "2026-06-08",
            "采样人": "陈野",
            "保存条件": "冷藏",
        })
        self.assertIsNotNone(sample, message)
        order, message = service("receive").create_entry({
            "接收单号": "RECE-0011",
            "样本编号": "SAMP-0011",
            "接收人": "吴桐",
            "接收时间": "2026-06-09",
            "外观检查": "容器完好",
        })
        self.assertIsNotNone(order, message)
        entry, message = service("receive").run_action(order["id"], "确认接收")
        self.assertEqual(entry["status"], "已接收", message)
        slot = find("storage", "样本编号", "SAMP-0011")
        entry, message = service("storage").run_action(slot["id"], "办理入库", "", {
            "冷柜编号": "CF-03", "层架位置": "C-01", "入库人": "吴桐", "入库时间": "2026-06-09",
        })
        self.assertEqual(entry["status"], "在库", message)
        keep, message = service("retain").create_entry({
            "留样编号": "RETA-0011",
            "样本编号": "SAMP-0011",
            "留样量": "300",
            "留样期限": "2027-06-08",
        })
        self.assertIsNotNone(keep, message)
        entry, message = service("retain").run_action(
            keep["id"], "办理留样", "", {"留样位置": "CF-03/C-01", "管理人": "吴桐"})
        self.assertEqual(entry["status"], "已留样", message)

        disposes = service("dispose")
        order, message = disposes.create_entry({
            "销毁单号": "DISP-0011",
            "样本编号": "SAMP-0011",
            "销毁方式": "高温灭菌",
            "销毁数量": "1",
            "申请人": "吴桐",
        })
        self.assertIsNotNone(order, message)
        entry, message = disposes.run_action(order["id"], "批准销毁")
        self.assertEqual(entry["status"], "已批准", message)

        entry, message = disposes.run_action(order["id"], "执行销毁")
        self.assertEqual(entry["status"], "已销毁", message)
        self.assertEqual(find("storage", "样本编号", "SAMP-0011")["status"], "已释放")
        self.assertEqual(find("retain", "留样编号", "RETA-0011")["status"], "已处置")
        self.assertIn("已按 DISP-0011 销毁", find("sample", "样本编号", "SAMP-0011")["备注"])

    def test_dispose_blocked_while_items_are_open(self):
        disposes = service("dispose")
        order, message = disposes.create_entry({
            "销毁单号": "DISP-0004",
            "样本编号": "SAMP-0001",
            "销毁方式": "焚烧",
            "销毁数量": "1",
            "申请人": "吴桐",
        })
        self.assertIsNotNone(order, message)
        entry, message = disposes.run_action(order["id"], "批准销毁")
        self.assertIsNone(entry)
        self.assertIn("不能批准销毁", message)
        self.assertEqual(find("dispose", "销毁单号", "DISP-0004")["status"], "待审批")

    def test_retain_slot_is_exclusive_and_disposal_needs_approval(self):
        retains = service("retain")
        record = find("retain", "留样编号", "RETA-0003")
        entry, message = retains.run_action(
            record["id"], "办理留样", "", {"留样位置": "CF-01/A-02", "管理人": "吴桐"})
        self.assertIsNone(entry)
        self.assertIn("已被留样 RETA-0001 占用", message)

        expired = find("retain", "留样编号", "RETA-0002")
        entry, message = retains.run_action(expired["id"], "处置留样")
        self.assertIsNone(entry)
        self.assertIn("还没有已批准的销毁单", message)

    # ---------------------------------------------------------- 冲突与链路
    def test_stale_revision_is_rejected_instead_of_overwriting(self):
        tasks = service("task")
        task = find("task", "任务编号", "TASK-0003")
        entry, message = tasks.update_entry(task["id"], {"采样地点": "城北水厂取水口"}, 1)
        self.assertEqual(entry["采样地点"], "城北水厂取水口", message)
        self.assertEqual(entry["revision"], 2)

        entry, message = tasks.update_entry(task["id"], {"采样地点": "城北水厂二泵房"}, 1)
        self.assertIsNone(entry)
        self.assertIn("已被他人修改到第 2 版", message)
        self.assertEqual(find("task", "任务编号", "TASK-0003")["采样地点"], "城北水厂取水口")

    def test_fields_are_locked_once_record_left_initial_status(self):
        tasks = service("task")
        task = find("task", "任务编号", "TASK-0001")
        entry, message = tasks.update_entry(task["id"], {"采样地点": "别处"})
        self.assertIsNone(entry)
        self.assertIn("字段不再允许修改", message)

    def test_chain_view_reports_blockers_and_steps(self):
        view = sample_chain("SAMP-0001")
        self.assertIsNotNone(view)
        titles = [step["title"] for step in view["steps"]]
        self.assertIn("检测项目", titles)
        self.assertIn("样本销毁", titles)
        reasons = blockers("SAMP-0001")
        self.assertTrue(any("质控 QC-0002 失控" in reason for reason in reasons))
        self.assertTrue(any("存储位置 STOR-0001" in reason for reason in reasons))
        self.assertIsNone(sample_chain("SAMP-9999"))

    def test_abnormal_closure_requires_all_orders_closed(self):
        abnormals = service("abnormal")
        order = find("abnormal", "异常单号", "ABNO-0001")
        entry, message = abnormals.run_action(order["id"], "闭环异常")
        self.assertIsNone(entry)
        self.assertIn("处理结论", message)
        patch("abnormal", "异常单号", "ABNO-0001", 处理结论="复测结果一致，异常解除")
        entry, message = abnormals.run_action(order["id"], "闭环异常")
        self.assertEqual(entry["status"], "已闭环", message)
        self.assertFalse(find("sample", "样本编号", "SAMP-0001")["abnormal"])


if __name__ == "__main__":
    unittest.main()
