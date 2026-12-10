import { defineStore } from 'pinia'
import { ref } from 'vue'

import { classifyDocument } from '../api/classifier'
import type { DocumentResult, Recommendation } from '../types/kle'

/**
 * A document's result as a recommendation. With the LLM step on, its choice, with the best
 * other search results as alternatives; otherwise the search results, best first.
 */
export function toRecommendation(result: DocumentResult): Recommendation | null {
  const choice = result.classification
  if (choice) {
    const others = result.suggestions.filter((s) => s.code !== choice.code)
    return {
      ...choice,
      alternatives: others.slice(0, Math.max(result.suggestions.length - 1, 0)),
    }
  }
  const [top, ...alternatives] = result.suggestions
  if (!top) return null
  return {
    ...top,
    action: null,
    action_title: null,
    confidence: 'low',
    source: 'search',
    alternatives,
  }
}

/** Recommendation for an uploaded document. */
export const useDocumentStore = defineStore('document', () => {
  /** The uploaded file; null when the user is working with text instead. */
  const filename = ref<string | null>(null)
  const result = ref<Recommendation | null>(null)
  /** True if the document was too long and only its start was read. */
  const truncated = ref(false)
  const loading = ref(false)
  const error = ref<string | null>(null)

  // Only the newest upload may update state; older ones are aborted.
  let controller: AbortController | null = null

  async function upload(file: File) {
    controller?.abort()
    const current = new AbortController()
    controller = current
    filename.value = file.name
    result.value = null
    truncated.value = false
    error.value = null
    loading.value = true

    try {
      const data = await classifyDocument(file, current.signal)
      if (controller === current) {
        result.value = toRecommendation(data)
        truncated.value = data.truncated
      }
    } catch (e) {
      if (controller === current) error.value = e instanceof Error ? e.message : 'Ukendt fejl'
    } finally {
      if (controller === current) loading.value = false
    }
  }

  /** Forget the document and cancel an upload in progress, e.g. when the user types text. */
  function clear() {
    controller?.abort()
    controller = null
    filename.value = null
    result.value = null
    truncated.value = false
    loading.value = false
    error.value = null
  }

  return { filename, result, truncated, loading, error, upload, clear }
})
