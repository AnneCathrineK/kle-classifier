<script setup lang="ts">
import type { SuggestionRow } from '../types/kle'
import SuggestionItem from './SuggestionItem.vue'

defineProps<{
  id: string
  suggestions: SuggestionRow[]
  activeIndex: number
  selectedCode?: string
}>()

const emit = defineEmits<{
  select: [index: number]
  activate: [index: number]
  deactivate: []
}>()
</script>

<template>
  <ul :id="id" role="listbox" class="list" @mouseleave="emit('deactivate')">
    <!-- mousedown.prevent keeps focus in the input, so the arrow keys still work after a click -->
    <SuggestionItem
      v-for="(suggestion, index) in suggestions"
      :id="`${id}-${index}`"
      :key="suggestion.code"
      :suggestion="suggestion"
      :active="index === activeIndex"
      :selected="suggestion.code === selectedCode"
      data-keep-selection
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
