<script setup lang="ts">
import { computed, onBeforeUnmount, ref, useId, watch } from 'vue'

import { useClassificationStore } from '../stores/classification'
import { useDocumentStore } from '../stores/document'
import { useRecommendationStore } from '../stores/recommendation'
import type { SuggestionRow } from '../types/kle'
import ActionLabel from './ActionLabel.vue'
import DocumentUpload from './DocumentUpload.vue'
import SuggestionList from './SuggestionList.vue'

const SEARCH_DELAY_MS = 300
const RECOMMEND_DELAY_MS = 5000 // each call costs credits, so wait until typing has stopped
const MIN_CHARS = 3

const store = useClassificationStore()
const recommendation = useRecommendationStore()
const documentStore = useDocumentStore()
const listId = `suggestions-${useId()}`
const text = ref('')
const open = ref(false)
// The code rather than the index: the highlight follows its row when the LLM reorders the list.
const activeCode = ref<string | null>(null)
let searchTimer: ReturnType<typeof setTimeout> | undefined
let recommendTimer: ReturnType<typeof setTimeout> | undefined

// Text and document share one list: starting with one clears the other (onInput, onUpload).
const result = computed(() => documentStore.result ?? recommendation.result)
/** The search results, replaced by the recommendation and its alternatives once they arrive. */
const rows = computed<SuggestionRow[]>(() =>
  result.value ? [result.value, ...result.value.alternatives] : store.suggestions,
)
const activeIndex = computed(() => rows.value.findIndex((row) => row.code === activeCode.value))

const canRecommend = computed(() => text.value.trim().length >= MIN_CHARS)
const showList = computed(() => open.value && rows.value.length > 0)
const showEmpty = computed(
  () =>
    open.value &&
    (documentStore.filename !== null || store.searchedText !== null) &&
    rows.value.length === 0,
)

// Share the highlighted row, so its details can be shown next to the field.
watch(
  () => rows.value[activeIndex.value] ?? null,
  (row) => store.preview(row),
)

function onInput() {
  stopTimers()
  documentStore.clear()
  recommendation.clear() // the old recommendation was for another text
  activeCode.value = null
  store.select(null) // and so was the selected emne
  const query = text.value.trim()
  if (query.length < MIN_CHARS) {
    store.clear()
    open.value = false
    return
  }
  open.value = true
  searchTimer = setTimeout(() => store.fetchSuggestions(query), SEARCH_DELAY_MS)
  recommendTimer = setTimeout(() => recommendation.recommend(query), RECOMMEND_DELAY_MS)
}

function onUpload(file: File) {
  stopTimers()
  text.value = ''
  store.clear()
  store.select(null)
  recommendation.clear()
  activeCode.value = null
  open.value = true
  documentStore.upload(file)
}

function onKeydown(event: KeyboardEvent) {
  switch (event.key) {
    case 'ArrowDown':
    case 'ArrowUp':
      if (rows.value.length === 0) return
      event.preventDefault()
      open.value = true
      move(event.key === 'ArrowDown' ? 1 : -1)
      break
    case 'Enter':
      if (showList.value && activeIndex.value >= 0) {
        event.preventDefault()
        choose(activeIndex.value)
      } else if (canRecommend.value) {
        event.preventDefault()
        recommendNow()
      }
      break
    case 'Escape':
      if (open.value) {
        event.preventDefault()
        open.value = false
        activeCode.value = null
      }
      break
  }
}

/** Move the highlight one row, wrapping around; with none, start at the first or last row. */
function move(step: 1 | -1) {
  const count = rows.value.length
  const from = activeIndex.value === -1 && step === -1 ? 0 : activeIndex.value
  activate((from + step + count) % count)
}

function activate(index: number) {
  activeCode.value = rows.value[index]?.code ?? null
}

/** Keep the row's details on screen. The list stays open, so others can be compared. */
function choose(index: number) {
  const row = rows.value[index]
  if (row) store.select(row)
}

/** Ask the LLM without waiting for the delay. */
function recommendNow() {
  clearTimeout(recommendTimer)
  open.value = true
  recommendation.recommend(text.value.trim())
}

function onFocus() {
  open.value = canRecommend.value || documentStore.filename !== null
}

function stopTimers() {
  clearTimeout(searchTimer)
  clearTimeout(recommendTimer)
}

onBeforeUnmount(stopTimers)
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
        @blur="activeCode = null"
      />
      <button type="button" :disabled="!canRecommend" @click="recommendNow">Søg</button>
    </div>

    <DocumentUpload @upload="onUpload" />

    <p v-if="documentStore.loading" class="status" role="status">Læser dokumentet…</p>
    <p v-else-if="documentStore.error" class="error" role="alert">{{ documentStore.error }}</p>
    <p v-else-if="store.loading" class="status" role="status">Søger…</p>
    <p v-else-if="store.error && open" class="error" role="alert">{{ store.error }}</p>
    <p v-else-if="showEmpty" class="status">Ingen forslag</p>

    <!-- Above the list: it follows from the text or document, so it goes for every row. -->
    <ActionLabel
      v-if="showList && result?.action"
      class="action-line"
      :code="result.action"
      :title="result.action_title"
    />

    <SuggestionList
      v-if="showList"
      :id="listId"
      :suggestions="rows"
      :active-index="activeIndex"
      :selected-code="store.selected?.code"
      @activate="activate"
      @deactivate="activeCode = null"
      @select="choose"
    />

    <!-- The LLM's status, below the list: the search results stay and don't move meanwhile. -->
    <p v-if="recommendation.loading && !store.loading" class="status" role="status">Søger…</p>
    <p v-else-if="recommendation.error && !store.error" class="error" role="alert">
      {{ recommendation.error }}
    </p>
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

.action-line {
  margin-top: 0.5rem;
}
</style>
