/**
 * 冲突与幂等提示：把服务端回执翻译成操作人看得懂的下一步。
 *
 * 服务端对同一业务键的重复登记会按原记录返回，对同一目标状态的重复动作不会重复执行，
 * 对版本落后的改字段会拒绝；这里负责把这三类回执分别提示出来，避免操作人误以为写丢了。
 */
import type { EntryRow } from '@/data/types'

export type ReceiptKind = 'applied' | 'replayed' | 'conflict' | 'rejected'

export function classifyReceipt(message: string, ok: boolean): ReceiptKind {
  if (ok && message.includes('重复送达不重复执行')) return 'replayed'
  if (ok && message.includes('按原记录返回')) return 'replayed'
  if (message.includes('已被他人修改')) return 'conflict'
  if (ok) return 'applied'
  return 'rejected'
}

export function receiptHint(kind: ReceiptKind): string {
  if (kind === 'replayed') return '这次提交没有产生新的记录，系统沿用了已有的那一条。'
  if (kind === 'conflict') return '你手上的这一版已经被别人改过，请先刷新再提交，否则会覆盖别人的修改。'
  if (kind === 'rejected') return '业务规则不满足，数据库没有变化。'
  return '已生效。'
}

/** 提交改字段时带上读到的版本号；读不到版本号时交给服务端自行判断。 */
export function expectedRevision(row: EntryRow | null): number | null {
  if (!row || typeof row.revision !== 'number') return null
  return row.revision
}

/** 冲突后重新读回来的记录版本号，用于提示操作人。 */
export function revisionLabel(row: EntryRow | null): string {
  if (!row || typeof row.revision !== 'number') return '版本未知'
  return `第 ${row.revision} 版`
}
