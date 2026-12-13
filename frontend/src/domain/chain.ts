/**
 * 样本全链路的读取与解读：把服务端返回的每一环记录整理成进度、当前卡点和下一环。
 */
import { request } from '@/api/client'
import type { ChainStep, ChainView } from '@/data/types'

export async function loadChain(sampleCode: string): Promise<ChainView> {
  const response = await request(`/api/chain/${encodeURIComponent(sampleCode.trim())}`)
  if (!response.ok) {
    throw new Error(`样本 ${sampleCode} 的流转记录读取失败`)
  }
  return (await response.json()) as ChainView
}

export type ChainProgress = {
  total: number
  filled: number
  pending: number
  abnormal: number
  /** 第一个还没有任何记录的环节，业务上就是当前卡住的位置。 */
  nextStep: ChainStep | null
}

export function chainProgress(view: ChainView): ChainProgress {
  let filled = 0
  let pending = 0
  let abnormal = 0
  let nextStep: ChainStep | null = null
  for (const step of view.steps) {
    if (!step.records.length) {
      if (!nextStep) nextStep = step
      continue
    }
    filled += 1
    for (const record of step.records) {
      if (record.pending) pending += 1
      if (record.abnormal) abnormal += 1
    }
  }
  return { total: view.steps.length, filled, pending, abnormal, nextStep }
}

/** 链路上有异常标记的环节，按链路顺序返回，便于逐环回查。 */
export function abnormalSteps(view: ChainView): ChainStep[] {
  return view.steps.filter((step) => step.records.some((record) => record.abnormal))
}

export function describeBlockers(view: ChainView): string {
  if (!view.blockers.length) return '当前没有卡点，样本可以继续往下走'
  return view.blockers.join('；')
}

/** 链路弹窗顶上那行汇总数字。 */
export function chainStatLine(
  view: ChainView | null,
): { total: number; filled: number; pending: number; abnormal: number } {
  if (!view) return { total: 0, filled: 0, pending: 0, abnormal: 0 }
  const progress = chainProgress(view)
  return {
    total: progress.total,
    filled: progress.filled,
    pending: progress.pending,
    abnormal: progress.abnormal,
  }
}
