/** 工作台的记录、分页结果、链路视图与操作回执。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  revision: number
  [field: string]: string | number | boolean
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  hold?: { action: string; source: string; match_field: string; source_status: string; message: string } | null
  metrics: string[]
}

/** 单个模块的流转规则：业务键、必填项、每个动作允许的前置状态与需要补录的字段。 */
export type ModuleRule = {
  keyField: string
  requiredFields: string[]
  allowedFrom: Record<string, string[]>
  actionInputs: Record<string, ActionInput[]>
}

export type ActionInput = {
  field: string
  label: string
  /** reason 表示这是动作的说明文字，会作为操作备注提交；其余类型是记录字段。 */
  kind: 'text' | 'number' | 'date' | 'reason'
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
  entry?: EntryRow | null
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

export type ModuleSnapshot = {
  module: string
  entity: string
  artifact: string
  count: number
  by_status: Record<string, number>
  abnormal: number
}

export type ChainRecord = {
  id: number
  code: string
  status: string
  pending: boolean
  abnormal: boolean
}

export type ChainStep = {
  module: string
  title: string
  key_field: string
  records: ChainRecord[]
}

export type ChainView = {
  sample: EntryRow
  task: EntryRow | null
  project: EntryRow | null
  steps: ChainStep[]
  blockers: string[]
}
