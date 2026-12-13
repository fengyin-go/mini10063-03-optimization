/**
 * 提交前的本地预检：编号格式、数值、日期与必填项。
 *
 * 这里拦掉的是「明显填错」的情况，避免把格式错误的服务端回执当成业务拒绝来读；
 * 真正的业务规则（额度、质控、占用位置）仍然只有服务端能判定。
 */
import type { ModuleMeta } from '@/data/types'
import { ruleFor } from '@/domain/flow-rules'

const CODE_PATTERNS: Record<string, RegExp> = {
  project: /^PROJ-\d{4}$/,
  task: /^TASK-\d{4}(-\d{2})?$/,
  sample: /^SAMP-\d{4}$/,
  receive: /^RECE-\d{4}$/,
  item: /^ITEM-\d{4}$/,
  instrument: /^INST-\d{4}$/,
  reagent: /^REAG-\d{4}$/,
  qc: /^QC-\d{4}$/,
  result: /^RESU-\d{4}$/,
  report: /^REPO-\d{4}$/,
  retest: /^RETE-\d{4}$/,
  storage: /^STOR-\d{4}(-\d{2})?$/,
  handover: /^HAND-\d{4}$/,
  abnormal: /^ABNO-\d{4}(-\d{2})?$/,
  retain: /^RETA-\d{4}$/,
  dispose: /^DISP-\d{4}$/,
  method: /^METH-\d{4}$/,
  batch: /^BATC-\d{4}$/,
  calibration: /^CALI-\d{4}$/,
  archive: /^ARCH-\d{4}$/,
}

const NUMBER_FIELDS = new Set([
  '经费额度', '采样数量', '预计工时', '领用量', '质控结果', '检测数值',
  '销毁数量', '留样量', '批次数量',
])

const DATE_FIELDS = new Set([
  '计划日期', '采集时间', '接收时间', '有效期至', '留样期限', '生效日期',
  '开始时间', '结束时间', '入库时间', '交接时间', '归档时间', '签发时间', '下次校准日',
])

const RANGE_FIELDS = new Set(['起止日期'])

const CODE_HINT: Record<string, string> = {
  project: 'PROJ- 加四位数字',
  task: 'TASK- 加四位数字，可带两位序号',
  sample: 'SAMP- 加四位数字',
  receive: 'RECE- 加四位数字',
  item: 'ITEM- 加四位数字',
  instrument: 'INST- 加四位数字',
  reagent: 'REAG- 加四位数字',
  qc: 'QC- 加四位数字',
  result: 'RESU- 加四位数字',
  report: 'REPO- 加四位数字',
  retest: 'RETE- 加四位数字',
  storage: 'STOR- 加四位数字，可带两位序号',
  handover: 'HAND- 加四位数字',
  abnormal: 'ABNO- 加四位数字，可带两位序号',
  retain: 'RETA- 加四位数字',
  dispose: 'DISP- 加四位数字',
  method: 'METH- 加四位数字',
  batch: 'BATC- 加四位数字',
  calibration: 'CALI- 加四位数字',
  archive: 'ARCH- 加四位数字',
}

export function isDateText(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
  const [, month, day] = value.split('-').map(Number)
  return month >= 1 && month <= 12 && day >= 1 && day <= 31
}

export function isRangeText(value: string): boolean {
  const parts = value.split(/[~至—到]/)
  if (parts.length !== 2) return false
  const [start, end] = parts.map((part) => part.trim())
  return isDateText(start) && isDateText(end) && start <= end
}

export type FieldError = { field: string; message: string }

/** 登记前的预检；返回空数组表示本地没有发现格式问题。 */
export function checkEntry(meta: ModuleMeta, values: Record<string, string>): FieldError[] {
  const rule = ruleFor(meta)
  const errors: FieldError[] = []
  for (const field of rule.requiredFields) {
    if (!String(values[field] ?? '').trim()) {
      errors.push({ field, message: `${field}是必填项` })
    }
  }
  for (const [field, raw] of Object.entries(values)) {
    const value = String(raw ?? '').trim()
    if (!value) continue
    if (field === rule.keyField) {
      const pattern = CODE_PATTERNS[meta.key]
      if (pattern && !pattern.test(value)) {
        errors.push({ field, message: `${field}必须写成 ${CODE_HINT[meta.key] ?? '规定格式'}` })
      }
      continue
    }
    if (NUMBER_FIELDS.has(field) && !Number.isFinite(Number(value))) {
      errors.push({ field, message: `${field}必须是数值` })
      continue
    }
    if (DATE_FIELDS.has(field) && !isDateText(value)) {
      errors.push({ field, message: `${field}必须写成 2026-05-12 这样的日期` })
      continue
    }
    if (RANGE_FIELDS.has(field) && !isRangeText(value)) {
      errors.push({ field, message: `${field}必须写成 2026-03-01~2026-12-31 这样的区间` })
    }
  }
  return errors
}

/** 把预检结果压成一句可以直接显示的话。 */
export function describeErrors(errors: FieldError[]): string {
  if (!errors.length) return ''
  return errors.map((item) => item.message).join('；')
}
