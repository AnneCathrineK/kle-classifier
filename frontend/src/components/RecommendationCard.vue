<script setup lang="ts">
import { computed } from 'vue'

import { useClassificationStore } from '../stores/classification'
import type { Recommendation } from '../types/kle'

const CONFIDENCE_LABELS = {
  high: 'Høj sikkerhed',
  medium: 'Middel sikkerhed',
  low: 'Lav sikkerhed',
}

const props = withDefaults(
  defineProps<{
    result: Recommendation | null
    loading?: boolean
    error?: string | null
    heading?: string
    loadingText?: string
  }>(),
  {
    loading: false,
    error: null,
    heading: 'Anbefalet KLE-emne',
    loadingText: 'Finder det bedste forslag…',
  },
)

const classification = useClassificationStore()
const isLow = computed(() => props.result?.confidence === 'low')
</script>

<template>
  <section class="card" :class="{ low: isLow }" aria-live="polite">
    <p v-if="loading" class="status" role="status">{{ loadingText }}</p>
    <p v-else-if="error" class="error" role="alert">{{ error }}</p>

    <template v-else-if="result">
      <header>
        <h2>{{ heading }}</h2>
        <span v-if="result.confidence" class="confidence">{{
          CONFIDENCE_LABELS[result.confidence]
        }}</span>
      </header>

      <p v-if="isLow" class="warning" role="note">
        <template v-if="result.source === 'search'">
          Sprogmodellen gav ikke et svar, så dette er bare det bedste søgeresultat.
        </template>
        <template v-else>Forslaget er usikkert.</template>
        Kontrollér koden, eller vælg et af alternativerne.
      </p>

      <div class="choice">
        <div>
          <strong>{{ result.code }}</strong> {{ result.title }}
          <span v-if="result.action" class="action">Handlingsfacet {{ result.action }}</span>
        </div>
        <button type="button" @click="classification.select(result)">Vælg</button>
      </div>
      <p v-if="result.source !== 'search'" class="reason">{{ result.reason }}</p>

      <template v-if="result.alternatives.length">
        <h3>Alternativer</h3>
        <ul class="alternatives">
          <li v-for="alt in result.alternatives" :key="alt.code">
            <span
              ><strong>{{ alt.code }}</strong> {{ alt.title }}</span
            >
            <button type="button" @click="classification.select(alt)">Vælg</button>
          </li>
        </ul>
      </template>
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

header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 1rem;
}

h2 {
  margin: 0;
  font-size: 1rem;
}

h3 {
  margin: 1rem 0 0.25rem;
  font-size: 0.9rem;
  color: var(--color-text-muted);
}

.confidence {
  font-size: 0.85rem;
  color: var(--color-text-muted);
}

.warning {
  margin: 0.5rem 0;
  color: var(--color-warning-text);
}

.choice,
.alternatives li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.choice {
  margin-top: 0.5rem;
}

.action {
  display: block;
  font-size: 0.85rem;
  color: var(--color-text-muted);
}

.reason {
  margin: 0.5rem 0 0;
}

.alternatives {
  margin: 0;
  padding: 0;
  list-style: none;
}

.alternatives li {
  padding: 0.25rem 0;
}
</style>
