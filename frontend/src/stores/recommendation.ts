import { defineStore } from 'pinia'
import { ref } from 'vue'

import { classify } from '../api/classifier'
import type { Classification } from '../types/kle'

/** The LLM's recommendation for the input; SuggestField fetches it and shows it in its list. */
export const useRecommendationStore = defineStore('recommendation', () => {
  const result = ref<Classification | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  // Only the newest request may update state; older ones are aborted.
  let controller: AbortController | null = null

  async function recommend(text: string) {
    controller?.abort()
    const current = new AbortController()
    controller = current
    loading.value = true
    error.value = null
    result.value = null

    try {
      const data = await classify(text, current.signal)
      if (controller === current) result.value = data
    } catch (e) {
      if (controller === current) error.value = e instanceof Error ? e.message : 'Ukendt fejl'
    } finally {
      if (controller === current) loading.value = false
    }
  }

  /** Forget the recommendation, e.g. when the input changes. */
  function clear() {
    controller?.abort()
    controller = null
    result.value = null
    loading.value = false
    error.value = null
  }

  return { result, loading, error, recommend, clear }
})
