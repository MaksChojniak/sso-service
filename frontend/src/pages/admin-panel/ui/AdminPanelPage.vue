<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { apiRequest } from '@/shared/api/client'
import ConfirmDeleteModal from './ConfirmDeleteModal.vue'
import DatabaseModelView from './DatabaseModelView.vue'
import DatabaseRecordDrawer from './DatabaseRecordDrawer.vue'
import type {
  DatabaseColumn,
  DatabaseFormField,
  DatabaseModelSummary,
} from './types'

const router = useRouter()
const mobileNavigationOpen = ref(false)
const mobileNavClose = ref<HTMLButtonElement | null>(null)

// Lock page scroll behind the mobile navigation overlay and move focus into it.
watch(mobileNavigationOpen, (open) => {
  document.body.style.overflow = open ? 'hidden' : ''
  if (open) requestAnimationFrame(() => mobileNavClose.value?.focus())
})

function handleGlobalKeydown(event: KeyboardEvent) {
  if (event.key !== 'Escape') return
  if (newClientModalOpen.value && !generatedSecret.value) closeNewClientModal()
  else if (mobileNavigationOpen.value) mobileNavigationOpen.value = false
}

onMounted(() => document.addEventListener('keydown', handleGlobalKeydown))
onBeforeUnmount(() => {
  document.removeEventListener('keydown', handleGlobalKeydown)
  document.body.style.overflow = ''
})

interface Stats {
  total_clients: number
  active_clients: number
  total_users: number
  active_tokens: number
}

interface ClientApp {
  client_id: string
  name: string
  service_url: string
  redirect_uris: string[]
  is_active: boolean
  has_signing_key: boolean
  created_at: string
}

const activeSection = ref<'overview' | 'database'>('overview')

const stats = ref<Stats>({
  total_clients: 0,
  active_clients: 0,
  total_users: 0,
  active_tokens: 0,
})

const clients = ref<ClientApp[]>([])
const copiedClientId = ref('')

async function copyClientId(clientId: string) {
  try {
    await navigator.clipboard.writeText(clientId)
    copiedClientId.value = clientId
    setTimeout(() => {
      if (copiedClientId.value === clientId) copiedClientId.value = ''
    }, 1500)
  } catch {
    /* clipboard unavailable */
  }
}
const isLoading = ref(true)
const newClientModalOpen = ref(false)
const newClientName = ref('')
const newClientServiceUrl = ref('')
const newClientRedirectUri = ref('')
const createError = ref('')
const generatedSecret = ref('')
const createdClientId = ref('')
const isCreatingClient = ref(false)
const secretCopied = ref(false)
const clientNameInput = ref<HTMLInputElement | null>(null)

const redirectUriCount = computed(
  () => newClientRedirectUri.value.split('\n').filter(line => line.trim()).length,
)

watch(newClientModalOpen, (open) => {
  if (open) requestAnimationFrame(() => clientNameInput.value?.focus())
})

function openNewClientModal() {
  createError.value = ''
  newClientModalOpen.value = true
}

function closeNewClientModal() {
  if (isCreatingClient.value) return
  newClientModalOpen.value = false
  generatedSecret.value = ''
  createdClientId.value = ''
  createError.value = ''
  secretCopied.value = false
}

async function copySecret() {
  try {
    await navigator.clipboard.writeText(generatedSecret.value)
    secretCopied.value = true
  } catch {
    /* clipboard unavailable */
  }
}

const databaseModels = ref<DatabaseModelSummary[]>([])
const selectedModelKey = ref('')
const selectedModelLabel = ref('')
const tableColumns = ref<DatabaseColumn[]>([])
const tableRows = ref<Record<string, unknown>[]>([])
const tableTotalCount = ref(0)
const isTableLoading = ref(false)
const tableError = ref('')
const tablePkName = ref('id')
const tableCreateAllowed = ref(false)
const formFields = ref<DatabaseFormField[]>([])
const formValues = ref<Record<string, Record<string, unknown>>>({})
const rowEditorOpen = ref(false)
const rowEditorMode = ref<'view' | 'create' | 'edit'>('view')
const activeRow = ref<Record<string, unknown> | null>(null)
const editingRowKey = ref('')
const rowEditorValues = ref<Record<string, unknown>>({})
const rowEditorError = ref('')
const rowEditorSaving = ref(false)
const databaseActionError = ref('')
const deletingRowKey = ref('')
const pendingDeleteRow = ref<Record<string, unknown> | null>(null)

function handleAuthFailure(status: number) {
  if (status === 401 || status === 403) {
    void router.replace('/not-allowed')
    return true
  }
  return false
}

async function fetchDashboard() {
  isLoading.value = true
  const { data, status } = await apiRequest('/api/v1/admin/clients/stats/overview')
  if (handleAuthFailure(status)) return
  if (data?.stats) {
    stats.value = data.stats
    clients.value = data.recent_clients || []
  }
  isLoading.value = false
}

async function fetchDatabaseModels() {
  const { data, status } = await apiRequest('/api/v1/admin/database/models')
  if (handleAuthFailure(status)) return
  if (Array.isArray(data?.models)) {
    databaseModels.value = data.models
  }
}

async function fetchDatabaseTable(modelKey: string) {
  isTableLoading.value = true
  tableError.value = ''
  selectedModelLabel.value = modelKey
  tableCreateAllowed.value = false
  tableColumns.value = []
  formFields.value = []
  formValues.value = {}
  tableRows.value = []
  tableTotalCount.value = 0
  const { data, error, status } = await apiRequest(`/api/v1/admin/database/models/${encodeURIComponent(modelKey)}`)
  if (handleAuthFailure(status)) return
  if (error) {
    tableError.value = error
    tableColumns.value = []
    tableRows.value = []
    tableTotalCount.value = 0
  } else if (data) {
    selectedModelLabel.value = data.model?.label || modelKey
    tablePkName.value = data.model?.pk_name || 'id'
    tableCreateAllowed.value = Boolean(data.model?.create_allowed)
    tableColumns.value = data.columns || []
    formFields.value = data.form_fields || []
    formValues.value = data.form_values || {}
    tableRows.value = data.rows || []
    tableTotalCount.value = data.total_count ?? 0
  }
  isTableLoading.value = false
}

function formatFormValue(field: DatabaseFormField, value: unknown): unknown {
  if ((field.choices || field.options) && value !== null && value !== undefined) {
    return String(value)
  }
  if (field.type === 'json') {
    return JSON.stringify(value ?? field.initial ?? null, null, 2)
  }
  if (field.type === 'datetime-local' && typeof value === 'string') {
    const date = new Date(value)
    if (!Number.isNaN(date.getTime())) {
      const localDate = new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
      return localDate.toISOString().slice(0, 16)
    }
  }
  if (field.type === 'date' && typeof value === 'string') {
    return value.slice(0, 10)
  }
  if (field.type === 'relation' && value !== null && value !== undefined) {
    return String(value)
  }
  return value ?? ''
}

function openCreateDatabaseRow() {
  rowEditorMode.value = 'create'
  activeRow.value = null
  editingRowKey.value = ''
  rowEditorError.value = ''
  rowEditorValues.value = Object.fromEntries(
    formFields.value.map((field) => [
      field.key,
      formatFormValue(
        field,
        field.initial ?? (field.type === 'boolean' ? false : field.type === 'json' ? [] : ''),
      ),
    ]),
  )
  rowEditorOpen.value = true
}

function openViewDatabaseRow(row: Record<string, unknown>) {
  const rowKey = String(row[tablePkName.value] ?? '')
  activeRow.value = row
  editingRowKey.value = rowKey
  rowEditorError.value = ''
  rowEditorMode.value = 'view'
  rowEditorOpen.value = true
}

function openEditDatabaseRow(row: Record<string, unknown>) {
  const rowKey = String(row[tablePkName.value] ?? '')
  const values = formValues.value[rowKey]
  if (!values) {
    databaseActionError.value = 'Could not load editable values for this record.'
    return
  }
  activeRow.value = row
  rowEditorMode.value = 'edit'
  editingRowKey.value = rowKey
  rowEditorError.value = ''
  rowEditorValues.value = Object.fromEntries(
    formFields.value.map((field) => [
      field.key,
      formatFormValue(field, values[field.key]),
    ]),
  )
  rowEditorOpen.value = true
}

function switchToEditFromView() {
  if (!activeRow.value) return
  openEditDatabaseRow(activeRow.value)
}

function switchToViewFromEdit() {
  if (!activeRow.value || rowEditorSaving.value) return
  rowEditorError.value = ''
  rowEditorMode.value = 'view'
}

function closeRowEditor() {
  if (rowEditorSaving.value) return
  rowEditorOpen.value = false
  rowEditorError.value = ''
}

function updateRowEditorFieldValue(fieldKey: string, value: unknown) {
  rowEditorValues.value[fieldKey] = value
}

async function saveDatabaseRow() {
  rowEditorError.value = ''
  databaseActionError.value = ''
  const payload: Record<string, unknown> = {}

  for (const field of formFields.value) {
    const value = rowEditorValues.value[field.key]
    if (field.type === 'json' && typeof value === 'string' && value.trim()) {
      try {
        payload[field.key] = JSON.parse(value)
      } catch {
        rowEditorError.value = `${field.label} must contain valid JSON.`
        return
      }
    } else {
      payload[field.key] = value
    }
  }

  rowEditorSaving.value = true
  const collectionUrl = `/api/v1/admin/database/models/${encodeURIComponent(selectedModelKey.value)}`
  const request = rowEditorMode.value === 'create'
    ? await apiRequest(collectionUrl, {
        method: 'POST',
        body: JSON.stringify(payload),
      })
    : await apiRequest(
        `${collectionUrl}/${encodeURIComponent(editingRowKey.value)}`,
        {
          method: 'PATCH',
          body: JSON.stringify(payload),
        },
      )
  rowEditorSaving.value = false

  if (handleAuthFailure(request.status)) return
  if (request.error) {
    rowEditorError.value = request.error
    return
  }

  rowEditorOpen.value = false
  await Promise.all([
    fetchDatabaseTable(selectedModelKey.value),
    fetchDatabaseModels(),
  ])
}

function requestDeleteDatabaseRow(row: Record<string, unknown>) {
  const rowKey = String(row[tablePkName.value] ?? '')
  if (!rowKey) return
  pendingDeleteRow.value = row
}

function cancelDeleteDatabaseRow() {
  if (deletingRowKey.value) return
  pendingDeleteRow.value = null
}

async function confirmDeleteDatabaseRow() {
  const row = pendingDeleteRow.value
  if (!row) return
  const rowKey = String(row[tablePkName.value] ?? '')
  if (!rowKey) return

  databaseActionError.value = ''
  deletingRowKey.value = rowKey
  const { error, status } = await apiRequest(
    `/api/v1/admin/database/models/${encodeURIComponent(selectedModelKey.value)}/${encodeURIComponent(rowKey)}`,
    { method: 'DELETE' },
  )
  deletingRowKey.value = ''
  if (handleAuthFailure(status)) return
  pendingDeleteRow.value = null
  if (error) {
    databaseActionError.value = error
    return
  }

  if (rowEditorOpen.value && editingRowKey.value === rowKey) {
    rowEditorOpen.value = false
    activeRow.value = null
  }

  await Promise.all([
    fetchDatabaseTable(selectedModelKey.value),
    fetchDatabaseModels(),
  ])
}

function selectOverview() {
  activeSection.value = 'overview'
  mobileNavigationOpen.value = false
}

function selectDatabaseModel(modelKey: string) {
  activeSection.value = 'database'
  selectedModelKey.value = modelKey
  databaseActionError.value = ''
  rowEditorOpen.value = false
  activeRow.value = null
  pendingDeleteRow.value = null
  mobileNavigationOpen.value = false
  void fetchDatabaseTable(modelKey)
}

async function handleCreateClient() {
  if (isCreatingClient.value) return
  createError.value = ''
  generatedSecret.value = ''
  isCreatingClient.value = true

  const redirectUris = newClientRedirectUri.value
    .split('\n')
    .map(u => u.trim())
    .filter(Boolean)

  const { data, error, status } = await apiRequest('/api/v1/admin/clients/', {
    method: 'POST',
    body: JSON.stringify({
      name: newClientName.value,
      service_url: newClientServiceUrl.value,
      redirect_uris: redirectUris,
    }),
  })
  isCreatingClient.value = false
  if (handleAuthFailure(status)) return

  if (error) {
    createError.value = error
    return
  }

  if (data?.client) {
    generatedSecret.value = data.client.client_secret || ''
    createdClientId.value = data.client.client_id || ''
    secretCopied.value = false
    newClientName.value = ''
    newClientServiceUrl.value = ''
    newClientRedirectUri.value = ''
    void fetchDashboard()
    void fetchDatabaseModels()
  }
}

const isSigningOut = ref(false)

async function handleSignOut() {
  if (isSigningOut.value) return
  isSigningOut.value = true
  try {
    await apiRequest('/api/v1/auth/logout', { method: 'POST' })
    await router.push('/admin/login')
  } finally {
    isSigningOut.value = false
  }
}

onMounted(() => {
  void fetchDashboard()
  void fetchDatabaseModels()
})
</script>

<template>
  <div class="admin-shell">
    <aside class="sidebar" aria-label="Admin navigation">
      <RouterLink class="brand" to="/admin" aria-label="mk.dev admin home">
        <span class="brand-mark" aria-hidden="true">
          <span></span><span></span><span></span><span></span>
        </span>
        <span>mk.dev <span class="brand-suffix">admin</span></span>
      </RouterLink>

      <button
        class="mobile-nav-toggle"
        type="button"
        aria-controls="admin-navigation"
        :aria-expanded="mobileNavigationOpen"
        :aria-label="mobileNavigationOpen ? 'Close navigation' : 'Open navigation'"
        @click="mobileNavigationOpen = !mobileNavigationOpen"
      >
        <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
          <path d="M3 5h14M3 10h14M3 15h14" />
        </svg>
      </button>

      <div
        id="admin-navigation"
        class="sidebar-content"
        :class="{ 'is-open': mobileNavigationOpen }"
      >
        <div class="mobile-navigation-header">
          <span>Navigation</span>
          <button
            ref="mobileNavClose"
            class="mobile-nav-close"
            type="button"
            aria-label="Close navigation"
            @click="mobileNavigationOpen = false"
          >
            <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <path d="m5 5 10 10M15 5 5 15" />
            </svg>
          </button>
        </div>

        <div class="admin-profile">
          <span class="avatar" aria-hidden="true">A</span>
          <span class="profile-copy">
            <span class="profile-name">Administrator</span>
            <span class="profile-role">Admin account</span>
          </span>
        </div>

        <div class="sidebar-section-label">WORKSPACE</div>
        <nav class="navigation" aria-label="Workspace navigation">
          <button
            class="nav-link nav-btn"
            type="button"
            :aria-current="activeSection === 'overview' ? 'page' : undefined"
            @click="selectOverview"
          >
            <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <rect x="3" y="3" width="5" height="5" rx="1" />
              <rect x="12" y="3" width="5" height="5" rx="1" />
              <rect x="3" y="12" width="5" height="5" rx="1" />
              <rect x="12" y="12" width="5" height="5" rx="1" />
            </svg>
            <span>Overview</span>
          </button>
        </nav>

        <div class="sidebar-section-label sidebar-section-label--spaced">DATABASE</div>
        <nav class="navigation" aria-label="Database tables navigation">
          <button
            v-for="model in databaseModels"
            :key="model.key"
            class="nav-link nav-btn"
            type="button"
            :aria-current="activeSection === 'database' && selectedModelKey === model.key ? 'page' : undefined"
            @click="selectDatabaseModel(model.key)"
          >
            <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <ellipse cx="10" cy="5" rx="6" ry="2.2" />
              <path d="M4 5v5c0 1.2 2.7 2.2 6 2.2s6-1 6-2.2V5" />
              <path d="M4 10v5c0 1.2 2.7 2.2 6 2.2s6-1 6-2.2v-5" />
            </svg>
            <span class="nav-label">{{ model.label }}</span>
            <span class="nav-count">{{ model.count }}</span>
          </button>
        </nav>

        <div class="sidebar-bottom">
          <button
            class="sign-out"
            type="button"
            :disabled="isSigningOut"
            :aria-busy="isSigningOut || undefined"
            @click="handleSignOut"
          >
            <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
              <path d="M8 4H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3" />
              <path d="M12 6.5 15.5 10 12 13.5M15.5 10H8" />
            </svg>
            <span>{{ isSigningOut ? 'Signing out…' : 'Sign out' }}</span>
          </button>
        </div>
      </div>
    </aside>

    <main class="workspace">
      <header class="workspace-header">
        <div class="header-titles">
          <p v-if="activeSection === 'overview'" class="breadcrumb">Workspace <span>/</span> Overview</p>
          <p v-else class="breadcrumb">Database <span>/</span> {{ selectedModelLabel || selectedModelKey }}</p>
          <h1>{{ activeSection === 'overview' ? 'Overview' : (selectedModelLabel || selectedModelKey) }}</h1>
        </div>
        <button
          v-if="activeSection === 'overview'"
          class="primary-btn"
          type="button"
          @click="openNewClientModal"
        >
          + Add Client Application
        </button>
        <button
          v-else
          class="secondary-btn"
          type="button"
          @click="fetchDatabaseTable(selectedModelKey); fetchDatabaseModels()"
        >
          Refresh Table
        </button>
      </header>

      <section v-if="activeSection === 'overview'" class="workspace-content" aria-label="Workspace content">
        <!-- Stats cards -->
        <div class="stats-grid">
          <div class="stat-card">
            <span class="stat-label">Active Clients</span>
            <span class="stat-value">{{ stats.active_clients }} / {{ stats.total_clients }}</span>
          </div>
          <div class="stat-card">
            <span class="stat-label">Registered Users</span>
            <span class="stat-value">{{ stats.total_users }}</span>
          </div>
          <div class="stat-card">
            <span class="stat-label">Active Tokens</span>
            <span class="stat-value">{{ stats.active_tokens }}</span>
          </div>
        </div>

        <!-- Clients table -->
        <div class="content-card clients-card">
          <div class="card-header">
            <div class="card-title-group">
              <h2>Registered Client Applications</h2>
              <span v-if="!isLoading" class="row-count-pill">{{ clients.length }}</span>
            </div>
            <button class="refresh-btn" type="button" :disabled="isLoading" @click="fetchDashboard">
              <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                <path d="M16 10a6 6 0 1 1-1.8-4.3M16 4v3.5h-3.5" />
              </svg>
              Refresh
            </button>
          </div>

          <div v-if="isLoading" class="clients-skeleton" aria-busy="true" aria-label="Loading applications">
            <div v-for="n in 3" :key="n" class="skeleton-row">
              <span class="skeleton-cell"></span>
              <span class="skeleton-cell"></span>
              <span class="skeleton-cell"></span>
              <span class="skeleton-cell"></span>
            </div>
          </div>

          <div v-else-if="clients.length === 0" class="clients-empty">
            <span class="clients-empty-icon" aria-hidden="true">
              <svg viewBox="0 0 20 20" fill="none">
                <rect x="3" y="4" width="14" height="12" rx="2" />
                <path d="M3 8h14" />
              </svg>
            </span>
            <p class="clients-empty-title">No client applications yet</p>
            <p class="clients-empty-desc">Register your first application to let it sign users in via SSO.</p>
            <button class="empty-action-btn" type="button" @click="openNewClientModal">
              + Add Client Application
            </button>
          </div>

          <div v-else class="table-scroll">
            <table class="clients-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Client ID</th>
                  <th>Service URL</th>
                  <th>Keys</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="c in clients" :key="c.client_id" class="client-row">
                  <td class="cell-name">{{ c.name }}</td>
                  <td>
                    <span class="code-cell">
                      <code class="code-chip" :title="c.client_id">{{ c.client_id }}</code>
                      <button
                        class="inline-copy-btn"
                        type="button"
                        :aria-label="`Copy client ID ${c.client_id}`"
                        @click="copyClientId(c.client_id)"
                      >
                        {{ copiedClientId === c.client_id ? 'Copied' : 'Copy' }}
                      </button>
                    </span>
                  </td>
                  <td>
                    <a :href="c.service_url" target="_blank" rel="noreferrer" class="link cell-value" :title="c.service_url">
                      {{ c.service_url }}
                    </a>
                  </td>
                  <td>
                    <span v-if="c.has_signing_key" class="bool-pill bool-pill--true">
                      <span class="bool-dot"></span>RSA 2048
                    </span>
                    <span v-else class="bool-pill bool-pill--warn">
                      <span class="bool-dot"></span>No key
                    </span>
                  </td>
                  <td>
                    <span v-if="c.is_active" class="bool-pill bool-pill--true">
                      <span class="bool-dot"></span>Active
                    </span>
                    <span v-else class="bool-pill bool-pill--false">
                      <span class="bool-dot"></span>Inactive
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- Add Client Modal -->
        <Teleport to="body">
          <Transition name="client-modal">
            <div
              v-if="newClientModalOpen"
              class="modal-backdrop"
              @click.self="!generatedSecret && closeNewClientModal()"
            >
              <div
                class="modal-card"
                role="dialog"
                aria-modal="true"
                aria-labelledby="new-client-title"
                aria-describedby="new-client-desc"
              >
                <div class="modal-header">
                  <span class="modal-icon" :class="{ 'modal-icon--success': generatedSecret }" aria-hidden="true">
                    <svg v-if="!generatedSecret" viewBox="0 0 20 20" fill="none">
                      <rect x="3" y="4" width="14" height="12" rx="2" />
                      <path d="M3 8h14M10 10.5v3.5M8.25 12.25h3.5" />
                    </svg>
                    <svg v-else viewBox="0 0 20 20" fill="none">
                      <path d="m5 10.5 3 3 7-7" />
                    </svg>
                  </span>
                  <div class="modal-heading">
                    <h3 id="new-client-title">
                      {{ generatedSecret ? 'Client application created' : 'Register client application' }}
                    </h3>
                    <p id="new-client-desc">
                      {{ generatedSecret
                        ? 'Save the credentials below before closing this window.'
                        : 'An RSA signing key and client secret will be generated automatically.' }}
                    </p>
                  </div>
                  <button
                    class="close-btn"
                    type="button"
                    aria-label="Close"
                    :disabled="isCreatingClient"
                    @click="closeNewClientModal"
                  >
                    <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                      <path d="m5 5 10 10M15 5 5 15" />
                    </svg>
                  </button>
                </div>

                <div v-if="generatedSecret" class="modal-body">
                  <div v-if="createdClientId" class="credential">
                    <span class="credential-label">Client ID</span>
                    <code class="credential-value">{{ createdClientId }}</code>
                  </div>

                  <div class="credential">
                    <span class="credential-label">Client secret</span>
                    <div class="secret-row">
                      <code class="credential-value credential-value--secret">{{ generatedSecret }}</code>
                      <button class="copy-btn" type="button" @click="copySecret">
                        <svg v-if="!secretCopied" viewBox="0 0 20 20" fill="none" aria-hidden="true">
                          <rect x="7" y="7" width="10" height="10" rx="2" />
                          <path d="M13 7V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2" />
                        </svg>
                        <svg v-else viewBox="0 0 20 20" fill="none" aria-hidden="true">
                          <path d="m5 10.5 3 3 7-7" />
                        </svg>
                        {{ secretCopied ? 'Copied' : 'Copy' }}
                      </button>
                    </div>
                  </div>

                  <div class="secret-warning" role="note">
                    <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
                      <path d="M10 7.5v3.5m0 2.5h.01" />
                      <path d="M8.6 3.4 2.3 14.5A1.6 1.6 0 0 0 3.7 17h12.6a1.6 1.6 0 0 0 1.4-2.5L11.4 3.4a1.6 1.6 0 0 0-2.8 0Z" />
                    </svg>
                    <p>This secret is shown only once. Store it in a secure place — it cannot be recovered later.</p>
                  </div>

                  <div class="modal-actions">
                    <button class="primary-btn" type="button" @click="closeNewClientModal">
                      {{ secretCopied ? 'Done' : 'I have saved the secret' }}
                    </button>
                  </div>
                </div>

                <form v-else class="modal-body modal-form" novalidate @submit.prevent="handleCreateClient">
                  <div v-if="createError" class="error-banner" role="alert">{{ createError }}</div>

                  <label class="modal-field">
                    <span class="field-label">Application name</span>
                    <input
                      ref="clientNameInput"
                      v-model="newClientName"
                      placeholder="e.g. My Dashboard"
                      autocomplete="off"
                      required
                    />
                  </label>

                  <label class="modal-field">
                    <span class="field-label">Service URL</span>
                    <input
                      v-model="newClientServiceUrl"
                      type="url"
                      inputmode="url"
                      placeholder="https://app.example.com"
                      autocomplete="off"
                      required
                    />
                    <span class="field-hint">Where users land after signing in.</span>
                  </label>

                  <label class="modal-field">
                    <span class="field-label">
                      Redirect URIs
                      <span v-if="redirectUriCount" class="field-count">{{ redirectUriCount }}</span>
                    </span>
                    <textarea
                      v-model="newClientRedirectUri"
                      rows="3"
                      spellcheck="false"
                      placeholder="https://app.example.com/oidc/callback"
                      required
                    ></textarea>
                    <span class="field-hint">One URI per line. Must exactly match the callback used by the app.</span>
                  </label>

                  <div class="modal-actions">
                    <button class="secondary-btn" type="button" :disabled="isCreatingClient" @click="closeNewClientModal">
                      Cancel
                    </button>
                    <button
                      class="primary-btn"
                      type="submit"
                      :disabled="isCreatingClient || !newClientName.trim() || !newClientServiceUrl.trim() || !redirectUriCount"
                    >
                      <span v-if="isCreatingClient" class="btn-spinner" aria-hidden="true"></span>
                      {{ isCreatingClient ? 'Creating…' : 'Create & generate keys' }}
                    </button>
                  </div>
                </form>
              </div>
            </div>
          </Transition>
        </Teleport>
      </section>

      <section v-else class="workspace-content" aria-label="Database table preview">
        <DatabaseModelView
          :model-key="selectedModelKey"
          :model-label="selectedModelLabel"
          :pk-name="tablePkName"
          :create-allowed="tableCreateAllowed"
          :can-edit="formFields.length > 0"
          :columns="tableColumns"
          :rows="tableRows"
          :total-count="tableTotalCount"
          :loading="isTableLoading"
          :table-error="tableError"
          :action-error="databaseActionError"
          :deleting-row-key="deletingRowKey"
          :active-row-key="rowEditorOpen ? editingRowKey : ''"
          @create="openCreateDatabaseRow"
          @view="openViewDatabaseRow"
          @edit="openEditDatabaseRow"
          @delete="requestDeleteDatabaseRow"
          @refresh="fetchDatabaseTable(selectedModelKey); fetchDatabaseModels()"
        />

        <DatabaseRecordDrawer
          :open="rowEditorOpen"
          :mode="rowEditorMode"
          :model-label="selectedModelLabel || selectedModelKey"
          :pk-name="tablePkName"
          :row-key="editingRowKey"
          :row="activeRow"
          :columns="tableColumns"
          :form-fields="formFields"
          :values="rowEditorValues"
          :error="rowEditorError"
          :saving="rowEditorSaving"
          :can-edit="formFields.length > 0"
          @close="closeRowEditor"
          @switch-to-edit="switchToEditFromView"
          @switch-to-view="switchToViewFromEdit"
          @save="saveDatabaseRow"
          @delete="activeRow && requestDeleteDatabaseRow(activeRow)"
          @update:value="updateRowEditorFieldValue"
        />

        <ConfirmDeleteModal
          :open="pendingDeleteRow !== null"
          :model-label="selectedModelLabel || selectedModelKey"
          :record-key="pendingDeleteRow ? String(pendingDeleteRow[tablePkName] ?? '') : ''"
          :deleting="Boolean(deletingRowKey)"
          @cancel="cancelDeleteDatabaseRow"
          @confirm="confirmDeleteDatabaseRow"
        />
      </section>
    </main>
  </div>
</template>

<style scoped>
.admin-shell {
  display: flex;
  min-height: 100vh;
  background: #f7f8fb;
  color: var(--color-ink);
}

.sidebar {
  position: fixed;
  inset: 0 auto 0 0;
  z-index: 40;
  overflow-y: auto;
  overscroll-behavior: contain;
  display: flex;
  width: 248px;
  flex-direction: column;
  padding: 24px 16px 16px;
  border-right: 1px solid #e9ebf2;
  background: #fff;
}

.brand {
  display: inline-flex;
  width: fit-content;
  align-items: center;
  gap: 10px;
  margin: 1px 0 22px 8px;
  color: var(--color-ink);
  font-size: 18px;
  font-weight: 750;
  letter-spacing: -0.5px;
  text-decoration: none;
}

.brand-mark {
  display: grid;
  width: 20px;
  height: 20px;
  grid-template-columns: repeat(2, 1fr);
  gap: 2px;
}

.brand-mark span {
  background: var(--color-primary);
}

.brand-mark span:nth-child(2),
.brand-mark span:nth-child(3) {
  opacity: 0.68;
}

.brand-suffix {
  color: var(--color-muted);
  font-size: 14px;
  font-weight: 500;
  letter-spacing: 0;
}

.sidebar-section-label {
  margin: 0 10px 10px;
  color: #8a93a6;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 1.15px;
}

.sidebar-section-label--spaced {
  margin-top: 22px;
}

.navigation {
  display: grid;
  gap: 4px;
}

.nav-btn {
  width: 100%;
  border: 0;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.nav-label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nav-count {
  padding: 2px 7px;
  border-radius: 10px;
  background: #f0f2f7;
  color: #6b768c;
  font-size: 11px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.nav-link[aria-current='page'] .nav-count {
  background: #e0e3ff;
  color: var(--color-primary-dark);
}

.sidebar-content {
  display: contents;
}

.mobile-nav-toggle,
.mobile-navigation-header {
  display: none;
}

.nav-link,
.sign-out {
  display: flex;
  min-height: 42px;
  align-items: center;
  gap: 12px;
  padding: 0 11px;
  border-radius: 6px;
  color: #59657b;
  font-size: 13px;
  font-weight: 550;
  text-decoration: none;
  transition:
    background 150ms ease,
    color 150ms ease;
}

.nav-link[aria-current='page'] {
  background: #f0f1ff;
  color: var(--color-primary-dark);
  font-weight: 650;
}

.nav-link svg,
.sign-out svg {
  width: 17px;
  height: 17px;
  flex: 0 0 auto;
  stroke: currentColor;
  stroke-linecap: round;
  stroke-linejoin: round;
  stroke-width: 1.5;
}

.sidebar-bottom {
  display: grid;
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px solid #eceef4;
}

.admin-profile {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 28px;
  padding: 14px 8px;
  border-top: 1px solid #eceef4;
}

.avatar {
  display: grid;
  width: 34px;
  height: 34px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 50%;
  background: #eeefff;
  color: var(--color-primary-dark);
  font-size: 12px;
  font-weight: 700;
}

.profile-copy {
  display: grid;
  gap: 3px;
}

.profile-name {
  color: #303b50;
  font-size: 11px;
  font-weight: 650;
}

.profile-role {
  color: #8993a5;
  font-size: 10px;
}

.sign-out {
  width: 100%;
  min-height: 40px;
  border: 0;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.nav-link:hover {
  background: #f5f6fa;
  color: var(--color-ink);
}

.sign-out:hover:not(:disabled) {
  background: #fdf0f0;
  color: #b42318;
}

.sign-out:active:not(:disabled) {
  background: #fbe3e3;
}

.sign-out:disabled {
  cursor: progress;
  opacity: 0.6;
}

.sign-out svg {
  transition: transform 150ms ease;
}

.sign-out:hover:not(:disabled) svg {
  transform: translateX(2px);
}

@media (prefers-reduced-motion: reduce) {
  .sign-out svg {
    transition: none;
  }

  .sign-out:hover:not(:disabled) svg {
    transform: none;
  }
}

.nav-link[aria-current='page']:hover {
  background: #e8eaff;
  color: var(--color-primary-dark);
}

.brand:focus-visible,
.nav-link:focus-visible,
.sign-out:focus-visible,
.mobile-nav-toggle:focus-visible,
.mobile-nav-close:focus-visible {
  outline: 2px solid var(--color-primary);
  outline-offset: 2px;
}

.workspace {
  display: flex;
  min-width: 0;
  min-height: 100vh;
  flex: 1;
  flex-direction: column;
  margin-left: 248px;
}

.workspace-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 120px;
  padding: 28px 36px 22px;
  border-bottom: 1px solid #e9ebf2;
  background: #fff;
}

.primary-btn {
  padding: 10px 18px;
  border: 0;
  border-radius: 6px;
  background: var(--color-primary);
  color: #fff;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 150ms ease;
}

.primary-btn:hover {
  opacity: 0.9;
}

.secondary-btn {
  padding: 10px 18px;
  border: 1px solid #dfe3ed;
  border-radius: 6px;
  background: #fff;
  color: #59657b;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
  margin-bottom: 24px;
}

.stat-card {
  padding: 20px;
  border-radius: 8px;
  background: #fff;
  border: 1px solid #e9ebf2;
  display: grid;
  gap: 6px;
}

.stat-label {
  color: #8993a5;
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
}

.stat-value {
  color: var(--color-ink);
  font-size: 24px;
  font-weight: 700;
}

.content-card {
  border-radius: 8px;
  background: #fff;
  border: 1px solid #e9ebf2;
  overflow: hidden;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20px 24px;
  border-bottom: 1px solid #e9ebf2;
}

.card-header--wrap {
  flex-wrap: wrap;
  gap: 12px;
}

.table-title-group {
  display: flex;
  align-items: center;
  gap: 10px;
}

.row-count-pill {
  padding: 3px 9px;
  border-radius: 12px;
  background: #f0f1ff;
  color: var(--color-primary-dark);
  font-size: 11px;
  font-weight: 650;
}

.table-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
}

.table-toolbar .primary-btn {
  padding: 8px 12px;
  white-space: nowrap;
}

.database-error {
  margin: 16px 24px 0;
}

.table-search-input {
  width: 220px;
  max-width: 100%;
  padding: 7px 11px;
  border: 1px solid #dfe3ed;
  border-radius: 6px;
  font-size: 12px;
  color: var(--color-ink);
  outline: none;
}

.table-search-input:focus {
  border-color: var(--color-primary);
}

.table-scroll {
  width: 100%;
  overflow-x: auto;
}

.cell-value {
  display: inline-block;
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  vertical-align: bottom;
}

.error-text {
  color: #b91c1c;
}

.card-header h2 {
  margin: 0;
  font-size: 16px;
  font-weight: 650;
}

.card-title-group {
  display: flex;
  align-items: center;
  gap: 10px;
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

.refresh-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 36px;
  padding: 0 14px;
  border: 1px solid #dfe3ed;
  border-radius: 7px;
  background: #fff;
  color: #59657b;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: background 150ms ease, color 150ms ease;
}

.refresh-btn:hover:not(:disabled) {
  background: #f0f1ff;
  color: var(--color-primary-dark);
}

.refresh-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.refresh-btn svg {
  width: 14px;
  height: 14px;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.clients-card {
  border-radius: 10px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
}

.clients-card .card-header {
  padding: 18px 24px;
}

.clients-skeleton {
  display: grid;
  gap: 12px;
  padding: 20px 24px;
}

.skeleton-row {
  display: grid;
  grid-template-columns: 1fr 1.4fr 1.4fr 80px;
  gap: 16px;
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
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}

@media (prefers-reduced-motion: reduce) {
  .skeleton-cell { animation: none; }
}

.clients-empty {
  display: grid;
  justify-items: center;
  gap: 8px;
  padding: 48px 24px;
  text-align: center;
}

.clients-empty-icon {
  display: grid;
  width: 44px;
  height: 44px;
  place-items: center;
  margin-bottom: 4px;
  border-radius: 10px;
  background: #f4f5fa;
  color: #8993a5;
}

.clients-empty-icon svg {
  width: 22px;
  height: 22px;
  stroke: currentColor;
  stroke-width: 1.6;
}

.clients-empty-title {
  margin: 0;
  color: var(--color-ink);
  font-size: 14px;
  font-weight: 650;
}

.clients-empty-desc {
  max-width: 360px;
  margin: 0 0 8px;
  color: #78839a;
  font-size: 13px;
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

.table-scroll {
  width: 100%;
  overflow-x: auto;
}

.clients-table {
  width: 100%;
  border-collapse: separate;
  border-spacing: 0;
  font-size: 13px;
  text-align: left;
}

.clients-table thead th {
  padding: 10px 18px;
  background: #fafbfe;
  border-bottom: 1px solid #e9ebf2;
  color: #6b768c;
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  white-space: nowrap;
}

.clients-table tbody td {
  padding: 12px 18px;
  border-bottom: 1px solid #f1f3f8;
  color: #303b50;
  vertical-align: middle;
  white-space: nowrap;
}

.clients-table tbody tr:last-child td {
  border-bottom: 0;
}

.client-row td {
  transition: background 120ms ease;
}

.client-row:hover td {
  background: #f8f9fd;
}

.cell-name {
  color: var(--color-ink);
  font-weight: 600;
}

.cell-value {
  display: inline-block;
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
  vertical-align: middle;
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
  padding: 3px 7px;
  border-radius: 5px;
  background: #f4f5f9;
  color: #1e293b;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 11px;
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
  transition: opacity 120ms ease, background 120ms ease;
}

.client-row:hover .inline-copy-btn,
.inline-copy-btn:focus-visible {
  opacity: 1;
}

@media (hover: none) {
  .inline-copy-btn { opacity: 1; }
}

.inline-copy-btn:hover {
  background: #f0f1ff;
  color: var(--color-primary-dark);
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

.bool-pill--true { background: #ecfdf5; color: #059669; }
.bool-pill--true .bool-dot { background: #10b981; }
.bool-pill--false { background: #f4f5f9; color: #64748b; }
.bool-pill--false .bool-dot { background: #94a3b8; }
.bool-pill--warn { background: #fffbeb; color: #b45309; }
.bool-pill--warn .bool-dot { background: #f59e0b; }

.refresh-btn:focus-visible,
.empty-action-btn:focus-visible,
.inline-copy-btn:focus-visible,
.link:focus-visible {
  outline: 2px solid var(--color-primary);
  outline-offset: 2px;
}

.row-actions-heading {
  min-width: 150px;
}

.row-actions {
  white-space: nowrap;
}

.row-actions .row-action-btn + .row-action-btn {
  margin-left: 8px;
}

.row-action-btn {
  padding: 5px 8px;
  border: 1px solid #dfe3ed;
  border-radius: 4px;
  background: #fff;
  color: #59657b;
  font-size: 11px;
  cursor: pointer;
}

.row-action-btn:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.row-action-btn--danger {
  color: #b91c1c;
}

.link {
  color: var(--color-primary);
  text-decoration: none;
}

.link:hover {
  text-decoration: underline;
}

/* Modal */
.modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(15, 23, 42, 0.45);
  backdrop-filter: blur(2px);
}

.modal-card {
  width: 100%;
  max-width: 520px;
  max-height: calc(100vh - 32px);
  overflow-y: auto;
  border: 1px solid #e9ebf2;
  border-radius: 12px;
  background: #fff;
  box-shadow: 0 24px 48px -12px rgba(15, 23, 42, 0.25);
  color: var(--color-ink);
}

.modal-header {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 22px 24px 18px;
  border-bottom: 1px solid #eef0f5;
}

.modal-icon {
  display: grid;
  width: 40px;
  height: 40px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 10px;
  background: #f0f1ff;
  color: var(--color-primary-dark);
}

.modal-icon--success {
  background: #ecfdf5;
  color: #059669;
}

.modal-icon svg {
  width: 20px;
  height: 20px;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.modal-heading {
  flex: 1;
  min-width: 0;
}

.modal-heading h3 {
  margin: 0 0 4px;
  font-size: 16px;
  font-weight: 650;
}

.modal-heading p {
  margin: 0;
  color: #6b768c;
  font-size: 13px;
  line-height: 1.45;
}

.close-btn {
  display: grid;
  width: 36px;
  height: 36px;
  flex: 0 0 auto;
  place-items: center;
  margin: -6px -8px 0 0;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: #8993a5;
  cursor: pointer;
  transition: background 150ms ease, color 150ms ease;
}

.close-btn:hover:not(:disabled) {
  background: #f4f5fa;
  color: var(--color-ink);
}

.close-btn svg {
  width: 18px;
  height: 18px;
  stroke: currentColor;
  stroke-width: 1.6;
  stroke-linecap: round;
}

.modal-body {
  display: grid;
  gap: 18px;
  padding: 20px 24px 22px;
}

.modal-field {
  display: grid;
  gap: 6px;
}

.field-label {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: #36425a;
  font-size: 13px;
  font-weight: 600;
}

.field-count {
  padding: 1px 7px;
  border-radius: 999px;
  background: #f0f1ff;
  color: var(--color-primary-dark);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

.field-hint {
  color: #78839a;
  font-size: 12px;
  line-height: 1.4;
}

.modal-field input,
.modal-field textarea {
  width: 100%;
  min-height: 40px;
  padding: 9px 12px;
  border: 1px solid #dfe3ed;
  border-radius: 7px;
  background: #f9fafc;
  color: var(--color-ink);
  font: inherit;
  font-size: 14px;
  transition: border-color 150ms ease, background 150ms ease, box-shadow 150ms ease;
}

.modal-field textarea {
  min-height: 88px;
  resize: vertical;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 13px;
  line-height: 1.5;
}

.modal-field input::placeholder,
.modal-field textarea::placeholder {
  color: #a3acc0;
}

.modal-field input:focus,
.modal-field textarea:focus {
  outline: none;
  border-color: var(--color-primary);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(90, 98, 232, 0.12);
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin: 4px -24px -22px;
  padding: 16px 24px;
  border-top: 1px solid #eef0f5;
  background: #fafbfe;
}

.modal-actions .primary-btn,
.modal-actions .secondary-btn {
  display: inline-flex;
  min-height: 40px;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.modal-actions .primary-btn:disabled,
.modal-actions .secondary-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.btn-spinner {
  width: 14px;
  height: 14px;
  border: 2px solid rgba(255, 255, 255, 0.4);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 700ms linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.error-banner {
  padding: 10px 14px;
  border: 1px solid #fecaca;
  border-radius: 7px;
  background: #fef2f2;
  color: #b91c1c;
  font-size: 13px;
}

.credential {
  display: grid;
  gap: 6px;
}

.credential-label {
  color: #6b768c;
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.credential-value {
  display: block;
  padding: 10px 12px;
  border: 1px solid #e5e8f0;
  border-radius: 7px;
  background: #f8fafc;
  color: #1e293b;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 12.5px;
  word-break: break-all;
}

.secret-row {
  display: flex;
  align-items: stretch;
  gap: 8px;
}

.credential-value--secret {
  flex: 1;
  min-width: 0;
}

.copy-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0 14px;
  border: 1px solid #dfe3ed;
  border-radius: 7px;
  background: #fff;
  color: #59657b;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: background 150ms ease, color 150ms ease;
}

.copy-btn:hover {
  background: #f0f1ff;
  color: var(--color-primary-dark);
}

.copy-btn svg {
  width: 15px;
  height: 15px;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.secret-warning {
  display: flex;
  gap: 10px;
  padding: 12px 14px;
  border: 1px solid #fde68a;
  border-radius: 8px;
  background: #fffbeb;
  color: #92400e;
}

.secret-warning svg {
  width: 18px;
  height: 18px;
  flex: 0 0 auto;
  margin-top: 1px;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.secret-warning p {
  margin: 0;
  font-size: 13px;
  line-height: 1.45;
}

.close-btn:focus-visible,
.copy-btn:focus-visible,
.modal-actions button:focus-visible {
  outline: 2px solid var(--color-primary);
  outline-offset: 2px;
}

.client-modal-enter-active,
.client-modal-leave-active {
  transition: opacity 180ms ease;
}

.client-modal-enter-active .modal-card,
.client-modal-leave-active .modal-card {
  transition: transform 200ms ease, opacity 180ms ease;
}

.client-modal-enter-from,
.client-modal-leave-to {
  opacity: 0;
}

.client-modal-enter-from .modal-card,
.client-modal-leave-to .modal-card {
  transform: translateY(8px) scale(0.98);
  opacity: 0;
}

@media (max-width: 560px) {
  .modal-backdrop {
    align-items: flex-end;
    padding: 0;
  }

  .modal-card {
    max-width: none;
    max-height: 92vh;
    border-radius: 14px 14px 0 0;
    padding-bottom: env(safe-area-inset-bottom);
  }

  .modal-actions {
    flex-direction: column-reverse;
  }

  .modal-actions button {
    width: 100%;
    min-height: 44px;
  }

  .secret-row {
    flex-direction: column;
  }

  .copy-btn {
    min-height: 44px;
    justify-content: center;
  }

  .client-modal-enter-from .modal-card,
  .client-modal-leave-to .modal-card {
    transform: translateY(24px);
  }
}

@media (prefers-reduced-motion: reduce) {
  .client-modal-enter-active,
  .client-modal-leave-active,
  .client-modal-enter-active .modal-card,
  .client-modal-leave-active .modal-card {
    transition: none;
  }

  .btn-spinner {
    animation-duration: 2s;
  }
}

.breadcrumb {
  margin: 0 0 12px;
  color: #8993a5;
  font-size: 11px;
}

.breadcrumb span {
  padding: 0 6px;
  color: #c1c6d1;
}

h1 {
  margin: 0;
  color: var(--color-ink);
  font-size: 23px;
  font-weight: 650;
  letter-spacing: -0.5px;
}

.workspace-content {
  flex: 1;
  padding: 32px 36px;
}

@media (max-width: 700px) {
  .admin-shell {
    flex-direction: column;
  }

  .sidebar {
    position: sticky;
    top: 0;
    z-index: 40;
    overflow: visible;
    display: flex;
    width: 100%;
    min-height: auto;
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
    padding: 15px 16px;
    border-right: 0;
    border-bottom: 1px solid #e9ebf2;
  }

  .brand {
    min-height: 38px;
    margin: 0 0 0 2px;
  }

  .mobile-nav-toggle {
    display: flex;
    width: 44px;
    height: 44px;
    align-items: center;
    justify-content: center;
    margin-left: auto;
    padding: 0;
    border: 1px solid #e9ebf2;
    border-radius: 6px;
    background: #fff;
    color: #59657b;
    cursor: pointer;
  }

  .mobile-nav-toggle svg {
    width: 17px;
    height: 17px;
    stroke: currentColor;
    stroke-linecap: round;
    stroke-width: 1.5;
  }

  .sidebar-content {
    position: fixed;
    inset: 0;
    z-index: 50;
    display: flex;
    flex-direction: column;
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: max(16px, env(safe-area-inset-top)) 20px max(16px, env(safe-area-inset-bottom));
    background: #fff;
    visibility: hidden;
    transform: translateX(100%);
    transition:
      transform 220ms ease,
      visibility 0s linear 220ms;
  }

  .sidebar-content.is-open {
    visibility: visible;
    transform: translateX(0);
    transition: transform 220ms ease;
  }

  .mobile-navigation-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex: 0 0 auto;
    padding-bottom: 14px;
    border-bottom: 1px solid #e9ebf2;
    color: var(--color-ink);
    font-size: 16px;
    font-weight: 650;
  }

  .mobile-nav-close {
    display: grid;
    width: 44px;
    height: 44px;
    place-items: center;
    border: 1px solid #e9ebf2;
    border-radius: 6px;
    background: #fff;
    color: #59657b;
    cursor: pointer;
  }

  .mobile-nav-close svg {
    width: 18px;
    height: 18px;
    stroke: currentColor;
    stroke-linecap: round;
    stroke-width: 1.5;
  }

  .admin-profile {
    margin: 0 0 28px;
    padding: 14px 8px;
  }

  .sidebar-section-label {
    display: block;
  }

  .navigation {
    display: grid;
    gap: 4px;
  }

  .nav-link,
  .sign-out {
    min-height: 46px;
    font-size: 15px;
  }

  .sidebar-section-label {
    font-size: 11px;
  }

  .sidebar-bottom {
    margin-top: auto;
  }

  .workspace {
    min-height: auto;
    margin-left: 0;
  }

  .workspace-header {
    min-height: 104px;
    padding: 22px 20px;
  }

  .workspace-content {
    min-height: 50vh;
    padding: 20px;
  }
}

@media (max-width: 700px) and (prefers-reduced-motion: reduce) {
  .sidebar-content,
  .sidebar-content.is-open {
    transition: none;
  }
}
</style>
