import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { classify } from '../../api/classifier'
import type { Classification } from '../../types/kle'
import { useRecommendationStore } from '../recommendation'

vi.mock('../../api/classifier')

function classification(code: string): Classification {
  return {
    code,
    main_group: 'Byggeri',
    group: 'Byggesager',
    title: 'Byggetilladelse',
    action: 'G01',
    action_title: 'Generelle sager',
    confidence: 'high',
    reason: 'Ansøgning om byggetilladelse.',
    source: 'llm',
    alternatives: [],
  }
}

describe('recommendation store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(classify).mockReset()
  })

  it('stores the recommendation', async () => {
    vi.mocked(classify).mockResolvedValue(classification('02.34.02'))
    const store = useRecommendationStore()

    const pending = store.recommend('carport')
    expect(store.loading).toBe(true)
    await pending

    expect(classify).toHaveBeenCalledWith('carport', expect.any(AbortSignal))
    expect(store.result?.code).toBe('02.34.02')
    expect(store.loading).toBe(false)
  })

  it('keeps the error message when the request fails', async () => {
    vi.mocked(classify).mockRejectedValue(new Error('Serverfejl (500)'))
    const store = useRecommendationStore()

    await store.recommend('carport')

    expect(store.error).toBe('Serverfejl (500)')
    expect(store.result).toBeNull()
  })

  it('ignores an older request that finishes last', async () => {
    let resolveFirst!: (value: Classification) => void
    vi.mocked(classify)
      .mockReturnValueOnce(new Promise((resolve) => (resolveFirst = resolve)))
      .mockResolvedValueOnce(classification('02.34.24'))
    const store = useRecommendationStore()

    const first = store.recommend('første')
    await store.recommend('anden')
    resolveFirst(classification('02.34.02'))
    await first

    expect(store.result?.code).toBe('02.34.24')
  })

  it('clear aborts the request and forgets the result', async () => {
    let signal: AbortSignal | undefined
    vi.mocked(classify).mockImplementation(async (_text, s) => {
      signal = s
      return classification('02.34.02')
    })
    const store = useRecommendationStore()

    const pending = store.recommend('carport')
    store.clear()
    await pending

    expect(signal?.aborted).toBe(true)
    expect(store.result).toBeNull()
    expect(store.loading).toBe(false)
  })
})
