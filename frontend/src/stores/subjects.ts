import { defineStore } from 'pinia'
import { ref } from 'vue'

import { getSubject } from '../api/classifier'
import type { SubjectDetail } from '../types/kle'

/** Subject details by code, fetched once and kept, so hovering a list doesn't refetch. */
export const useSubjectStore = defineStore('subjects', () => {
  const details = ref<Record<string, SubjectDetail>>({})
  const loading = ref<Record<string, boolean>>({})
  const errors = ref<Record<string, string>>({})
  const pending = new Map<string, Promise<void>>()

  /** Fetch a code's details unless they are cached or already on their way. */
  function load(code: string): Promise<void> {
    if (details.value[code]) return Promise.resolve()
    const inFlight = pending.get(code)
    if (inFlight) return inFlight

    loading.value[code] = true
    delete errors.value[code] // a failed code is retried on the next load
    const request = getSubject(code)
      .then((detail) => {
        details.value[code] = detail
      })
      .catch((e: unknown) => {
        errors.value[code] = e instanceof Error ? e.message : 'Ukendt fejl'
      })
      .finally(() => {
        delete loading.value[code]
        pending.delete(code)
      })
    pending.set(code, request)
    return request
  }

  return { details, loading, errors, load }
})
