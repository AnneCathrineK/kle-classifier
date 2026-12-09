<script setup lang="ts">
import { useId } from 'vue'

import { useDocumentStore } from '../stores/document'

const store = useDocumentStore()
const inputId = `document-${useId()}`

function onChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  store.upload(file)
  input.value = '' // so choosing the same file again uploads it again
}
</script>

<template>
  <div class="upload">
    <label :for="inputId">Eller upload et dokument (PDF, DOCX eller TXT)</label>
    <input
      :id="inputId"
      type="file"
      accept=".pdf,.docx,.txt"
      :disabled="store.loading"
      @change="onChange"
    />
    <p v-if="store.filename && !store.loading && !store.error" class="status">
      Dokument: {{ store.filename }}
    </p>
  </div>
</template>

<style scoped>
.upload {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin-top: 1.5rem;
}

.status {
  margin: 0;
  color: #555;
}
</style>
