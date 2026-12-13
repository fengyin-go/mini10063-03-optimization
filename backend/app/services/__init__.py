"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.project import ProjectService
from app.services.task import TaskService
from app.services.sample import SampleService
from app.services.receive import ReceiveService
from app.services.item import ItemService
from app.services.instrument import InstrumentService
from app.services.reagent import ReagentService
from app.services.qc import QcService
from app.services.result import ResultService
from app.services.report import ReportService
from app.services.retest import RetestService
from app.services.storage import StorageService
from app.services.handover import HandoverService
from app.services.abnormal import AbnormalService
from app.services.retain import RetainService
from app.services.dispose import DisposeService
from app.services.method import MethodService
from app.services.batch import BatchService
from app.services.calibration import CalibrationService
from app.services.archive import ArchiveService

SERVICES: dict[str, BaseModuleService] = {
    "project": ProjectService(),
    "task": TaskService(),
    "sample": SampleService(),
    "receive": ReceiveService(),
    "item": ItemService(),
    "instrument": InstrumentService(),
    "reagent": ReagentService(),
    "qc": QcService(),
    "result": ResultService(),
    "report": ReportService(),
    "retest": RetestService(),
    "storage": StorageService(),
    "handover": HandoverService(),
    "abnormal": AbnormalService(),
    "retain": RetainService(),
    "dispose": DisposeService(),
    "method": MethodService(),
    "batch": BatchService(),
    "calibration": CalibrationService(),
    "archive": ArchiveService(),
}


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)
