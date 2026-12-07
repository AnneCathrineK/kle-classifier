import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { suggest } from '../../api/classifier'
import type { Suggestion } from '../../types/kle'
import { SUGGESTION_COUNT, useClassificationStore } from '../classification'

vi.mock('../../api/classifier')

const byggetilladelse: Suggestion = {
  code: '02.34.02',
  main_group: 'Byggeri',
  group: 'Byggetilladelse og anmeldelse om byggearbejde',
  title: 'Byggetilladelse',
  score: 0.84,
}

/** A promise plus the function that resolves it, to control when a request finishes. */
function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((r) => (resolve = r))
  return { promise, resolve }
}

describe('classification store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(suggest).mockReset()
  })

  it('loads suggestions and tracks loading', async () => {
    const request = deferred<Suggestion[]>()
    vi.mocked(suggest).mockReturnValue(request.promise)
    const store = useClassificationStore()

    const done = store.fetchSuggestions('byggetilladelse')
    expect(store.loading).toBe(true)

    request.resolve([byggetilladelse])
    await done

    expect(suggest).toHaveBeenCalledWith(
      'byggetilladelse',
      SUGGESTION_COUNT,
      expect.any(AbortSignal),
    )
    expect(store.loading).toBe(false)
    expect(store.suggestions).toEqual([byggetilladelse])
    expect(store.searchedText).toBe('byggetilladelse')
    expect(store.error).toBeNull()
  })

  it('stores the error message when the request fails', async () => {
    vi.mocked(suggest).mockRejectedValue(new Error('Subject index not loaded.'))
    const store = useClassificationStore()

    await store.fetchSuggestions('byggetilladelse')

    expect(store.error).toBe('Subject index not loaded.')
    expect(store.suggestions).toEqual([])
    expect(store.loading).toBe(false)
  })

  it('ignores a slow older response that arrives after a newer one', async () => {
    const slow = deferred<Suggestion[]>()
    const fast = deferred<Suggestion[]>()
    vi.mocked(suggest).mockReturnValueOnce(slow.promise).mockReturnValueOnce(fast.promise)
    const store = useClassificationStore()

    const first = store.fetchSuggestions('byg')
    const second = store.fetchSuggestions('byggetilladelse')
    fast.resolve([byggetilladelse])
    await second
    slow.resolve([{ ...byggetilladelse, code: '99.99.99' }])
    await first

    expect(store.suggestions).toEqual([byggetilladelse])
    expect(store.searchedText).toBe('byggetilladelse')
  })

  it('aborts the previous request when a new one starts', async () => {
    vi.mocked(suggest).mockResolvedValue([])
    const store = useClassificationStore()

    const first = store.fetchSuggestions('byg')
    const firstSignal = vi.mocked(suggest).mock.calls[0]?.[2]
    await store.fetchSuggestions('bygge')
    await first

    expect(firstSignal?.aborted).toBe(true)
  })

  it('clear() empties results and drops a request in flight', async () => {
    const request = deferred<Suggestion[]>()
    vi.mocked(suggest).mockReturnValue(request.promise)
    const store = useClassificationStore()

    const done = store.fetchSuggestions('byggetilladelse')
    store.clear()
    request.resolve([byggetilladelse])
    await done

    expect(store.suggestions).toEqual([])
    expect(store.loading).toBe(false)
    expect(store.searchedText).toBeNull()
  })

  it('select() remembers the chosen suggestion', () => {
    const store = useClassificationStore()

    store.select(byggetilladelse)

    expect(store.selected).toEqual(byggetilladelse)
  })
})
