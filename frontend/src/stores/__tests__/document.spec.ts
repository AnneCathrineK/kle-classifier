import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { classifyDocument } from '../../api/classifier'
import type { DocumentResult, DocumentSuggestion } from '../../types/kle'
import { toRecommendation, useDocumentStore } from '../document'

vi.mock('../../api/classifier')

function suggestion(code: string, hits: number): DocumentSuggestion {
  return {
    code,
    title: `Titel ${code}`,
    main_group: 'Byggeri',
    group: 'Byggesager',
    score: 0.8,
    hits,
  }
}

const response: DocumentResult = {
  filename: 'byggesag.pdf',
  characters: 1200,
  chunks: 3,
  truncated: false,
  suggestions: [suggestion('02.34.02', 2), suggestion('02.34.00', 1)],
  classification: null,
}

const withLLM: DocumentResult = {
  ...response,
  classification: {
    code: '02.34.00',
    main_group: 'Byggeri',
    group: 'Byggesager',
    title: 'Titel 02.34.00',
    action: 'G01',
    action_title: 'Generelle sager',
    confidence: 'medium',
    reason: 'Dokumentet handler om en carport.',
    source: 'llm',
  },
}

const file = new File(['tekst'], 'byggesag.pdf', { type: 'application/pdf' })

describe('toRecommendation', () => {
  it('makes the best code the recommendation and the rest alternatives', () => {
    const rec = toRecommendation(response)

    expect(rec?.code).toBe('02.34.02')
    expect(rec?.confidence).toBeNull()
    expect(rec?.source).toBe('document')
    expect(rec?.reason).toBe('Fundet i 2 af 3 dele af dokumentet.')
    expect(rec?.alternatives.map((a) => a.code)).toEqual(['02.34.00'])
  })

  it('says when only the start of the document was read', () => {
    expect(toRecommendation({ ...response, truncated: true })?.reason).toContain(
      'Kun starten af dokumentet blev læst.',
    )
  })

  it("uses the LLM's choice and keeps the other search results as alternatives", () => {
    const rec = toRecommendation(withLLM)

    expect(rec?.code).toBe('02.34.00')
    expect(rec?.action).toBe('G01')
    expect(rec?.confidence).toBe('medium')
    expect(rec?.source).toBe('llm')
    expect(rec?.reason).toBe('Dokumentet handler om en carport.')
    expect(rec?.alternatives.map((a) => a.code)).toEqual(['02.34.02'])
  })

  it('keeps as many alternatives when the LLM picks a code outside the list', () => {
    const outside = { ...withLLM.classification!, code: '02.34.30' }
    const rec = toRecommendation({ ...withLLM, classification: outside })
    expect(rec?.alternatives.map((a) => a.code)).toEqual(['02.34.02'])
  })

  it('adds the truncation note to the LLM reason', () => {
    expect(toRecommendation({ ...withLLM, truncated: true })?.reason).toBe(
      'Dokumentet handler om en carport. Kun starten af dokumentet blev læst.',
    )
  })

  it('returns null without suggestions', () => {
    expect(toRecommendation({ ...response, suggestions: [] })).toBeNull()
  })
})

describe('document store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(classifyDocument).mockReset()
  })

  it('uploads the file and stores the recommendation', async () => {
    vi.mocked(classifyDocument).mockResolvedValue(response)
    const store = useDocumentStore()

    const pending = store.upload(file)
    expect(store.loading).toBe(true)
    expect(store.filename).toBe('byggesag.pdf')
    await pending

    expect(classifyDocument).toHaveBeenCalledWith(file, expect.any(AbortSignal))
    expect(store.result?.code).toBe('02.34.02')
    expect(store.loading).toBe(false)
  })

  it('keeps the error message from the backend', async () => {
    vi.mocked(classifyDocument).mockRejectedValue(new Error('Filen kunne ikke læses.'))
    const store = useDocumentStore()

    await store.upload(file)

    expect(store.error).toBe('Filen kunne ikke læses.')
    expect(store.result).toBeNull()
  })

  it('clear cancels the upload and forgets the document', async () => {
    let signal: AbortSignal | undefined
    vi.mocked(classifyDocument).mockImplementation(async (_file, s) => {
      signal = s
      return response
    })
    const store = useDocumentStore()

    const pending = store.upload(file)
    store.clear()
    await pending

    expect(signal?.aborted).toBe(true)
    expect([store.filename, store.result, store.loading]).toEqual([null, null, false])
  })

  it('ignores an older upload that finishes last', async () => {
    let resolveFirst!: (value: DocumentResult) => void
    vi.mocked(classifyDocument)
      .mockReturnValueOnce(new Promise((resolve) => (resolveFirst = resolve)))
      .mockResolvedValueOnce({ ...response, suggestions: [suggestion('02.34.24', 1)] })
    const store = useDocumentStore()

    const first = store.upload(file)
    await store.upload(file)
    resolveFirst(response)
    await first

    expect(store.result?.code).toBe('02.34.24')
  })
})
