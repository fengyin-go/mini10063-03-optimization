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
              v-if="chainField && row[chainField]"
              class="link"
              type="button"
              :data-testid="`chain-${row.id}`"
              @click="showChain(String(row[chainField]))"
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

    <div v-if="showCreate" class="modal-backdrop" data-testid="create-modal">
      <form class="modal" @submit.prevent="submitCreate">
        <h3>登记{{ meta.entity }}</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}{{ rule.requiredFields.includes(field) ? '（必填）' : '' }}</span>
          <input v-model="createValues[field]" :data-testid="`create-${field}`" />
        </label>
        <p v-if="createErrors" class="error-text" data-testid="create-error">{{ createErrors }}</p>
        <div class="page-actions">
          <button class="btn" type="button" @click="showCreate = false">取消</button>
          <button class="btn primary" data-testid="submit-create" type="submit" :disabled="creating">
            {{ creating ? '提交中…' : '确认登记' }}
          </button>
        </div>
      </form>
    </div>

    <div v-if="editing" class="modal-backdrop" data-testid="edit-modal">
      <form class="modal" @submit.prevent="submitEdit">
        <h3>修改{{ meta.entity }}字段（当前{{ revisionLabel(editing) }}）</h3>
        <label v-for="field in meta.fields" :key="field" class="create-field">
          <span>{{ field }}</span>
          <input v-model="editValues[field]" :data-testid="`edit-${field}`" />
        </label>
        <p v-if="editErrors" class="error-text" data-testid="edit-error">{{ editErrors }}</p>
        <div class="page-actions">
          <button class="btn" type="button" @click="editing = null">取消</button>
          <button class="btn primary" data-testid="submit-edit" type="submit">保存修改</button>
        </div>
      </form>
    </div>

    <div v-if="pendingAction" class="modal-backdrop" data-testid="action-modal">
      <form class="modal" @submit.prevent="submitAction">
        <h3>{{ pendingAction.action }}：{{ pendingAction.row[rule.keyField] || pendingAction.row.id }}</h3>
        <p class="page-desc">{{ pendingAction.reason }}</p>
        <label v-for="input in pendingAction.inputs" :key="input.field" class="create-field">
          <span>{{ input.label }}</span>
          <input
            v-model="actionValues[input.field]"
            :data-testid="`action-input-${input.field}`"
            :type="input.kind === 'number' ? 'number' : 'text'"          />
        </label>
        <p v-if="actionErrors" class="error-text" data-testid="action-error">{{ actionErrors }}</p>
        <div class="page-actions">
          <button class="btn" type="button" @click="pendingAction = null">取消</button>
          <button class="btn primary" data-testid="submit-action" type="submit">确认执行</button>
        </div>
      </form>
    </div>

    <div v-if="chain" class="modal-backdrop" data-testid="chain-modal">
      <div class="modal">
        <h3>样本 {{ chain.sample['样本编号'] }} 的流转链路</h3>
        <p class="page-desc">{{ describeBlockers(chain) }}</p>
        <p class="page-desc">
          已填 {{ chainStats.filled }}/{{ chainStats.total }} 环，待处理 {{ chainStats.pending }} 条，异常 {{ chainStats.abnormal }} 条
        </p>
        <div class="table-scroll"><table class="data-table">
          <thead><tr><th>环节</th><th>单号</th><th>状态</th></tr></thead>
          <tbody>
            <template v-for="step in chain.steps" :key="step.module">
              <tr v-if="!step.records.length" :data-testid="`chain-step-${step.module}`">
                <td>{{ step.title }}</td>
                <td colspan="2" class="empty-state">这一环还没有记录</td>
              </tr>
              <tr v-for="record in step.records" :key="`${step.module}-${record.id}`" :data-testid="`chain-${step.module}-${record.id}`">
                <td>{{ step.title }}</td>
                <td>{{ record.code }}</td>
                <td>{{ record.status }}{{ record.abnormal ? '（异常）' : '' }}</td>
              </tr>
            </template>
          </tbody>
        </table></div>
        <div class="page-actions">
          <button class="btn" type="button" @click="chain = null">关闭</button>
        </div>
      </div>
    </div>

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
import type { ActionResult, ChainView, EntryRow } from '@/data/types'
import { actionAvailability, isEditable, ruleFor } from '@/domain/flow-rules'
import { checkEntry, describeErrors } from '@/domain/guard'
import { chainProgress, describeBlockers } from '@/domain/chain'
import { classifyReceipt, expectedRevision, receiptHint, revisionLabel } from '@/domain/conflict'

const props = defineProps<{ moduleKey: string }>()
const meta = moduleMeta(props.moduleKey)
const rule = ruleFor(meta)
const rows = ref<EntryRow[]>([])
const total = ref(0)
const errorMessage = ref('')
const filters = ref<Record<string, string>>({})
const filterFields = meta.fields.slice(0, 3)
const showCreate = ref(false)
const creating = ref(false)
const createValues = ref<Record<string, string>>({})
const createErrors = ref('')
const editing = ref<EntryRow | null>(null)
const editValues = ref<Record<string, string>>({})
const editErrors = ref('')
const pendingAction = ref<{ action: string; row: EntryRow; reason: string; inputs: { field: string; label: string; kind: 'text' | 'number' | 'date' | 'reason' }[] } | null>(null)
const actionValues = ref<Record<string, string>>({})
const actionErrors = ref('')
const chain = ref<ChainView | null>(null)
const receipt = ref<{ kind: string; message: string; hint: string } | null>(null)

// 只有带样本编号的模块才需要看流转链路。
const chainField = meta.fields.find((field) => field === '样本编号') ?? ''
const chainStats = computed(() => (chain.value ? chainProgress(chain.value) : { total: 0, filled: 0, pending: 0, abnormal: 0, nextStep: null }))

const stats = computed(() => [
  { label: meta.metrics[0], value: total.value },
  { label: meta.metrics[1], value: rows.value.filter((row) => row.status === meta.statuses[1]).length },
  {
    label: meta.metrics[2],
    value: rows.value.filter((row) => row.status === meta.statuses[meta.statuses.length - 1]).length,
  },
])
const statusSummary = computed(() =>
  meta.statuses.map((status) => ({
    status,
    count: rows.value.filter((row) => String(row.status) === status).length,
  })),
)

function note(result: ActionResult) {
  const kind = classifyReceipt(result.message, result.ok)
  receipt.value = { kind, message: result.message, hint: receiptHint(kind) }
  errorMessage.value = result.ok ? '' : result.message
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
  createValues.value = Object.fromEntries(meta.fields.map((field) => [field, '']))
  createErrors.value = ''
  errorMessage.value = ''
  showCreate.value = true
}

async function submitCreate() {
  const problems = checkEntry(meta, createValues.value)
  if (problems.length) {
    createErrors.value = describeErrors(problems)
    return
  }
  creating.value = true
  createErrors.value = ''
  try {
    const result = await createEntry(meta.key, createValues.value)
    note(result)
    if (!result.ok) {
      createErrors.value = result.message
      return
    }
    showCreate.value = false
    await reload()
  } catch (error) {
    createErrors.value = error instanceof Error ? error.message : '登记失败'
  } finally {
    creating.value = false
  }
}

function openEdit(row: EntryRow) {
  editing.value = row
  editValues.value = Object.fromEntries(meta.fields.map((field) => [field, String(row[field] ?? '')]))
  editErrors.value = ''
}

async function submitEdit() {
  if (!editing.value) return
  const problems = checkEntry(meta, editValues.value)
  if (problems.length) {
    editErrors.value = describeErrors(problems)
    return
  }
  try {
    const result = await updateEntry(
      meta.key,
      Number(editing.value.id),
      editValues.value,
      expectedRevision(editing.value),
    )
    note(result)
    if (!result.ok) {
      editErrors.value = result.message
      return
    }
    editing.value = null
    await reload()
  } catch (error) {
    editErrors.value = error instanceof Error ? error.message : '修改失败'
  }
}

function startAction(action: string, row: EntryRow) {
  const found = actionAvailability(meta, row).find((item) => item.action === action)
  if (!found || !found.enabled) return
  actionValues.value = Object.fromEntries(found.inputs.map((input) => [input.field, '']))
  actionErrors.value = ''
  pendingAction.value = { action, row, reason: found.reason, inputs: found.inputs }
}

async function submitAction() {
  if (!pendingAction.value) return
  const { action, row, inputs } = pendingAction.value
  for (const input of inputs) {
    if (!String(actionValues.value[input.field] ?? '').trim()) {
      actionErrors.value = `${input.label}必须先填写`
      return
    }
  }
  // 说明类输入作为操作备注提交，记录字段则随动作一并补录。
  const remark = inputs
    .filter((input) => input.kind === 'reason')
    .map((input) => String(actionValues.value[input.field] ?? '').trim())
    .filter(Boolean)
    .join('；')
  const values = Object.fromEntries(
    inputs
      .filter((input) => input.kind !== 'reason')
      .map((input) => [input.field, String(actionValues.value[input.field] ?? '').trim()]),
  )
  try {
    const result = await applyAction(meta.key, Number(row.id), action, remark, values)
    note(result)
    if (!result.ok) {
      actionErrors.value = result.message
      return
    }
    pendingAction.value = null
    await reload()
  } catch (error) {
    actionErrors.value = error instanceof Error ? error.message : '操作失败'
  }
}

async function showChain(sampleCode: string) {
  errorMessage.value = ''
  try {
    chain.value = await loadSampleChain(sampleCode)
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
