<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { copyToClipboard } from '@/shared/lib/copy-to-clipboard'
import { rowAsJson } from './row-json'
import type { DatabaseColumn } from './types'

const props = defineProps<{
  modelKey: string
  modelLabel: string
  pkName: string
  createAllowed: boolean
  canEdit: boolean
  columns: DatabaseColumn[]
  rows: Record<string, unknown>[]
  totalCount: number
  loading: boolean
  tableError: string
  actionError: string
  deletingRowKey: string
  activeRowKey: string
}>()

const emit = defineEmits<{
  create: []
  view: [row: Record<string, unknown>]
  edit: [row: Record<string, unknown>]
  delete: [row: Record<string, unknown>]
  refresh: []
}>()

const searchQuery = ref('')
const sortKey = ref<string>('')
const sortDir = ref<'asc' | 'desc'>('asc')
const copiedCellId = ref<string | null>(null)
let copyTimer: ReturnType<typeof setTimeout> | null = null

watch(
  () => props.modelKey,
  () => {
    searchQuery.value = ''
    sortKey.value = ''
    sortDir.value = 'asc'
  },
)

onBeforeUnmount(() => {
  if (copyTimer) clearTimeout(copyTimer)
})

const filteredRows = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  const base = !query
    ? props.rows
    : props.rows.filter((row) =>
        Object.values(row).some((val) => String(val ?? '').toLowerCase().includes(query)),
      )

  if (!sortKey.value) return base

  const key = sortKey.value
  const factor = sortDir.value === 'asc' ? 1 : -1

  return [...base].sort((a, b) => {
    const va = a[key]
    const vb = b[key]
    if (va === vb) return 0
    if (va === null || va === undefined || va === '') return 1
    if (vb === null || vb === undefined || vb === '') return -1
    if (typeof va === 'number' && typeof vb === 'number') {
      return (va - vb) * factor
    }
    if (typeof va === 'boolean' && typeof vb === 'boolean') {
      return (Number(va) - Number(vb)) * factor
    }
    return String(va).localeCompare(String(vb), undefined, { numeric: true, sensitivity: 'base' }) * factor
  })
})

function toggleSort(columnKey: string) {
  if (sortKey.value !== columnKey) {
    sortKey.value = columnKey
    sortDir.value = 'asc'
    return
  }
  if (sortDir.value === 'asc') {
    sortDir.value = 'desc'
    return
  }
  sortKey.value = ''
  sortDir.value = 'asc'
}

function isCodeColumn(key: string): boolean {
  return (
    key === 'id'
    || key === 'client_id'
    || key === 'code'
    || key === 'token'
    || key.endsWith('_id')
    || key.endsWith('_uuid')
  )
}

function isIsoDate(value: unknown): boolean {
  return typeof value === 'string' && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}/.test(value)
}

function formatIsoDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

function isJsonLike(value: unknown): boolean {
  if (typeof value !== 'string') return false
  const trimmed = value.trim()
  return (trimmed.startsWith('{') && trimmed.endsWith('}'))
    || (trimmed.startsWith('[') && trimmed.endsWith(']'))
}

function formatCellValue(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'boolean') return value ? 'True' : 'False'
  if (isIsoDate(value)) return formatIsoDate(String(value))
  return String(value)
}

function rowIdentifier(row: Record<string, unknown>, idx: number): string {
  return String(row[props.pkName] ?? idx)
}

async function copyCell(cellId: string, value: unknown) {
  const text = value === null || value === undefined ? '' : String(value)
  if (!text || !(await copyToClipboard(text))) return
  copiedCellId.value = cellId
  if (copyTimer) clearTimeout(copyTimer)
  copyTimer = setTimeout(() => {
    copiedCellId.value = null
  }, 1500)
}
</script>

<template>
  <div class="db-card">
    <div class="db-toolbar">
      <div class="db-title-group">
        <h2>{{ modelLabel || modelKey }}</h2>
        <span class="row-count-pill">
          <template v-if="searchQuery.trim()">
            {{ filteredRows.length }} / {{ totalCount }} rows
          </template>
          <template v-else>
            {{ totalCount }} {{ totalCount === 1 ? 'row' : 'rows' }}
          </template>
        </span>
      </div>

      <div class="db-toolbar-actions">
        <div class="search-box">
          <svg class="search-icon" viewBox="0 0 20 20" fill="none" aria-hidden="true">
            <circle cx="9" cy="9" r="5.5" />
            <path d="m13.2 13.2 3.3 3.3" />
          </svg>
          <input
            v-model="searchQuery"
            class="search-input"
            type="search"
            placeholder="Filter loaded rows..."
            aria-label="Filter table rows"
          />
          <button
            v-if="searchQuery"
            class="search-clear"
            type="button"
            aria-label="Clear search"
            @click="searchQuery = ''"
          >
            <svg viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <path d="m4 4 8 8M12 4l-8 8" />
            </svg>
          </button>
        </div>

        <button
          v-if="createAllowed"
          class="add-record-btn"
          type="button"
          @click="emit('create')"
        >
          <svg viewBox="0 0 16 16" fill="none" aria-hidden="true">
            <path d="M8 3.2v9.6M3.2 8h9.6" />
          </svg>
          <span>Add record</span>
        </button>
      </div>
    </div>

    <div v-if="actionError" class="db-error-banner" role="alert">
      {{ actionError }}
    </div>

    <!-- Skeleton Loading State -->
    <div v-if="loading" class="db-skeleton" aria-busy="true" aria-label="Loading table data">
      <div v-for="n in 5" :key="n" class="skeleton-row">
        <span class="skeleton-cell skeleton-cell--sm"></span>
        <span class="skeleton-cell skeleton-cell--lg"></span>
        <span class="skeleton-cell skeleton-cell--md"></span>
        <span class="skeleton-cell skeleton-cell--sm"></span>
      </div>
    </div>

    <!-- Error State -->
    <div v-else-if="tableError" class="db-empty-state">
      <p class="db-empty-title db-empty-title--error">Could not load table</p>
      <p class="db-empty-desc">{{ tableError }}</p>
      <button class="empty-action-btn" type="button" @click="emit('refresh')">
        Try again
      </button>
    </div>

    <!-- Empty Table State -->
    <div v-else-if="rows.length === 0" class="db-empty-state">
      <div class="db-empty-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none">
          <ellipse cx="12" cy="6" rx="7" ry="2.6" />
          <path d="M5 6v6c0 1.4 3.1 2.6 7 2.6s7-1.2 7-2.6V6" />
          <path d="M5 12v6c0 1.4 3.1 2.6 7 2.6s7-1.2 7-2.6v-6" />
        </svg>
      </div>
      <p class="db-empty-title">No records in {{ modelLabel || modelKey }}</p>
      <p class="db-empty-desc">
        {{ createAllowed ? 'Create the first record to populate this table.' : 'Records created by the system will appear here.' }}
      </p>
      <button
        v-if="createAllowed"
        class="add-record-btn"
        type="button"
        @click="emit('create')"
      >
        + Add record
      </button>
    </div>

    <!-- Empty Search Results -->
    <div v-else-if="filteredRows.length === 0" class="db-empty-state">
      <p class="db-empty-title">No matching records</p>
      <p class="db-empty-desc">No loaded rows match "{{ searchQuery }}".</p>
      <button class="empty-action-btn" type="button" @click="searchQuery = ''">
        Clear filter
      </button>
    </div>

    <!-- Data Table -->
    <div v-else class="table-scroll">
      <table class="db-table">
        <thead>
          <tr>
            <th
              v-for="col in columns"
              :key="col.key"
              :aria-sort="sortKey === col.key ? (sortDir === 'asc' ? 'ascending' : 'descending') : 'none'"
            >
              <button
                class="sort-btn"
                type="button"
                @click="toggleSort(col.key)"
              >
                <span>{{ col.label }}</span>
                <svg
                  class="sort-icon"
                  :class="{
                    'is-active': sortKey === col.key,
                    'is-desc': sortKey === col.key && sortDir === 'desc',
                  }"
                  viewBox="0 0 16 16"
                  fill="none"
                  aria-hidden="true"
                >
                  <path d="M5 6.5 8 3.5l3 3M5 9.5l3 3 3-3" />
                </svg>
              </button>
            </th>
            <th class="sticky-actions-col actions-heading">Actions</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(row, rowIdx) in filteredRows"
            :key="rowIdentifier(row, rowIdx)"
            class="db-row"
            :class="{ 'is-selected': activeRowKey && activeRowKey === rowIdentifier(row, rowIdx) }"
            @click="emit('view', row)"
          >
            <td v-for="col in columns" :key="col.key">
              <span
                v-if="typeof row[col.key] === 'boolean'"
                class="bool-pill"
                :class="row[col.key] ? 'bool-pill--true' : 'bool-pill--false'"
              >
                <span class="bool-dot" aria-hidden="true"></span>
                {{ row[col.key] ? 'True' : 'False' }}
              </span>

              <div v-else-if="isCodeColumn(col.key) && row[col.key] !== null && row[col.key] !== undefined && row[col.key] !== ''" class="code-cell">
                <code class="code-chip" :title="String(row[col.key])">
                  {{ formatCellValue(row[col.key]) }}
                </code>
                <button
                  v-if="col.key === pkName"
                  class="inline-copy-btn"
                  type="button"
                  :aria-label="`Copy the whole ${modelLabel} row as JSON`"
                  title="Copy the whole row as JSON"
                  @click.stop="copyCell(`${rowIdx}-${col.key}`, rowAsJson(row, columns))"
                >
                  {{ copiedCellId === `${rowIdx}-${col.key}` ? 'Copied' : 'Copy row' }}
                </button>
                <button
                  v-else
                  class="inline-copy-btn"
                  type="button"
                  :aria-label="`Copy ${col.label}`"
                  @click.stop="copyCell(`${rowIdx}-${col.key}`, row[col.key])"
                >
                  {{ copiedCellId === `${rowIdx}-${col.key}` ? 'Copied' : 'Copy' }}
                </button>
              </div>

              <span
                v-else-if="isJsonLike(row[col.key])"
                class="json-chip"
                :title="String(row[col.key])"
              >
                {{ formatCellValue(row[col.key]) }}
              </span>

              <span
                v-else-if="row[col.key] === null || row[col.key] === undefined || row[col.key] === ''"
                class="cell-empty"
              >
                —
              </span>

              <span
                v-else
                class="cell-value"
                :title="String(row[col.key])"
              >
                {{ formatCellValue(row[col.key]) }}
              </span>
            </td>

            <td class="sticky-actions-col row-actions" @click.stop>
              <div class="row-actions-group">
                <button
                  class="icon-action-btn"
                  type="button"
                  title="Preview record"
                  aria-label="Preview record"
                  @click="emit('view', row)"
                >
                  <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                    <path d="M2 10s3-5.5 8-5.5S18 10 18 10s-3 5.5-8 5.5S2 10 2 10Z" />
                    <circle cx="10" cy="10" r="2.2" />
                  </svg>
                </button>
                <button
                  class="icon-action-btn"
                  type="button"
                  title="Edit record"
                  aria-label="Edit record"
                  :disabled="!canEdit"
                  @click="emit('edit', row)"
                >
                  <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                    <path d="M13.5 3.5a2.1 2.1 0 0 1 3 3L7 16l-4 1 1-4 9.5-9.5Z" />
                  </svg>
                </button>
                <button
                  class="icon-action-btn icon-action-btn--danger"
                  type="button"
                  title="Delete record"
                  aria-label="Delete record"
                  :disabled="deletingRowKey === String(row[pkName])"
                  @click="emit('delete', row)"
                >
                  <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                    <path d="M4.5 6h11M8 6V4.5a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1V6m2 0-.6 9.2a1.5 1.5 0 0 1-1.5 1.3H8.1a1.5 1.5 0 0 1-1.5-1.3L6 6" />
                  </svg>
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.db-card {
  border: 1px solid #e9ebf2;
  border-radius: 10px;
  background: #fff;
  overflow: hidden;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
}

.db-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 18px 24px;
  border-bottom: 1px solid #e9ebf2;
}

.db-title-group {
  display: flex;
  align-items: center;
  gap: 10px;
}

.db-title-group h2 {
  margin: 0;
  font-size: 16px;
  font-weight: 650;
  color: var(--color-ink);
}

.row-count-pill {
  padding: 3px 9px;
  border-radius: 999px;
  background: #f0f1ff;
  color: var(--color-primary-dark);
  font-size: 11px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.db-toolbar-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.search-box {
  position: relative;
  display: flex;
  align-items: center;
}

.search-icon {
  position: absolute;
  left: 10px;
  width: 15px;
  height: 15px;
  stroke: #8993a5;
  stroke-width: 1.7;
  stroke-linecap: round;
  pointer-events: none;
}

.search-input {
  width: 240px;
  max-width: 100%;
  height: 36px;
  padding: 0 30px 0 32px;
  border: 1px solid #dfe3ed;
  border-radius: 7px;
  background: #f9fafc;
  color: var(--color-ink);
  font-size: 12px;
  transition: border-color 150ms ease, background 150ms ease, box-shadow 150ms ease;
}

.search-input:focus {
  outline: none;
  background: #fff;
  border-color: var(--color-primary);
  box-shadow: 0 0 0 3px rgba(90, 98, 232, 0.12);
}

.search-clear {
  position: absolute;
  right: 6px;
  display: grid;
  width: 22px;
  height: 22px;
  place-items: center;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: #8993a5;
  cursor: pointer;
}

.search-clear:hover {
  background: #eef0f6;
  color: var(--color-ink);
}

.search-clear svg {
  width: 12px;
  height: 12px;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
}

.add-record-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 36px;
  padding: 0 14px;
  border: 0;
  border-radius: 7px;
  background: var(--color-primary);
  color: #fff;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: background 150ms ease;
}

.add-record-btn:hover {
  background: var(--color-primary-dark);
}

.add-record-btn svg {
  width: 14px;
  height: 14px;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
}

.db-error-banner {
  margin: 16px 24px 0;
  padding: 10px 14px;
  border: 1px solid #fecaca;
  border-radius: 7px;
  background: #fef2f2;
  color: #b91c1c;
  font-size: 12px;
}

/* Skeleton */
.db-skeleton {
  display: grid;
  gap: 12px;
  padding: 20px 24px;
}

.skeleton-row {
  display: grid;
  grid-template-columns: 90px 1.6fr 1.1fr 80px;
  gap: 16px;
  align-items: center;
  padding: 10px 0;
  border-bottom: 1px solid #f3f4f8;
}

.skeleton-cell {
  height: 14px;
  border-radius: 6px;
  background: linear-gradient(90deg, #f0f2f7 25%, #e6e9f2 50%, #f0f2f7 75%);
  background-size: 200% 100%;
  animation: shimmer 1.3s infinite linear;
}

@keyframes shimmer {
  0% {
    background-position: 200% 0;
  }
  100% {
    background-position: -200% 0;
  }
}

/* Empty states */
.db-empty-state {
  display: grid;
  justify-items: center;
  gap: 8px;
  padding: 48px 24px;
  text-align: center;
}

.db-empty-icon {
  display: grid;
  width: 44px;
  height: 44px;
  place-items: center;
  margin-bottom: 4px;
  border-radius: 10px;
  background: #f4f5fa;
  color: #8993a5;
}

.db-empty-icon svg {
  width: 22px;
  height: 22px;
  stroke: currentColor;
  stroke-width: 1.6;
}

.db-empty-title {
  margin: 0;
  font-size: 14px;
  font-weight: 650;
  color: var(--color-ink);
}

.db-empty-title--error {
  color: #b91c1c;
}

.db-empty-desc {
  margin: 0 0 8px;
  max-width: 360px;
  font-size: 13px;
  color: #78839a;
}

.empty-action-btn {
  padding: 7px 14px;
  border: 1px solid #dfe3ed;
  border-radius: 6px;
  background: #fff;
  color: #475569;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.empty-action-btn:hover {
  background: #f8fafc;
}

/* Table */
.table-scroll {
  width: 100%;
  max-height: calc(100vh - 280px);
  min-height: 220px;
  overflow: auto;
}

.db-table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  font-size: 13px;
  text-align: left;
}

.db-table thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  padding: 10px 18px;
  background: #fafbfe;
  border-bottom: 1px solid #e9ebf2;
  color: #6b768c;
  font-size: 11px;
  font-weight: 650;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.sort-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 0;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-transform: inherit;
  letter-spacing: inherit;
  cursor: pointer;
}

.sort-btn:hover {
  color: var(--color-ink);
}

.sort-icon {
  width: 13px;
  height: 13px;
  stroke: currentColor;
  stroke-width: 1.6;
  stroke-linecap: round;
  stroke-linejoin: round;
  opacity: 0.45;
  transition: opacity 150ms ease, transform 150ms ease;
}

.sort-icon.is-active {
  opacity: 1;
  color: var(--color-primary);
}

.sort-icon.is-desc {
  transform: rotate(180deg);
}

.db-table tbody td {
  padding: 12px 18px;
  border-bottom: 1px solid #f1f3f8;
  color: #303b50;
  vertical-align: middle;
}

.db-row {
  cursor: pointer;
  transition: background 120ms ease;
}

.db-row:hover td {
  background: #f8f9fd;
}

.db-row.is-selected td {
  background: #f0f2ff;
}

.sticky-actions-col {
  position: sticky;
  right: 0;
  background: #fff;
  box-shadow: -6px 0 12px -8px rgba(15, 23, 42, 0.14);
}

.db-table thead .sticky-actions-col {
  z-index: 3;
  background: #fafbfe;
}

.db-row:hover .sticky-actions-col {
  background: #f8f9fd;
}

.db-row.is-selected .sticky-actions-col {
  background: #f0f2ff;
}

.actions-heading {
  text-align: right;
}

.row-actions {
  white-space: nowrap;
  text-align: right;
}

.row-actions-group {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.icon-action-btn {
  display: grid;
  width: 30px;
  height: 30px;
  place-items: center;
  border: 1px solid #e5e8f0;
  border-radius: 6px;
  background: #fff;
  color: #59657b;
  cursor: pointer;
  transition: background 140ms ease, color 140ms ease, border-color 140ms ease;
}

.icon-action-btn:hover:not(:disabled) {
  background: #f0f1ff;
  border-color: #c7cbff;
  color: var(--color-primary-dark);
}

.icon-action-btn--danger:hover:not(:disabled) {
  background: #fef2f2;
  border-color: #fecaca;
  color: #dc2626;
}

.icon-action-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.icon-action-btn svg {
  width: 15px;
  height: 15px;
  stroke: currentColor;
  stroke-width: 1.65;
  stroke-linecap: round;
  stroke-linejoin: round;
}

/* Cell formatting */
.cell-value {
  display: inline-block;
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  vertical-align: middle;
}

.cell-empty {
  color: #a3acc0;
}

.code-cell {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.code-chip {
  display: inline-block;
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding: 3px 7px;
  border-radius: 5px;
  background: #f4f5f9;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 11px;
  color: #1e293b;
}

.inline-copy-btn {
  opacity: 0;
  padding: 2px 6px;
  border: 1px solid #dfe3ed;
  border-radius: 4px;
  background: #fff;
  color: #59657b;
  font-size: 10px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition: opacity 120ms ease, background 120ms ease;
}

.db-row:hover .inline-copy-btn,
.inline-copy-btn:focus-visible {
  opacity: 1;
}

.inline-copy-btn:hover {
  background: #f0f1ff;
  color: var(--color-primary-dark);
}

.json-chip {
  display: inline-block;
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding: 2px 8px;
  border: 1px solid #e5e8f0;
  border-radius: 5px;
  background: #f8fafc;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 11px;
  color: #475569;
  vertical-align: middle;
}

.bool-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
}

.bool-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}

.bool-pill--true {
  background: #ecfdf5;
  color: #059669;
}

.bool-pill--true .bool-dot {
  background: #10b981;
}

.bool-pill--false {
  background: #f4f5f9;
  color: #64748b;
}

.bool-pill--false .bool-dot {
  background: #94a3b8;
}

button:focus-visible,
input:focus-visible {
  outline: 2px solid var(--color-primary);
  outline-offset: 2px;
}

@media (prefers-reduced-motion: reduce) {
  .skeleton-cell {
    animation: none;
  }
}
</style>
