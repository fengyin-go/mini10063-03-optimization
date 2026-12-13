<template>
  <section class="page" :data-module="meta.key">
    <header class="page-head">
      <div>
        <h2>{{ meta.name }}</h2>
        <p class="page-desc">{{ meta.desc }}</p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-create" type="button" @click="openCreate">
          登记{{ meta.entity }}
        </button>
        <button class="btn" data-testid="export" type="button" @click="exportRows">
          导出{{ meta.name }}清单
        </button>
      </div>
    </header>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p class="status-legend">
      <span v-for="item in statusSummary" :key="item.status" class="legend-item">
        {{ item.status }}：{{ item.count }}
      </span>
    </p>

    <form class="filter-bar" @submit.prevent="reload">
      <label v-for="field in filterFields" :key="field" class="filter-item">
        <span>{{ field }}</span>
        <input v-model="filters[field]" :data-testid="`filter-${field}`" :placeholder="`按${field}检索`" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <div class="table-scroll"><table class="data-table">
      <thead>
        <tr>
          <th v-for="column in meta.fields" :key="column">{{ column }}</th>
          <th>当前状态</th>
          <th>版本</th>
          <th>可执行动作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="String(row.id)" :data-testid="`row-${row.id}`" :data-status="String(row.status)">
          <td v-for="column in meta.fields" :key="column">{{ row[column] ?? '—' }}</td>
          <td>{{ row.status }}</td>
          <td>{{ revisionLabel(row) }}</td>
          <td class="row-actions">
            <button
              v-for="item in actionAvailability(meta, row)"
              :key="item.action"
              class="link"
              type="button"
              :disabled="!item.enabled"
              :title="item.reason"
              :data-testid="`action-${row.id}-${item.action}`"
              @click="startAction(item.action, row)"
            >
              {{ item.action }}
            </button>
            <button
              v-if="isEditable(meta, row)"
              class="link"
              type="button"
              :data-testid="`edit-${row.id}`"
              @click="openEdit(row)"
            >
              改字段
            </button>
            <button
              v-if="row['样本编号']"
              class="link"
              type="button"
              :data-testid="`chain-${row.id}`"
              @click="showChain(String(row['样本编号']))"
            >
              流转链路
            </button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="meta.fields.length + 3" class="empty-state">
            暂无{{ meta.name }}数据，可先登记{{ meta.entity }}
          </td>
        </tr>
      </tbody>
    </table></div>

    <WorkbenchModals
      :meta="meta"
      :rule="rule"
      :mode="dialogMode"
      :context="dialogContext"
      :initial="dialogInitial"
      :error="dialogError"
      :busy="creating"
      :chain="chain"
      :chain-stats="chainStats"
      @close="closeDialog"
      @submit-create="submitCreate"
      @submit-edit="submitEdit"
      @submit-action="submitAction"
    />

    <footer class="page-foot">
      <span>共 {{ total }} 条{{ meta.name }}记录</span>
      <span v-if="receipt" :data-testid="`receipt-${receipt.kind}`">{{ receipt.message }} {{ receipt.hint }}</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  createEntry,
  downloadEntries,
  listEntries,
  loadSampleChain,
  moduleMeta,
  runAction as applyAction,
  updateEntry,
} from '@/api/backend-service'
import WorkbenchModals, { type DialogContext, type DialogMode } from '@/components/WorkbenchModals.vue'
import type { ActionResult, ChainView, EntryRow } from '@/data/types'
import { actionAvailability, isEditable, moduleStats, ruleFor, statusCounts } from '@/domain/flow-rules'
import { checkEntry, describeErrors } from '@/domain/guard'
import { chainStatLine } from '@/domain/chain'
import { classifyReceipt, expectedRevision, receiptHint, revisionLabel } from '@/domain/conflict'

const props = defineProps<{ moduleKey: string }>()
const meta = moduleMeta(props.moduleKey)
const rule = ruleFor(meta)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const creating = ref(false)
const chain = ref<ChainView | null>(null)
const receipt = ref<{ kind: string; message: string; hint: string } | null>(null)
const dialogMode = ref<DialogMode>('')
const dialogError = ref('')
const dialogInitial = ref<Record<string, string>>({})
const dialogContext = ref<DialogContext>({ title: '', revision: '', action: '', reason: '', inputs: [] })
let editingRow: EntryRow | null = null
let actionRow: EntryRow | null = null

const chainStats = computed(() => chainStatLine(chain.value))
const stats = computed(() => moduleStats(meta, rows.value, total.value))
const statusSummary = computed(() => statusCounts(meta, rows.value))

function note(result: ActionResult) {
  const kind = classifyReceipt(result.message, result.ok)
  receipt.value = { kind, message: result.message, hint: receiptHint(kind) }
  errorMessage.value = result.ok ? '' : result.message
}

function closeDialog() {
  dialogMode.value = ''
  dialogError.value = ''
}

function resetFilters() {
  filters.value = {}
  void reload()
}

async function exportRows() {
  errorMessage.value = ''
  try {
    await downloadEntries(meta.key, filters.value)
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '导出失败'
  }
}

function openCreate() {
  dialogInitial.value = {}
  dialogContext.value = { title: '', revision: '', action: '', reason: '', inputs: [] }
  dialogError.value = ''
  dialogMode.value = 'create'
}

async function submitCreate(values: Record<string, string>) {
  const problems = checkEntry(meta, values)
  if (problems.length) {
    dialogError.value = describeErrors(problems)
    return
  }
  creating.value = true
  try {
    const result = await createEntry(meta.key, values)
    note(result)
    if (!result.ok) {
      dialogError.value = result.message
      return
    }
    closeDialog()
    await reload()
  } catch (error) {
    dialogError.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    creating.value = false
  }
}

function openEdit(row: EntryRow) {
  editingRow = row
  dialogInitial.value = Object.fromEntries(meta.fields.map((field) => [field, String(row[field] ?? '')]))
  dialogContext.value = {
    title: String(row[rule.keyField] ?? row.id),
    revision: revisionLabel(row),
    action: '',
    reason: '',
    inputs: [],
  }
  dialogError.value = ''
  dialogMode.value = 'edit'
}

async function submitEdit(values: Record<string, string>) {
  if (!editingRow) return
  const problems = checkEntry(meta, values)
  if (problems.length) {
    dialogError.value = describeErrors(problems)
    return
  }
  try {
    const result = await updateEntry(meta.key, Number(editingRow.id), values, expectedRevision(editingRow))
    note(result)
    if (!result.ok) {
      dialogError.value = result.message
      return
    }
    closeDialog()
    await reload()
  } catch (error) {
    dialogError.value = error instanceof Error ? error.message : '修改失败'
  }
}

function startAction(action: string, row: EntryRow) {
  const found = actionAvailability(meta, row).find((item) => item.action === action)
  if (!found || !found.enabled) return
  actionRow = row
  dialogInitial.value = {}
  dialogContext.value = {
    title: String(row[rule.keyField] ?? row.id),
    revision: revisionLabel(row),
    action,
    reason: found.reason,
    inputs: found.inputs,
  }
  dialogError.value = ''
  dialogMode.value = 'action'
}

async function submitAction(payload: { remark: string; values: Record<string, string> }) {
  if (!actionRow) return
  const { action, inputs } = dialogContext.value
  const filled = { ...payload.values }
  for (const input of inputs) {
    const value = input.kind === 'reason' ? payload.remark : filled[input.field]
    if (!String(value ?? '').trim()) {
      dialogError.value = `${input.label}必须先填写`
      return
    }
  }
  try {
    const result = await applyAction(meta.key, Number(actionRow.id), action, payload.remark, payload.values)
    note(result)
    if (!result.ok) {
      dialogError.value = result.message
      return
    }
    closeDialog()
    await reload()
  } catch (error) {
    dialogError.value = error instanceof Error ? error.message : '操作失败'
  }
}

async function showChain(sampleCode: string) {
  errorMessage.value = ''
  try {
    chain.value = await loadSampleChain(sampleCode)
    dialogContext.value = { title: sampleCode, revision: '', action: '', reason: '', inputs: [] }
    dialogError.value = ''
    dialogMode.value = 'chain'
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '流转记录读取失败'
  }
}

let requestNumber = 0
async function reload() {
  const current = ++requestNumber
  errorMessage.value = ''
  try {
    const payload = await listEntries(meta.key, filters.value)
    if (current !== requestNumber) return
    rows.value = payload.items
    total.value = payload.total
  } catch (error) {
    if (current === requestNumber) errorMessage.value = error instanceof Error ? error.message : '业务列表读取失败'
  }
}

onMounted(reload)
</script>
