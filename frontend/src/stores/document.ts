import { defineStore } from 'pinia'
import { ref } from 'vue'

import { classifyDocument } from '../api/classifier'
import type { DocumentResult, Recommendation } from '../types/kle'

/** The top emne of a document as a card: the best code, with the others as alternatives. */
export function toRecommendation(result: DocumentResult): Recommendation | null {
  const [top, ...rest] = result.suggestions
  if (!top) return null
  let reason = `Fundet i ${top.hits} af ${result.chunks} dele af dokumentet.`
  if (result.truncated) reason += ' Kun starten af dokumentet blev læst.'
  return {
    code: top.code,
    title: top.title,
    action: null,
    confidence: null,
    reason,
    source: 'document',
    alternatives: rest,
  }
}

/** Recommendation for an uploaded document. */
export const useDocumentStore = defineStore('document', () => {
  const filename = ref<string | null>(null)
  const result = ref<Recommendation | null>(null)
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
    error.value = null
    loading.value = true

    try {
      const data = await classifyDocument(file, current.signal)
      if (controller === current) result.value = toRecommendation(data)
    } catch (e) {
      if (controller === current) error.value = e instanceof Error ? e.message : 'Ukendt fejl'
    } finally {
      if (controller === current) loading.value = false
    }
  }

  return { filename, result, loading, error, upload }
})
