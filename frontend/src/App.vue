<script setup lang="ts">
import SuggestField from './components/SuggestField.vue'
import { useClassificationStore } from './stores/classification'

const store = useClassificationStore()
</script>

<template>
  <main>
    <h1>KLE-forslag</h1>
    <SuggestField />
    <p v-if="store.selected" class="selected">
      Valgt: <strong>{{ store.selected.code }}</strong> {{ store.selected.title }}
    </p>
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
