<script setup lang="ts">
import { computed, onBeforeUnmount, ref, useId, watch } from 'vue'

import { useClassificationStore } from '../stores/classification'
import { useRecommendationStore } from '../stores/recommendation'
import type { Suggestion } from '../types/kle'
import SuggestionList from './SuggestionList.vue'

const DEBOUNCE_MS = 300
const MIN_CHARS = 3

const emit = defineEmits<{ select: [suggestion: Suggestion] }>()

const store = useClassificationStore()
const recommendation = useRecommendationStore()
const listId = `suggestions-${useId()}`
const text = ref('')
const open = ref(false)
const activeIndex = ref(-1)
let timer: ReturnType<typeof setTimeout> | undefined

const canRecommend = computed(() => text.value.trim().length >= MIN_CHARS)
const showList = computed(() => open.value && store.suggestions.length > 0)
const showEmpty = computed(
  () =>
    open.value &&
    !store.loading &&
    !store.error &&
    store.searchedText !== null &&
    store.suggestions.length === 0,
)

// New results invalidate the highlighted row.
watch(
  () => store.suggestions,
  () => (activeIndex.value = -1),
)

// Share the highlighted suggestion, so its details can be shown next to the field.
watch(activeIndex, (index) => store.preview(store.suggestions[index] ?? null))

function onInput() {
  clearTimeout(timer)
  recommendation.clear() // the old recommendation was for another text
  activeIndex.value = -1
  const query = text.value.trim()
  if (query.length < MIN_CHARS) {
    store.clear()
    open.value = false
    return
  }
  open.value = true
  timer = setTimeout(() => store.fetchSuggestions(query), DEBOUNCE_MS)
}

function onKeydown(event: KeyboardEvent) {
  const count = store.suggestions.length
  switch (event.key) {
    case 'ArrowDown':
    case 'ArrowUp':
      if (count === 0) return
      event.preventDefault()
      open.value = true
      activeIndex.value =
        event.key === 'ArrowDown'
          ? (activeIndex.value + 1) % count
          : (activeIndex.value - 1 + count) % count
      break
    case 'Enter':
      if (showList.value && activeIndex.value >= 0) {
        event.preventDefault()
        choose(activeIndex.value)
      } else if (canRecommend.value) {
        event.preventDefault()
        recommend()
      }
      break
    case 'Escape':
      if (open.value) {
        event.preventDefault()
        close()
      }
      break
  }
}

function choose(index: number) {
  const suggestion = store.suggestions[index]
  if (!suggestion) return
  store.select(suggestion)
  emit('select', suggestion)
  close()
}

function recommend() {
  clearTimeout(timer)
  close()
  recommendation.recommend(text.value.trim())
}

function close() {
  open.value = false
  activeIndex.value = -1
}

function onFocus() {
  open.value = text.value.trim().length >= MIN_CHARS
}

onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <div class="field">
    <label :for="`${listId}-input`">Beskriv sagen</label>
    <div class="row">
      <input
        :id="`${listId}-input`"
        v-model="text"
        type="text"
        role="combobox"
        autocomplete="off"
        aria-autocomplete="list"
        :aria-expanded="showList"
        :aria-controls="listId"
        :aria-activedescendant="activeIndex >= 0 ? `${listId}-${activeIndex}` : undefined"
        placeholder="Fx ansøgning om byggetilladelse til carport"
        @input="onInput"
        @keydown="onKeydown"
        @focus="onFocus"
        @blur="close"
      />
      <button type="button" :disabled="!canRecommend" @click="recommend">Foreslå</button>
    </div>

    <p v-if="store.loading" class="status" role="status">Søger…</p>
    <p v-else-if="store.error && open" class="error" role="alert">{{ store.error }}</p>
    <p v-else-if="showEmpty" class="status">Ingen forslag</p>

    <SuggestionList
      v-if="showList"
      :id="listId"
      :suggestions="store.suggestions"
      :active-index="activeIndex"
      @activate="activeIndex = $event"
      @select="choose"
    />
  </div>
</template>

<style scoped>
.field {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  max-width: 40rem;
}

.row {
  display: flex;
  gap: 0.5rem;
}

input {
  flex: 1;
  padding: 0.5rem 0.75rem;
  font-size: 1rem;
}

.status {
  margin: 0;
  color: #555;
}

.error {
  margin: 0;
  color: #b00020;
}
</style>
