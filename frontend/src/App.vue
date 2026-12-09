<script setup lang="ts">
import { computed } from 'vue'

import DocumentUpload from './components/DocumentUpload.vue'
import RecommendationCard from './components/RecommendationCard.vue'
import SubjectDetails from './components/SubjectDetails.vue'
import SuggestField from './components/SuggestField.vue'
import { useClassificationStore } from './stores/classification'
import { useDocumentStore } from './stores/document'
import { useRecommendationStore } from './stores/recommendation'

const store = useClassificationStore()
const recommendation = useRecommendationStore()
const documentStore = useDocumentStore()
// The highlighted suggestion wins while browsing the list; otherwise the chosen one.
const shown = computed(() => store.previewed ?? store.selected)
</script>

<template>
  <main>
    <h1>KLE-forslag</h1>
    <SuggestField />
    <RecommendationCard
      v-if="recommendation.loading || recommendation.error || recommendation.result"
      :result="recommendation.result"
      :loading="recommendation.loading"
      :error="recommendation.error"
    />
    <DocumentUpload />
    <RecommendationCard
      v-if="documentStore.loading || documentStore.error || documentStore.result"
      :result="documentStore.result"
      :loading="documentStore.loading"
      :error="documentStore.error"
      heading="Anbefalet KLE-emne for dokumentet"
      loading-text="Læser dokumentet…"
    />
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
