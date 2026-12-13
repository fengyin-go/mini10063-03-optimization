/**
 * 各模块的流转规则：业务键、必填项、每个动作允许的前置状态，以及动作执行时需要一并补录的字段。
 *
 * 这里只做「提前告诉操作人为什么点不动」的提示，最终是否放行仍由服务端按同一套规则判定，
 * 因此改了这里不会放宽任何业务限制。
 */
import type { EntryRow, ModuleMeta, ModuleRule } from '@/data/types'

export const MODULE_RULES: Record<string, ModuleRule> = {
  project: {
    keyField: '课题编号',
    requiredFields: ['课题编号', '课题名称', '委托单位', '负责人', '起止日期', '经费额度'],
    allowedFrom: { 提交立项: ['草稿'], 开始执行: ['已立项'], 结题课题: ['执行中'] },
    actionInputs: {},
  },
  task: {
    keyField: '任务编号',
    requiredFields: ['任务编号', '课题编号', '采样地点', '采样数量', '计划日期'],
    allowedFrom: { 派发任务: ['待派发'], 完成任务: ['已派发'], 取消任务: ['待派发', '已派发'] },
    actionInputs: {},
  },
  sample: {
    keyField: '样本编号',
    requiredFields: ['样本编号', '任务编号', '样本类型', '采集时间', '采样人', '保存条件'],
    allowedFrom: { 接收样本: ['待接收'], 开始检测: ['已接收'], 归档样本: ['检测中'] },
    actionInputs: {},
  },
  receive: {
    keyField: '接收单号',
    requiredFields: ['接收单号', '样本编号', '接收人', '接收时间', '外观检查'],
    allowedFrom: { 确认接收: ['待核验'], 拒收样本: ['待核验'], 要求补采: ['待核验'] },
    actionInputs: {
      拒收样本: [{ field: '拒收理由', label: '拒收理由', kind: 'text' }],
      要求补采: [{ field: '拒收理由', label: '补采原因', kind: 'text' }],
    },
  },
  item: {
    keyField: '项目编号',
    requiredFields: ['项目编号', '样本编号', '项目名称', '方法编号', '检测人', '预计工时'],
    allowedFrom: { 开始检测: ['待检测'], 登记数值: ['检测中'], 发起复测: ['已出值'] },
    actionInputs: {
      登记数值: [
        { field: '检测数值', label: '检测数值', kind: 'number' },
        { field: '单位', label: '单位', kind: 'text' },
      ],
    },
  },
  instrument: {
    keyField: '仪器编号',
    requiredFields: ['仪器编号', '仪器名称', '所在实验室', '可用时段', '管理员'],
    allowedFrom: { 排程仪器: ['空闲'], 开始运行: ['已排程'], 停用仪器: ['空闲', '已排程', '运行中'] },
    actionInputs: {
      排程仪器: [{ field: '当前占用', label: '当前占用', kind: 'text' }],
      停用仪器: [{ field: '停用原因', label: '停用原因', kind: 'reason' }],
    },
  },
  reagent: {
    keyField: '领用单号',
    requiredFields: ['领用单号', '试剂名称', '批号', '领用量', '领用人', '有效期至'],
    allowedFrom: { 批准领用: ['待审批'], 归还试剂: ['已领用'], 报废试剂: ['已领用'] },
    actionInputs: { 报废试剂: [{ field: '报废原因', label: '报废原因', kind: 'reason' }] },
  },
  qc: {
    keyField: '质控编号',
    requiredFields: ['质控编号', '项目编号', '质控品批号', '质控结果', '操作人'],
    allowedFrom: { 判定在控: ['待判定'], 判定失控: ['待判定'], 处理失控: ['失控'] },
    actionInputs: { 处理失控: [{ field: '处理结论', label: '处理结论', kind: 'text' }] },
  },
  result: {
    keyField: '结果单号',
    requiredFields: ['结果单号', '项目编号', '检测数值', '单位'],
    allowedFrom: { 通过审核: ['待审核'], 退回结果: ['待审核'], 发起复测: ['待审核', '已退回'] },
    actionInputs: {
      通过审核: [
        { field: '审核人', label: '审核人', kind: 'text' },
        { field: '审核结论', label: '审核结论', kind: 'text' },
      ],
      退回结果: [
        { field: '审核人', label: '审核人', kind: 'text' },
        { field: '审核结论', label: '审核结论', kind: 'text' },
      ],
      发起复测: [{ field: '复测原因', label: '复测原因', kind: 'reason' }],
    },
  },
  report: {
    keyField: '报告编号',
    requiredFields: ['报告编号', '课题编号', '报告版本', '送达对象'],
    allowedFrom: { 提交签发: ['草稿'], 签发报告: ['待签发'], 作废报告: ['待签发', '已签发'] },
    actionInputs: {
      签发报告: [{ field: '签发人', label: '签发人', kind: 'text' }],
      作废报告: [{ field: '作废原因', label: '作废原因', kind: 'reason' }],
    },
  },
  retest: {
    keyField: '复测单号',
    requiredFields: ['复测单号', '结果单号', '复测原因', '复测项目', '申请人'],
    allowedFrom: { 批准复测: ['待审批'], 驳回复测: ['待审批'], 完成复测: ['已批准'] },
    actionInputs: { 驳回复测: [{ field: '审批结论', label: '审批结论', kind: 'text' }] },
  },
  storage: {
    keyField: '位置编号',
    requiredFields: ['位置编号', '样本编号'],
    allowedFrom: { 办理入库: ['待入库'], 取出样本: ['在库'], 释放位置: ['已取出'] },
    actionInputs: {
      办理入库: [
        { field: '入库人', label: '入库人', kind: 'text' },
        { field: '入库时间', label: '入库时间', kind: 'date' },
      ],
    },
  },
  handover: {
    keyField: '交接单号',
    requiredFields: ['交接单号', '样本编号', '交出人', '接收人', '交接时间', '交接内容'],
    allowedFrom: { 发起交接: ['待交接'], 确认接收: ['已交接'], 撤回交接: ['待交接', '已交接'] },
    actionInputs: { 撤回交接: [{ field: '撤回原因', label: '撤回原因', kind: 'reason' }] },
  },
  abnormal: {
    keyField: '异常单号',
    requiredFields: ['异常单号', '样本编号', '异常类型', '发生环节'],
    allowedFrom: { 接手处理: ['待处理'], 闭环异常: ['处理中'], 升级异常: ['处理中'] },
    actionInputs: {
      接手处理: [{ field: '处理人', label: '处理人', kind: 'text' }],
      闭环异常: [{ field: '处理结论', label: '处理结论', kind: 'text' }],
      升级异常: [{ field: '升级理由', label: '升级理由', kind: 'reason' }],
    },
  },
  retain: {
    keyField: '留样编号',
    requiredFields: ['留样编号', '样本编号', '留样量', '留样期限'],
    allowedFrom: { 办理留样: ['待留样'], 标记到期: ['已留样'], 处置留样: ['已到期'] },
    actionInputs: {
      办理留样: [
        { field: '留样位置', label: '留样位置', kind: 'text' },
        { field: '管理人', label: '管理人', kind: 'text' },
      ],
    },
  },
  dispose: {
    keyField: '销毁单号',
    requiredFields: ['销毁单号', '样本编号', '销毁方式', '销毁数量', '申请人'],
    allowedFrom: { 批准销毁: ['待审批'], 执行销毁: ['已批准'], 驳回销毁: ['待审批'] },
    actionInputs: {
      批准销毁: [{ field: '审批结论', label: '审批结论', kind: 'text' }],
      驳回销毁: [{ field: '审批结论', label: '审批结论', kind: 'text' }],
    },
  },
  method: {
    keyField: '方法编号',
    requiredFields: ['方法编号', '方法名称', '版本号', '适用范围', '维护人', '生效日期'],
    allowedFrom: { 发布方法: ['草稿'], 停用方法: ['已发布'], 替代方法: ['已发布'] },
    actionInputs: { 替代方法: [{ field: '替代方法编号', label: '替代方法编号', kind: 'text' }] },
  },
  batch: {
    keyField: '批次编号',
    requiredFields: ['批次编号', '仪器编号', '批次数量', '操作人'],
    allowedFrom: { 开始批次: ['待开始'], 完成批次: ['运行中'], 中止批次: ['运行中'] },
    actionInputs: { 中止批次: [{ field: '中止原因', label: '中止原因', kind: 'reason' }] },
  },
  calibration: {
    keyField: '校准编号',
    requiredFields: ['校准编号', '仪器编号', '校准项目', '校准人', '下次校准日'],
    allowedFrom: { 完成校准: ['待校准'], 标记超期: ['待校准', '已校准'], 停用仪器: ['已超期'] },
    actionInputs: {
      完成校准: [{ field: '校准结果', label: '校准结果', kind: 'text' }],
      停用仪器: [{ field: '停用原因', label: '停用原因', kind: 'reason' }],
    },
  },
  archive: {
    keyField: '归档单号',
    requiredFields: ['归档单号', '课题编号', '归档内容'],
    allowedFrom: { 执行归档: ['待归档'], 登记调阅: ['已归档'], 退回归档: ['已调阅'] },
    actionInputs: {
      执行归档: [
        { field: '归档位置', label: '归档位置', kind: 'text' },
        { field: '归档人', label: '归档人', kind: 'text' },
      ],
      登记调阅: [{ field: '调阅说明', label: '调阅说明', kind: 'reason' }],
      退回归档: [{ field: '退回原因', label: '退回原因', kind: 'reason' }],
    },
  },
}

export function ruleFor(meta: ModuleMeta): ModuleRule {
  return (
    MODULE_RULES[meta.key] ?? {
      keyField: meta.fields[0] ?? '',
      requiredFields: meta.fields.slice(0, 3),
      allowedFrom: {},
      actionInputs: {},
    }
  )
}

export type ActionAvailability = {
  action: string
  target: string
  enabled: boolean
  reason: string
  inputs: { field: string; label: string; kind: 'text' | 'number' | 'date' | 'reason' }[]
}

/**
 * 按当前状态算出每个动作能不能点、不能点的原因是什么。
 * 已经处于目标状态的动作按「重复送达不重复执行」提示，而不是当成可执行动作。
 */
export function actionAvailability(meta: ModuleMeta, row: EntryRow): ActionAvailability[] {
  const rule = ruleFor(meta)
  return meta.actions.map((action) => {
    const target = meta.actionTargets[action] ?? ''
    const inputs = rule.actionInputs[action] ?? []
    if (String(row.status) === target) {
      return { action, target, enabled: false, reason: `已是「${target}」，重复送达不重复执行`, inputs }
    }
    const allowed = rule.allowedFrom[action]
    if (allowed && !allowed.includes(String(row.status))) {
      return {
        action,
        target,
        enabled: false,
        reason: `当前为「${row.status}」，需先处于${allowed.join('或')}才能执行`,
        inputs,
      }
    }
    return { action, target, enabled: true, reason: `将进入「${target}」`, inputs }
  })
}

/** 记录是否还处于可以改字段的初始状态。 */
export function isEditable(meta: ModuleMeta, row: EntryRow): boolean {
  return String(row.status) === meta.statuses[0]
}

/** 工作台顶部的三张指标卡：总数、第二状态的数量、终态的数量。 */
export function moduleStats(
  meta: ModuleMeta,
  rows: EntryRow[],
  total: number,
): { label: string; value: number }[] {
  const second = meta.statuses[1]
  const terminal = meta.statuses[meta.statuses.length - 1]
  return [
    { label: meta.metrics[0], value: total },
    { label: meta.metrics[1], value: rows.filter((row) => String(row.status) === second).length },
    { label: meta.metrics[2], value: rows.filter((row) => String(row.status) === terminal).length },
  ]
}

/** 状态图例：每个状态在当前页里有多少条。 */
export function statusCounts(
  meta: ModuleMeta,
  rows: EntryRow[],
): { status: string; count: number }[] {
  return meta.statuses.map((status) => ({
    status,
    count: rows.filter((row) => String(row.status) === status).length,
  }))
}
