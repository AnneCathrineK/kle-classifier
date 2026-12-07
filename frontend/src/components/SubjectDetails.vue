<script setup lang="ts">
import { computed, watch } from 'vue'

import { useSubjectStore } from '../stores/subjects'

const props = defineProps<{ code: string }>()

const subjects = useSubjectStore()
const detail = computed(() => subjects.details[props.code])

watch(
  () => props.code,
  (code) => subjects.load(code),
  { immediate: true },
)
</script>

<template>
  <section class="details" aria-live="polite">
    <template v-if="detail">
      <nav aria-label="Placering i KLE">
        <ol class="breadcrumb">
          <li v-for="crumb in detail.breadcrumb" :key="crumb.code">
            <span class="code">{{ crumb.code }}</span> {{ crumb.title }}
          </li>
        </ol>
      </nav>
      <p v-if="detail.description" class="description">{{ detail.description }}</p>
      <p v-else class="muted">Ingen beskrivelse fra KL.</p>
    </template>
    <p v-else-if="subjects.errors[code]" class="error" role="alert">
      {{ subjects.errors[code] }}
    </p>
    <p v-else class="muted">Henter beskrivelse…</p>
  </section>
</template>

<style scoped>
.details {
  margin-top: 1rem;
  padding: 0.75rem 1rem;
  border: 1px solid #ddd;
  border-radius: 6px;
}

.breadcrumb {
  display: flex;
  flex-wrap: wrap;
  margin: 0 0 0.5rem;
  padding: 0;
  list-style: none;
  font-size: 0.9em;
}

.breadcrumb li + li::before {
  content: '›';
  margin: 0 0.4rem;
  color: #888;
}

.breadcrumb li:last-child {
  font-weight: 600;
}

.code {
  font-variant-numeric: tabular-nums;
  color: #555;
}

.description {
  margin: 0;
  white-space: pre-line; /* KL's guidance uses line breaks for paragraphs and lists */
}

.muted {
  margin: 0;
  color: #555;
}

.error {
  margin: 0;
  color: #b00020;
}
</style>
