<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'

const props = defineProps<{
  open: boolean
  modelLabel: string
  recordKey: string
  deleting: boolean
}>()

const emit = defineEmits<{
  cancel: []
  confirm: []
}>()

function handleKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && props.open && !props.deleting) {
    emit('cancel')
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="confirm-backdrop"
      @click.self="!deleting && emit('cancel')"
    >
      <div
        class="confirm-dialog"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="confirm-delete-title"
        aria-describedby="confirm-delete-desc"
      >
        <div class="confirm-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none">
            <path d="M12 9v4m0 4h.01" />
            <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" />
          </svg>
        </div>

        <div class="confirm-copy">
          <h3 id="confirm-delete-title">Delete {{ modelLabel }} record?</h3>
          <p id="confirm-delete-desc">
            You are about to permanently delete
            <code v-if="recordKey" class="confirm-pk">{{ recordKey }}</code>
            <span v-else>this record</span>. This action cannot be undone.
          </p>
        </div>

        <div class="confirm-actions">
          <button
            class="confirm-btn confirm-btn--cancel"
            type="button"
            :disabled="deleting"
            @click="emit('cancel')"
          >
            Cancel
          </button>
          <button
            class="confirm-btn confirm-btn--danger"
            type="button"
            :disabled="deleting"
            @click="emit('confirm')"
          >
            {{ deleting ? 'Deleting…' : 'Delete record' }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.confirm-backdrop {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(15, 23, 42, 0.42);
  backdrop-filter: blur(2px);
}

.confirm-dialog {
  width: 100%;
  max-width: 420px;
  padding: 24px;
  border: 1px solid #e5e8f0;
  border-radius: 10px;
  background: #fff;
  box-shadow: 0 18px 40px rgba(15, 23, 42, 0.16);
  display: grid;
  gap: 16px;
}

.confirm-icon {
  display: grid;
  width: 40px;
  height: 40px;
  place-items: center;
  border-radius: 10px;
  background: #fef2f2;
  color: #dc2626;
}

.confirm-icon svg {
  width: 22px;
  height: 22px;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.confirm-copy {
  display: grid;
  gap: 6px;
}

.confirm-copy h3 {
  margin: 0;
  font-size: 16px;
  font-weight: 650;
  color: var(--color-ink);
}

.confirm-copy p {
  margin: 0;
  font-size: 13px;
  line-height: 1.5;
  color: #59657b;
}

.confirm-pk {
  padding: 2px 6px;
  border-radius: 4px;
  background: #f4f5f9;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 12px;
  color: var(--color-ink);
  word-break: break-all;
}

.confirm-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 4px;
}

.confirm-btn {
  min-height: 36px;
  padding: 8px 15px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: background 150ms ease, opacity 150ms ease;
}

.confirm-btn--cancel {
  border: 1px solid #dfe3ed;
  background: #fff;
  color: #475569;
}

.confirm-btn--cancel:hover:not(:disabled) {
  background: #f8fafc;
}

.confirm-btn--danger {
  border: 0;
  background: #dc2626;
  color: #fff;
}

.confirm-btn--danger:hover:not(:disabled) {
  background: #b91c1c;
}

.confirm-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.confirm-btn:focus-visible {
  outline: 2px solid var(--color-primary);
  outline-offset: 2px;
}
</style>
