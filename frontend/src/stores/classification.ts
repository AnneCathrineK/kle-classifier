import { defineStore } from 'pinia'
import { ref } from 'vue'

import { suggest } from '../api/classifier'
import type { SubjectRef, Suggestion } from '../types/kle'

export const SUGGESTION_COUNT = 5

export const useClassificationStore = defineStore('classification', () => {
  const suggestions = ref<Suggestion[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)
  /** Text of the last search that finished; tells "no results yet" from "no matches". */
  const searchedText = ref<string | null>(null)
  /** The clicked emne, if any; its details stay on screen until it is deselected. */
  const selected = ref<SubjectRef | null>(null)
  /** The emne currently highlighted (mouse or keyboard), if any. */
  const previewed = ref<SubjectRef | null>(null)

  // Only the newest request may update state; older ones are aborted or ignored.
  let latestRequest = 0
  let controller: AbortController | null = null

  async function fetchSuggestions(text: string) {
    const request = ++latestRequest
    controller?.abort()
    controller = new AbortController()
    loading.value = true
    error.value = null

    try {
      const result = await suggest(text, SUGGESTION_COUNT, controller.signal)
      if (request !== latestRequest) return
      suggestions.value = result
      searchedText.value = text
    } catch (e) {
      if (request !== latestRequest) return
      suggestions.value = []
      error.value = e instanceof Error ? e.message : 'Ukendt fejl'
    } finally {
      if (request === latestRequest) loading.value = false
    }
  }

  /** Forget current results and cancel any request in flight. */
  function clear() {
    latestRequest++
    controller?.abort()
    controller = null
    suggestions.value = []
    loading.value = false
    error.value = null
    searchedText.value = null
    previewed.value = null
  }

  function select(subject: SubjectRef | null) {
    selected.value = subject
  }

  function preview(subject: SubjectRef | null) {
    previewed.value = subject
  }

  return {
    suggestions,
    loading,
    error,
    searchedText,
    selected,
    previewed,
    fetchSuggestions,
    clear,
    select,
    preview,
  }
})
