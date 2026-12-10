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
        <ol class="hierarchy">
          <li v-for="level in detail.hierarchy" :key="level.code">
            <span class="code">{{ level.code }}</span> {{ level.title }}
          </li>
        </ol>
      </nav>
      <p v-if="detail.description" class="description">{{ detail.description }}</p>
      <p v-else class="status">Ingen beskrivelse fra KL.</p>
    </template>
    <p v-else-if="subjects.errors[code]" class="error" role="alert">
      {{ subjects.errors[code] }}
    </p>
    <p v-else class="status">Henter beskrivelse…</p>
  </section>
</template>

<style scoped>
.details {
  margin-top: 1rem;
  padding: 0.75rem 1rem;
  border: 1px solid var(--color-border-subtle);
  border-radius: var(--radius);
}

.hierarchy {
  display: flex;
  flex-wrap: wrap;
  margin: 0 0 0.5rem;
  padding: 0;
  list-style: none;
  font-size: 0.9em;
}

.hierarchy li + li::before {
  content: '›';
  margin: 0 0.4rem;
  color: var(--color-text-faint);
}

.hierarchy li:last-child {
  font-weight: 600;
}

.code {
  font-variant-numeric: tabular-nums;
  color: var(--color-text-muted);
}

.description {
  margin: 0;
  white-space: pre-line; /* KL's guidance uses line breaks for paragraphs and lists */
}
</style>
