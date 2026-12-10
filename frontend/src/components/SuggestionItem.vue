<script setup lang="ts">
import type { SuggestionRow } from '../types/kle'
import ActionLabel from './ActionLabel.vue'

defineProps<{
  suggestion: SuggestionRow
  active: boolean // highlighted by mouse or arrow keys
  selected: boolean // clicked; its details stay on screen
}>()
</script>

<template>
  <li
    role="option"
    :aria-selected="active"
    class="item"
    :class="{ active, selected, low: suggestion.confidence === 'low' }"
  >
    <span class="code">{{ suggestion.code }}</span>
    <span class="title">{{ suggestion.title }}</span>
    <ActionLabel
      v-if="suggestion.action"
      class="action-line"
      :code="suggestion.action"
      :title="suggestion.action_title"
    />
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

.item.low {
  background: var(--color-warning-bg);
}

.item.active,
.item.selected {
  background: var(--color-highlight);
}

.item.selected {
  box-shadow: inset 3px 0 var(--color-selected);
}

.code {
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

.action-line {
  grid-column: 2;
  justify-self: start; /* as wide as its text */
  margin: 0.15rem 0;
}

.path {
  grid-column: 2;
  font-size: 0.85em;
  color: var(--color-text-muted);
}
</style>
