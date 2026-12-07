<script setup lang="ts">
import { computed } from 'vue'

import SubjectDetails from './components/SubjectDetails.vue'
import SuggestField from './components/SuggestField.vue'
import { useClassificationStore } from './stores/classification'

const store = useClassificationStore()
// The highlighted suggestion wins while browsing the list; otherwise the chosen one.
const shown = computed(() => store.previewed ?? store.selected)
</script>

<template>
  <main>
    <h1>KLE-forslag</h1>
    <SuggestField />
    <p v-if="store.selected" class="selected">
      Valgt: <strong>{{ store.selected.code }}</strong> {{ store.selected.title }}
    </p>
    <SubjectDetails v-if="shown" :code="shown.code" />
  </main>
</template>

<style scoped>
main {
  max-width: 40rem;
  margin: 2rem auto;
  padding: 0 1rem;
  font-family: system-ui, sans-serif;
}
</style>
