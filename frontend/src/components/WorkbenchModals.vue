<template>
  <div v-if="mode" class="modal-backdrop" :data-testid="`${mode}-modal`">
    <form v-if="mode === 'create'" class="modal" @submit.prevent="emitCreate">
      <h3>登记{{ meta.entity }}</h3>
      <label v-for="field in meta.fields" :key="field" class="create-field">
        <span>{{ field }}{{ rule.requiredFields.includes(field) ? '（必填）' : '' }}</span>
        <input v-model="values[field]" :data-testid="`create-${field}`" />
      </label>
      <p v-if="error" class="error-text" data-testid="create-error">{{ error }}</p>
      <div class="page-actions">
        <button class="btn" type="button" @click="$emit('close')">取消</button>
        <button class="btn primary" data-testid="submit-create" type="submit" :disabled="busy">
          {{ busy ? '提交中…' : '确认登记' }}
        </button>
      </div>
    </form>

    <form v-else-if="mode === 'edit'" class="modal" @submit.prevent="emitEdit">
      <h3>修改{{ meta.entity }}字段（当前{{ context.revision }}）</h3>
      <label v-for="field in meta.fields" :key="field" class="create-field">
        <span>{{ field }}</span>
        <input v-model="values[field]" :data-testid="`edit-${field}`" />
      </label>
      <p v-if="error" class="error-text" data-testid="edit-error">{{ error }}</p>
      <div class="page-actions">
        <button class="btn" type="button" @click="$emit('close')">取消</button>
        <button class="btn primary" data-testid="submit-edit" type="submit">保存修改</button>
      </div>
    </form>

    <form v-else-if="mode === 'action'" class="modal" @submit.prevent="emitAction">
      <h3>{{ context.action }}：{{ context.title }}</h3>
      <p class="page-desc">{{ context.reason }}</p>
      <label v-for="input in context.inputs" :key="input.field" class="create-field">
        <span>{{ input.label }}</span>
        <input
          v-model="values[input.field]"
          :data-testid="`action-input-${input.field}`"
          :type="input.kind === 'number' ? 'number' : 'text'"
        />
      </label>
      <p v-if="error" class="error-text" data-testid="action-error">{{ error }}</p>
      <div class="page-actions">
        <button class="btn" type="button" @click="$emit('close')">取消</button>
        <button class="btn primary" data-testid="submit-action" type="submit">确认执行</button>
      </div>
    </form>

    <div v-else class="modal">
      <h3>样本 {{ chain?.sample['样本编号'] }} 的流转链路</h3>
      <p class="page-desc">{{ chain ? describeBlockers(chain) : '' }}</p>
      <p class="page-desc">
        已填 {{ chainStats.filled }}/{{ chainStats.total }} 环，待处理 {{ chainStats.pending }} 条，异常 {{ chainStats.abnormal }} 条
      </p>
      <div class="table-scroll"><table class="data-table">
        <thead><tr><th>环节</th><th>单号</th><th>状态</th></tr></thead>
        <tbody>
          <template v-for="step in chain?.steps ?? []" :key="step.module">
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
        <button class="btn" type="button" @click="$emit('close')">关闭</button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'

import type { ActionInput, ChainView, ModuleMeta, ModuleRule } from '@/data/types'
import { describeBlockers } from '@/domain/chain'

export type DialogMode = '' | 'create' | 'edit' | 'action' | 'chain'

export type DialogContext = {
  title: string
  revision: string
  action: string
  reason: string
  inputs: ActionInput[]
}

const props = defineProps<{
  meta: ModuleMeta
  rule: ModuleRule
  mode: DialogMode
  context: DialogContext
  initial: Record<string, string>
  error: string
  busy: boolean
  chain: ChainView | null
  chainStats: { total: number; filled: number; pending: number; abnormal: number }
}>()

const emit = defineEmits<{
  close: []
  'submit-create': [values: Record<string, string>]
  'submit-edit': [values: Record<string, string>]
  'submit-action': [payload: { remark: string; values: Record<string, string> }]
}>()

const values = ref<Record<string, string>>({})

// 每次打开弹窗都按当前记录重新铺一遍输入框，避免上一次填的内容残留。
watch(
  () => props.mode,
  (mode) => {
    if (mode === 'create' || mode === 'edit') {
      values.value = Object.fromEntries(
        props.meta.fields.map((field) => [field, props.initial[field] ?? '']),
      )
    } else if (mode === 'action') {
      values.value = Object.fromEntries(props.context.inputs.map((input) => [input.field, '']))
    } else {
      values.value = {}
    }
  },
  { immediate: true },
)

function emitCreate() {
  emit('submit-create', { ...values.value })
}

function emitEdit() {
  emit('submit-edit', { ...values.value })
}

function emitAction() {
  // 说明类输入作为操作备注提交，记录字段则随动作一并补录。
  const remark = props.context.inputs
    .filter((input) => input.kind === 'reason')
    .map((input) => String(values.value[input.field] ?? '').trim())
    .filter(Boolean)
    .join('；')
  const fields = Object.fromEntries(
    props.context.inputs
      .filter((input) => input.kind !== 'reason')
      .map((input) => [input.field, String(values.value[input.field] ?? '').trim()]),
  )
  emit('submit-action', { remark, values: fields })
}
</script>
