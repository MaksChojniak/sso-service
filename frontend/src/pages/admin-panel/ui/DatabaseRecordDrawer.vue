<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { copyToClipboard } from '@/shared/lib/copy-to-clipboard'
import { rowAsJson } from './row-json'
import type { DatabaseColumn, DatabaseFormField } from './types'

const props = defineProps<{
  open: boolean
  mode: 'view' | 'create' | 'edit'
  modelLabel: string
  pkName: string
  rowKey: string
  row: Record<string, unknown> | null
  columns: DatabaseColumn[]
  formFields: DatabaseFormField[]
  values: Record<string, unknown>
  error: string
  saving: boolean
  canEdit: boolean
}>()

const emit = defineEmits<{
  close: []
  'switch-to-edit': []
  'switch-to-view': []
  save: []
  delete: []
  'update:value': [fieldKey: string, value: unknown]
}>()

const copiedKey = ref<string | null>(null)
let copyTimeout: ReturnType<typeof setTimeout> | null = null

const drawerTitle = computed(() => {
  if (props.mode === 'create') return `New ${props.modelLabel}`
  if (props.mode === 'edit') return `Edit ${props.modelLabel}`
  return `${props.modelLabel} details`
})

const modeBadge = computed(() => {
  if (props.mode === 'create') return 'Create'
  if (props.mode === 'edit') return 'Editing'
  return 'Preview'
})

function handleKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && props.open && !props.saving) {
    emit('close')
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
  if (copyTimeout) clearTimeout(copyTimeout)
})

watch(
  () => props.open,
  (isOpen) => {
    if (!isOpen) {
      copiedKey.value = null
    }
  },
)

function fieldInputValue(fieldKey: string): string {
  return String(props.values[fieldKey] ?? '')
}

function onFieldInput(fieldKey: string, event: Event) {
  const target = event.target
  if (
    !(target instanceof HTMLInputElement)
    && !(target instanceof HTMLTextAreaElement)
    && !(target instanceof HTMLSelectElement)
  ) {
    return
  }
  const nextValue =
    target instanceof HTMLInputElement && target.type === 'checkbox'
      ? target.checked
      : target.value
  emit('update:value', fieldKey, nextValue)
}

function formatJsonField(fieldKey: string) {
  const raw = fieldInputValue(fieldKey).trim()
  if (!raw) return
  try {
    const parsed = JSON.parse(raw)
    emit('update:value', fieldKey, JSON.stringify(parsed, null, 2))
  } catch {
    // Keep invalid JSON as-is so user sees validation error on save
  }
}

function isJsonString(value: unknown): boolean {
  if (typeof value !== 'string') return false
  const trimmed = value.trim()
  if (!(trimmed.startsWith('{') || trimmed.startsWith('['))) return false
  try {
    JSON.parse(trimmed)
    return true
  } catch {
    return false
  }
}

function prettyJson(value: unknown): string {
  if (typeof value === 'string') {
    try {
      return JSON.stringify(JSON.parse(value), null, 2)
    } catch {
      return value
    }
  }
  return JSON.stringify(value, null, 2)
}

function isIsoDateString(value: unknown): boolean {
  if (typeof value !== 'string') return false
  return /^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}.*)?$/.test(value)
}

function formatReadableDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }).format(date)
}

function isCodeLikeColumn(key: string): boolean {
  return (
    key === 'id'
    || key === 'client_id'
    || key === 'code'
    || key === 'token'
    || key.endsWith('_id')
    || key.endsWith('_uuid')
  )
}

async function copyValue(key: string, value: unknown) {
  const text = value === null || value === undefined ? '' : String(value)
  if (!text || !(await copyToClipboard(text))) return
  copiedKey.value = key
  if (copyTimeout) clearTimeout(copyTimeout)
  copyTimeout = setTimeout(() => {
    copiedKey.value = null
  }, 1600)
}

function fieldTypeLabel(field: DatabaseFormField): string {
  if (field.choices || field.options) return 'Select'
  if (field.type === 'datetime-local') return 'Date & time'
  if (field.type === 'json') return 'JSON'
  if (field.type === 'boolean') return 'Boolean'
  if (field.type === 'number') return 'Number'
  if (field.type === 'email') return 'Email'
  if (field.type === 'url') return 'URL'
  if (field.type === 'date') return 'Date'
  return 'Text'
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="drawer-backdrop"
      @click.self="!saving && emit('close')"
    >
      <aside
        class="drawer-panel"
        role="dialog"
        aria-modal="true"
        :aria-labelledby="'drawer-title'"
      >
        <!-- Sticky Drawer Header -->
        <header class="drawer-header">
          <div class="drawer-header-copy">
            <div class="drawer-badges">
              <span class="drawer-mode-pill" :class="`drawer-mode-pill--${mode}`">
                {{ modeBadge }}
              </span>
              <span v-if="mode !== 'create' && rowKey" class="drawer-pk-pill">
                {{ pkName }}: <code>{{ rowKey }}</code>
              </span>
            </div>
            <h3 id="drawer-title" class="drawer-title">{{ drawerTitle }}</h3>
          </div>

          <div class="drawer-header-actions">
            <button
              v-if="mode === 'view' && canEdit"
              class="drawer-icon-text-btn"
              type="button"
              @click="emit('switch-to-edit')"
            >
              <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                <path d="M13.5 3.5a2.1 2.1 0 0 1 3 3L7 16l-4 1 1-4 9.5-9.5Z" />
              </svg>
              <span>Edit</span>
            </button>
            <button
              v-else-if="mode === 'edit' && row"
              class="drawer-icon-text-btn"
              type="button"
              :disabled="saving"
              @click="emit('switch-to-view')"
            >
              <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                <path d="M2 10s3-5.5 8-5.5S18 10 18 10s-3 5.5-8 5.5S2 10 2 10Z" />
                <circle cx="10" cy="10" r="2.2" />
              </svg>
              <span>Preview</span>
            </button>

            <button
              class="drawer-close-btn"
              type="button"
              aria-label="Close panel"
              :disabled="saving"
              @click="emit('close')"
            >
              <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                <path d="m5 5 10 10M15 5 5 15" />
              </svg>
            </button>
          </div>
        </header>

        <!-- Preview (View) Mode -->
        <div v-if="mode === 'view' && row" class="drawer-body">
          <dl class="detail-list">
            <div
              v-for="col in columns"
              :key="col.key"
              class="detail-item"
            >
              <dt class="detail-term">
                <span>{{ col.label }}</span>
                <code class="detail-key">{{ col.key }}</code>
              </dt>
              <dd class="detail-value">
                <template v-if="row[col.key] === null || row[col.key] === undefined || row[col.key] === ''">
                  <span class="detail-empty">Empty</span>
                </template>
                <template v-else-if="typeof row[col.key] === 'boolean'">
                  <span
                    class="status-pill"
                    :class="row[col.key] ? 'status-pill--true' : 'status-pill--false'"
                  >
                    <span class="status-pill-dot" aria-hidden="true"></span>
                    {{ row[col.key] ? 'True' : 'False' }}
                  </span>
                </template>
                <template v-else-if="isJsonString(row[col.key])">
                  <div class="detail-code-wrap">
                    <pre class="detail-json">{{ prettyJson(row[col.key]) }}</pre>
                    <button
                      class="copy-chip"
                      type="button"
                      :aria-label="`Copy ${col.label}`"
                      @click="copyValue(col.key, row[col.key])"
                    >
                      {{ copiedKey === col.key ? 'Copied' : 'Copy' }}
                    </button>
                  </div>
                </template>
                <template v-else-if="col.key === pkName">
                  <div class="detail-inline-copy">
                    <code class="detail-code">{{ String(row[col.key]) }}</code>
                    <button
                      class="copy-chip"
                      type="button"
                      :aria-label="`Copy the whole ${modelLabel} row as JSON`"
                      title="Copy the whole row as JSON"
                      @click="copyValue(col.key, rowAsJson(row, columns))"
                    >
                      {{ copiedKey === col.key ? 'Copied' : 'Copy row' }}
                    </button>
                  </div>
                </template>
                <template v-else-if="isCodeLikeColumn(col.key)">
                  <div class="detail-inline-copy">
                    <code class="detail-code">{{ String(row[col.key]) }}</code>
                    <button
                      class="copy-chip"
                      type="button"
                      :aria-label="`Copy ${col.label}`"
                      @click="copyValue(col.key, row[col.key])"
                    >
                      {{ copiedKey === col.key ? 'Copied' : 'Copy' }}
                    </button>
                  </div>
                </template>
                <template v-else-if="isIsoDateString(row[col.key])">
                  <div class="detail-date-block">
                    <span class="detail-text">{{ formatReadableDate(String(row[col.key])) }}</span>
                    <code class="detail-iso">{{ String(row[col.key]) }}</code>
                  </div>
                </template>
                <template v-else>
                  <div class="detail-inline-copy">
                    <span class="detail-text">{{ String(row[col.key]) }}</span>
                    <button
                      v-if="String(row[col.key]).length > 24"
                      class="copy-chip"
                      type="button"
                      :aria-label="`Copy ${col.label}`"
                      @click="copyValue(col.key, row[col.key])"
                    >
                      {{ copiedKey === col.key ? 'Copied' : 'Copy' }}
                    </button>
                  </div>
                </template>
              </dd>
            </div>
          </dl>
        </div>

        <!-- Create / Edit Form Mode -->
        <form
          v-else
          id="database-record-form"
          class="drawer-body drawer-form"
          @submit.prevent="emit('save')"
        >
          <div v-if="error" class="drawer-error-banner" role="alert">
            <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <circle cx="10" cy="10" r="7.5" />
              <path d="M10 6.5v4.2M10 13.5h.01" />
            </svg>
            <span>{{ error }}</span>
          </div>

          <div
            v-for="field in formFields"
            :key="field.key"
            class="field-card"
            :class="{ 'field-card--boolean': field.type === 'boolean' }"
          >
            <!-- Boolean Toggle Switch -->
            <template v-if="field.type === 'boolean'">
              <label :for="`field-${field.key}`" class="boolean-row">
                <span class="boolean-copy">
                  <span class="field-label-text">
                    {{ field.label }}
                    <span v-if="field.required" class="required-star" title="Required">*</span>
                  </span>
                  <span class="field-meta">{{ field.key }} · Boolean</span>
                </span>
                <span class="switch-control">
                  <input
                    :id="`field-${field.key}`"
                    class="switch-input"
                    type="checkbox"
                    :checked="values[field.key] === true"
                    @change="onFieldInput(field.key, $event)"
                  />
                  <span class="switch-track" aria-hidden="true">
                    <span class="switch-thumb"></span>
                  </span>
                </span>
              </label>
            </template>

            <!-- Standard / Select / JSON / Textarea Fields -->
            <template v-else>
              <div class="field-header">
                <label :for="`field-${field.key}`" class="field-label">
                  <span class="field-label-text">
                    {{ field.label }}
                    <span v-if="field.required" class="required-star" title="Required">*</span>
                  </span>
                </label>
                <div class="field-header-right">
                  <button
                    v-if="field.type === 'json'"
                    class="format-json-btn"
                    type="button"
                    @click="formatJsonField(field.key)"
                  >
                    Format JSON
                  </button>
                  <span class="field-type-tag">{{ fieldTypeLabel(field) }}</span>
                </div>
              </div>

              <select
                v-if="field.choices || field.options"
                :id="`field-${field.key}`"
                class="field-control"
                :value="fieldInputValue(field.key)"
                :required="field.required"
                @change="onFieldInput(field.key, $event)"
              >
                <option v-if="!field.required" value="">— None —</option>
                <option
                  v-for="option in field.choices || field.options"
                  :key="String(option.value)"
                  :value="String(option.value)"
                >
                  {{ option.label }}
                </option>
              </select>

              <textarea
                v-else-if="field.type === 'text' || field.type === 'json'"
                :id="`field-${field.key}`"
                class="field-control"
                :class="{ 'field-control--mono': field.type === 'json' }"
                :value="fieldInputValue(field.key)"
                :required="field.required"
                :maxlength="field.max_length || undefined"
                :rows="field.type === 'json' ? 5 : 3"
                @input="onFieldInput(field.key, $event)"
              ></textarea>

              <input
                v-else
                :id="`field-${field.key}`"
                class="field-control"
                :value="fieldInputValue(field.key)"
                :type="field.type"
                :required="field.required"
                :maxlength="field.max_length || undefined"
                :step="field.type === 'number' ? 'any' : undefined"
                @input="onFieldInput(field.key, $event)"
              />

              <div class="field-footer">
                <code class="field-key-hint">{{ field.key }}</code>
                <span v-if="field.max_length" class="field-length-hint">
                  {{ fieldInputValue(field.key).length }} / {{ field.max_length }}
                </span>
              </div>
            </template>
          </div>
        </form>

        <!-- Sticky Drawer Footer -->
        <footer class="drawer-footer">
          <template v-if="mode === 'view'">
            <button
              class="btn-danger-ghost"
              type="button"
              @click="emit('delete')"
            >
              Delete record
            </button>
            <div class="drawer-footer-right">
              <button class="btn-secondary" type="button" @click="emit('close')">
                Close
              </button>
              <button
                v-if="canEdit"
                class="btn-primary"
                type="button"
                @click="emit('switch-to-edit')"
              >
                Edit record
              </button>
            </div>
          </template>

          <template v-else>
            <button
              v-if="mode === 'edit'"
              class="btn-danger-ghost"
              type="button"
              :disabled="saving"
              @click="emit('delete')"
            >
              Delete
            </button>
            <div class="drawer-footer-right">
              <button
                class="btn-secondary"
                type="button"
                :disabled="saving"
                @click="emit('close')"
              >
                Cancel
              </button>
              <button
                class="btn-primary"
                type="submit"
                form="database-record-form"
                :disabled="saving"
              >
                <span v-if="saving" class="btn-spinner" aria-hidden="true"></span>
                <span>{{ saving ? 'Saving…' : mode === 'create' ? 'Create record' : 'Save changes' }}</span>
              </button>
            </div>
          </template>
        </footer>
      </aside>
    </div>
  </Teleport>
</template>

<style scoped>
.drawer-backdrop {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: flex;
  justify-content: flex-end;
  background: rgba(15, 23, 42, 0.36);
  backdrop-filter: blur(2px);
  animation: backdrop-fade-in 180ms ease-out;
}

.drawer-panel {
  display: flex;
  width: min(580px, 100vw);
  height: 100%;
  flex-direction: column;
  background: #fff;
  border-left: 1px solid #e5e8f0;
  box-shadow: -12px 0 36px rgba(15, 23, 42, 0.12);
  animation: drawer-slide-in 220ms cubic-bezier(0.16, 1, 0.3, 1);
}

@keyframes backdrop-fade-in {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes drawer-slide-in {
  from {
    transform: translateX(28px);
    opacity: 0.6;
  }
  to {
    transform: translateX(0);
    opacity: 1;
  }
}

.drawer-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 20px 24px;
  border-bottom: 1px solid #e9ebf2;
  background: #fff;
}

.drawer-header-copy {
  min-width: 0;
  display: grid;
  gap: 8px;
}

.drawer-badges {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.drawer-mode-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.02em;
}

.drawer-mode-pill--view {
  background: #eef2ff;
  color: var(--color-primary-dark);
}

.drawer-mode-pill--edit {
  background: #fff7ed;
  color: #c2410c;
}

.drawer-mode-pill--create {
  background: #ecfdf5;
  color: #047857;
}

.drawer-pk-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 280px;
  padding: 2px 8px;
  border-radius: 6px;
  background: #f4f5f9;
  color: #59657b;
  font-size: 11px;
}

.drawer-pk-pill code {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  color: var(--color-ink);
}

.drawer-title {
  margin: 0;
  font-size: 18px;
  font-weight: 650;
  color: var(--color-ink);
  letter-spacing: -0.02em;
}

.drawer-header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.drawer-icon-text-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 11px;
  border: 1px solid #dfe3ed;
  border-radius: 6px;
  background: #fff;
  color: #36425a;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: background 150ms ease, border-color 150ms ease;
}

.drawer-icon-text-btn:hover {
  background: #f7f8fc;
  border-color: #cbd2e1;
}

.drawer-icon-text-btn svg {
  width: 14px;
  height: 14px;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.drawer-close-btn {
  display: grid;
  width: 34px;
  height: 34px;
  place-items: center;
  border: 1px solid #e9ebf2;
  border-radius: 6px;
  background: #fff;
  color: #59657b;
  cursor: pointer;
  transition: background 150ms ease, color 150ms ease;
}

.drawer-close-btn:hover {
  background: #f4f5f9;
  color: var(--color-ink);
}

.drawer-close-btn svg {
  width: 16px;
  height: 16px;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
}

.drawer-body {
  flex: 1;
  overflow-y: auto;
  padding: 20px 24px;
  background: #f9fafc;
}

/* Preview mode */
.detail-list {
  display: grid;
  gap: 10px;
  margin: 0;
}

.detail-item {
  display: grid;
  gap: 6px;
  padding: 12px 14px;
  border: 1px solid #e9ebf2;
  border-radius: 8px;
  background: #fff;
}

.detail-term {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 11px;
  font-weight: 650;
  color: #6b768c;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.detail-key {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 11px;
  font-weight: 500;
  color: #9aa3b4;
  text-transform: none;
  letter-spacing: 0;
}

.detail-value {
  margin: 0;
  font-size: 13px;
  color: var(--color-ink);
  word-break: break-word;
}

.detail-empty {
  color: #9aa3b4;
  font-style: italic;
}

.detail-inline-copy {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.detail-text {
  line-height: 1.5;
  white-space: pre-wrap;
}

.detail-code {
  padding: 3px 7px;
  border-radius: 5px;
  background: #f4f5f9;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 12px;
  color: #1e293b;
  word-break: break-all;
}

.detail-code-wrap {
  position: relative;
}

.detail-code-wrap .copy-chip {
  position: absolute;
  top: 8px;
  right: 8px;
}

.detail-json {
  margin: 0;
  padding: 12px;
  padding-right: 64px;
  border: 1px solid #e9ebf2;
  border-radius: 6px;
  background: #f7f8fc;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 12px;
  line-height: 1.5;
  color: #1e293b;
  overflow-x: auto;
}

.detail-date-block {
  display: grid;
  gap: 2px;
}

.detail-iso {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 11px;
  color: #8993a5;
}

.copy-chip {
  flex-shrink: 0;
  padding: 3px 8px;
  border: 1px solid #dfe3ed;
  border-radius: 5px;
  background: #fff;
  color: #59657b;
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
  transition: background 150ms ease, color 150ms ease, border-color 150ms ease;
}

.copy-chip:hover {
  background: #f0f1ff;
  border-color: #c7cbff;
  color: var(--color-primary-dark);
}

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
}

.status-pill-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}

.status-pill--true {
  background: #ecfdf5;
  color: #059669;
}

.status-pill--true .status-pill-dot {
  background: #10b981;
}

.status-pill--false {
  background: #f4f5f9;
  color: #64748b;
}

.status-pill--false .status-pill-dot {
  background: #94a3b8;
}

/* Form mode */
.drawer-form {
  display: grid;
  gap: 12px;
  align-content: start;
}

.drawer-error-banner {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  border: 1px solid #fecaca;
  border-radius: 8px;
  background: #fef2f2;
  color: #b91c1c;
  font-size: 12px;
  line-height: 1.45;
}

.drawer-error-banner svg {
  width: 16px;
  height: 16px;
  flex-shrink: 0;
  margin-top: 1px;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
}

.field-card {
  display: grid;
  gap: 8px;
  padding: 14px;
  border: 1px solid #e9ebf2;
  border-radius: 8px;
  background: #fff;
  transition: border-color 150ms ease;
}

.field-card:focus-within {
  border-color: #c7cbff;
}

.field-card--boolean {
  padding: 12px 14px;
}

.field-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.field-header-right {
  display: flex;
  align-items: center;
  gap: 6px;
}

.field-label {
  font-size: 12px;
  font-weight: 650;
  color: #303b50;
}

.field-label-text {
  display: inline-flex;
  align-items: center;
  gap: 3px;
}

.required-star {
  color: #dc2626;
  font-weight: 700;
}

.field-type-tag {
  padding: 2px 6px;
  border-radius: 4px;
  background: #f4f5f9;
  color: #6b768c;
  font-size: 10px;
  font-weight: 600;
}

.format-json-btn {
  padding: 2px 7px;
  border: 1px solid #dfe3ed;
  border-radius: 4px;
  background: #fff;
  color: var(--color-primary-dark);
  font-size: 10px;
  font-weight: 600;
  cursor: pointer;
}

.format-json-btn:hover {
  background: #f0f1ff;
}

.field-control {
  width: 100%;
  padding: 9px 11px;
  border: 1px solid #dfe3ed;
  border-radius: 6px;
  background: #fff;
  color: var(--color-ink);
  font-family: inherit;
  font-size: 13px;
  line-height: 1.45;
  transition: border-color 150ms ease, box-shadow 150ms ease;
}

.field-control:focus {
  outline: none;
  border-color: var(--color-primary);
  box-shadow: 0 0 0 3px rgba(90, 98, 232, 0.14);
}

.field-control--mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 12px;
  resize: vertical;
}

textarea.field-control {
  resize: vertical;
}

.field-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.field-key-hint {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 11px;
  color: #9aa3b4;
}

.field-length-hint {
  font-size: 11px;
  color: #8993a5;
  font-variant-numeric: tabular-nums;
}

/* Toggle switch for boolean fields */
.boolean-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  cursor: pointer;
}

.boolean-copy {
  display: grid;
  gap: 2px;
}

.field-meta {
  font-size: 11px;
  color: #8993a5;
}

.switch-control {
  position: relative;
  display: inline-flex;
  flex-shrink: 0;
}

.switch-input {
  position: absolute;
  width: 1px;
  height: 1px;
  opacity: 0;
}

.switch-track {
  display: flex;
  width: 40px;
  height: 22px;
  align-items: center;
  padding: 2px;
  border-radius: 999px;
  background: #cbd5e1;
  transition: background 180ms ease;
}

.switch-thumb {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.22);
  transition: transform 180ms ease;
}

.switch-input:checked + .switch-track {
  background: var(--color-primary);
}

.switch-input:checked + .switch-track .switch-thumb {
  transform: translateX(18px);
}

.switch-input:focus-visible + .switch-track {
  outline: 2px solid var(--color-primary);
  outline-offset: 2px;
}

/* Sticky Drawer Footer */
.drawer-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 24px;
  border-top: 1px solid #e9ebf2;
  background: #fff;
}

.drawer-footer-right {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-left: auto;
}

.btn-primary,
.btn-secondary,
.btn-danger-ghost {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 38px;
  padding: 8px 16px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: background 150ms ease, opacity 150ms ease, border-color 150ms ease;
}

.btn-primary {
  border: 0;
  background: var(--color-primary);
  color: #fff;
}

.btn-primary:hover:not(:disabled) {
  background: var(--color-primary-dark);
}

.btn-secondary {
  border: 1px solid #dfe3ed;
  background: #fff;
  color: #475569;
}

.btn-secondary:hover:not(:disabled) {
  background: #f8fafc;
}

.btn-danger-ghost {
  border: 1px solid transparent;
  background: transparent;
  color: #b91c1c;
}

.btn-danger-ghost:hover:not(:disabled) {
  background: #fef2f2;
  border-color: #fecaca;
}

.btn-primary:disabled,
.btn-secondary:disabled,
.btn-danger-ghost:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.btn-spinner {
  width: 14px;
  height: 14px;
  border: 2px solid rgba(255, 255, 255, 0.35);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 700ms linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

button:focus-visible,
input:focus-visible,
select:focus-visible,
textarea:focus-visible {
  outline: 2px solid var(--color-primary);
  outline-offset: 2px;
}

@media (prefers-reduced-motion: reduce) {
  .drawer-backdrop,
  .drawer-panel,
  .switch-track,
  .switch-thumb,
  .btn-spinner {
    animation: none;
    transition: none;
  }
}
</style>
