<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from 'vue'

import SubjectDetails from './components/SubjectDetails.vue'
import SuggestField from './components/SuggestField.vue'
import { useClassificationStore } from './stores/classification'

const store = useClassificationStore()
// A clicked emne stays until the user clicks elsewhere; without one, follow the highlight.
const shown = computed(() => store.selected ?? store.previewed)

/** Clicks on a row (which selects it) or in the details (e.g. to copy text) don't count. */
function onClick(event: MouseEvent) {
  if (event.target instanceof Element && event.target.closest('[data-keep-selection]')) return
  store.select(null)
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') store.select(null)
}

// On the document: <main> doesn't cover the whole page.
onMounted(() => {
  document.addEventListener('click', onClick)
  document.addEventListener('keydown', onKeydown)
})
onBeforeUnmount(() => {
  document.removeEventListener('click', onClick)
  document.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <main>
    <h1>KLE-forslag</h1>
    <SuggestField />
    <SubjectDetails v-if="shown" :code="shown.code" data-keep-selection />
  </main>
</template>

<style scoped>
main {
  max-width: 40rem;
  margin: 2rem auto;
  padding: 0 1rem;
  font-family: var(--font-sans);
}
</style>
