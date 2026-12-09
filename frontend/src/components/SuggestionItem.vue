<script setup lang="ts">
import type { Suggestion } from '../types/kle'

defineProps<{
  suggestion: Suggestion
  active: boolean
}>()
</script>

<template>
  <li role="option" :aria-selected="active" class="item" :class="{ active }">
    <span class="code">{{ suggestion.code }}</span>
    <span class="title">{{ suggestion.title }}</span>
    <span class="path">{{ suggestion.main_group }} › {{ suggestion.group }}</span>
  </li>
</template>

<style scoped>
.item {
  display: grid;
  grid-template-columns: 6.5rem 1fr;
  gap: 0.1rem 0.75rem;
  padding: 0.5rem 0.75rem;
  cursor: pointer;
}

.item.active {
  background: var(--color-highlight);
}

.code {
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

.path {
  grid-column: 2;
  font-size: 0.85em;
  color: var(--color-text-muted);
}
</style>
