<script setup lang="ts">
import { useTemplateRef } from 'vue'

import { useDocumentStore } from '../stores/document'

const emit = defineEmits<{ upload: [file: File] }>()

const store = useDocumentStore()
const fileInput = useTemplateRef<HTMLInputElement>('fileInput')

function onChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  emit('upload', file)
  input.value = '' // so choosing the same file again uploads it again
}
</script>

<template>
  <div class="upload">
    eller
    <button type="button" :disabled="store.loading" @click="fileInput?.click()">
      Upload dokument
    </button>
    (PDF, DOCX eller TXT)
    <!-- Hidden and opened by the button above. The browser's own version would always say
       "No file chosen", because onChange empties the input after each upload. -->
    <input ref="fileInput" type="file" accept=".pdf,.docx,.txt" hidden @change="onChange" />
    <p v-if="store.filename" class="filename">
      Dokument: <strong>{{ store.filename }}</strong>
      <template v-if="store.truncated"> – kun starten af dokumentet blev læst</template>
    </p>
  </div>
</template>

<style scoped>
.upload {
  margin-top: 0.25rem;
  font-size: 0.9rem;
  color: var(--color-text-muted);
}

button {
  margin: 0 0.25rem;
  padding: 0.3rem 0.6rem;
}

.filename {
  margin: 0.5rem 0 0;
}
</style>
