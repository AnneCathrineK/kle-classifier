<script setup lang="ts">
import { computed } from 'vue'

import { useClassificationStore } from '../stores/classification'
import type { Recommendation } from '../types/kle'
import ActionLabel from './ActionLabel.vue'

const props = withDefaults(
  defineProps<{
    result: Recommendation | null
    loading?: boolean
    error?: string | null
    loadingText?: string
  }>(),
  {
    loading: false,
    error: null,
    loadingText: 'Søger…',
  },
)

const classification = useClassificationStore()
const rows = computed(() => (props.result ? [props.result, ...props.result.alternatives] : []))
const isLow = computed(() => props.result?.confidence === 'low')
</script>

<template>
  <section class="card" :class="{ low: isLow }" aria-live="polite">
    <p v-if="loading" class="status" role="status">{{ loadingText }}</p>
    <p v-else-if="error" class="error" role="alert">{{ error }}</p>

    <template v-else-if="result">
      <!-- Real buttons, so the rows also work with the keyboard. -->
      <button
        v-for="row in rows"
        :key="row.code"
        type="button"
        class="row"
        :class="{ selected: row.code === classification.selected?.code }"
        :aria-pressed="row.code === classification.selected?.code"
        data-keep-selection
        @click="classification.select(row)"
        @mouseenter="classification.preview(row)"
        @mouseleave="classification.preview(null)"
        @focus="classification.preview(row)"
        @blur="classification.preview(null)"
      >
        <strong>{{ row.code }}</strong> {{ row.title }}
        <span v-if="row === result && result.action" class="action-line">
          <ActionLabel :code="result.action" :title="result.action_title" />
        </span>
      </button>
    </template>
  </section>
</template>

<style scoped>
.card {
  margin-top: 1rem;
  padding: 0.75rem 1rem;
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
}

.card.low {
  border-color: var(--color-warning-border);
  background: var(--color-warning-bg);
}

.row {
  display: block;
  width: 100%;
  padding: 0.4rem 0.5rem;
  border: 0;
  border-radius: var(--radius);
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.row:hover,
.row:focus-visible,
.row.selected {
  background: var(--color-highlight);
}

.row.selected {
  box-shadow: inset 3px 0 var(--color-selected);
}

.action-line {
  display: block; /* a div isn't allowed inside a button */
  margin-top: 0.25rem;
}
</style>
