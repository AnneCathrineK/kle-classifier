<script setup lang="ts">
import type { Suggestion } from '../types/kle'
import SuggestionItem from './SuggestionItem.vue'

defineProps<{
  id: string
  suggestions: Suggestion[]
  activeIndex: number
}>()

const emit = defineEmits<{
  select: [index: number]
  activate: [index: number]
}>()
</script>

<template>
  <ul :id="id" role="listbox" class="list">
    <!-- mousedown.prevent keeps focus in the input, so it doesn't blur and close the list -->
    <SuggestionItem
      v-for="(suggestion, index) in suggestions"
      :id="`${id}-${index}`"
      :key="suggestion.code"
      :suggestion="suggestion"
      :active="index === activeIndex"
      @mousedown.prevent
      @mouseenter="emit('activate', index)"
      @click="emit('select', index)"
    />
  </ul>
</template>

<style scoped>
.list {
  margin: 0.25rem 0 0;
  padding: 0;
  list-style: none;
  border: 1px solid var(--color-border);
  border-radius: var(--radius);
  overflow: hidden;
}
</style>
