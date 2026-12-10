import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { classify, classifyDocument, suggest } from '../../api/classifier'
import { useClassificationStore } from '../../stores/classification'
import { useRecommendationStore } from '../../stores/recommendation'
import type { Classification, DocumentResult, Suggestion } from '../../types/kle'
import DocumentUpload from '../DocumentUpload.vue'
import SuggestField from '../SuggestField.vue'

vi.mock('../../api/classifier')

const results: Suggestion[] = [
  {
    code: '02.34.02',
    main_group: 'Byggeri',
    group: 'Byggetilladelse og anmeldelse om byggearbejde',
    title: 'Byggetilladelse',
    score: 0.84,
  },
  {
    code: '02.34.24',
    main_group: 'Byggeri',
    group: 'Byggetilladelse og anmeldelse om byggearbejde',
    title: 'Byggearbejder der kan udføres uden byggetilladelse',
    score: 0.83,
  },
]

// The LLM picks an emne the search didn't show; the second search result drops out.
const recommended: Classification = {
  code: '02.34.00',
  main_group: 'Byggeri',
  group: 'Byggetilladelse og anmeldelse om byggearbejde',
  title: 'Byggetilladelse i almindelighed',
  action: 'G01',
  action_title: 'Generelle sager',
  confidence: 'high',
  reason: 'Ok.',
  source: 'llm',
  alternatives: [results[0]!],
}

const documentResult: DocumentResult = {
  filename: 'byggesag.txt',
  characters: 10,
  chunks: 1,
  truncated: false,
  suggestions: [{ ...results[1]!, hits: 1 }],
  classification: { ...recommended, code: '02.34.30', action: 'P19', action_title: 'Godkendelser' },
}

function mountField() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(SuggestField, { global: { plugins: [pinia] }, attachTo: document.body })
}

/** Type into the field and let the 300 ms debounce and the request finish. */
async function search(wrapper: ReturnType<typeof mountField>, text: string) {
  await wrapper.get('input').setValue(text)
  vi.advanceTimersByTime(300)
  await flushPromises()
}

function upload(wrapper: ReturnType<typeof mountField>) {
  wrapper.getComponent(DocumentUpload).vm.$emit('upload', new File(['x'], 'byggesag.txt'))
  return flushPromises()
}

function codes(wrapper: ReturnType<typeof mountField>) {
  return wrapper.findAll('[role="option"] .code').map((code) => code.text())
}

describe('SuggestField', () => {
  beforeEach(() => {
    // Only fake timers; flushPromises needs the real setImmediate.
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    vi.mocked(suggest).mockReset()
    vi.mocked(suggest).mockResolvedValue(results)
    vi.mocked(classifyDocument).mockReset()
    vi.mocked(classifyDocument).mockResolvedValue(documentResult)
    vi.mocked(classify).mockReset()
    vi.mocked(classify).mockResolvedValue(recommended)
  })

  afterEach(() => {
    vi.useRealTimers()
    document.body.innerHTML = ''
  })

  it('waits 300 ms after the last keystroke before searching', async () => {
    const wrapper = mountField()
    const input = wrapper.get('input')

    await input.setValue('bygg')
    vi.advanceTimersByTime(200)
    await input.setValue('byggetilladelse')
    vi.advanceTimersByTime(299)
    expect(suggest).not.toHaveBeenCalled()

    vi.advanceTimersByTime(1)
    expect(suggest).toHaveBeenCalledTimes(1)
    expect(vi.mocked(suggest).mock.calls[0]?.[0]).toBe('byggetilladelse')
  })

  it('does not search for fewer than 3 characters', async () => {
    const wrapper = mountField()

    await search(wrapper, ' by ')

    expect(suggest).not.toHaveBeenCalled()
    expect(wrapper.find('[role="listbox"]').exists()).toBe(false)
  })

  it('shows the suggestions', async () => {
    const wrapper = mountField()

    await search(wrapper, 'byggetilladelse')

    const options = wrapper.findAll('[role="option"]')
    expect(options).toHaveLength(2)
    expect(options[0]?.text()).toContain('02.34.02')
    expect(options[0]?.text()).toContain('Byggetilladelse')
    expect(options[0]?.text()).toContain('Byggeri › Byggetilladelse og anmeldelse om byggearbejde')
    expect(wrapper.get('input').attributes('aria-expanded')).toBe('true')
  })

  it('moves with the arrow keys and selects with Enter', async () => {
    const wrapper = mountField()
    await search(wrapper, 'byggetilladelse')
    const input = wrapper.get('input')

    await input.trigger('keydown', { key: 'ArrowDown' })
    await input.trigger('keydown', { key: 'ArrowDown' })
    await input.trigger('keydown', { key: 'ArrowDown' }) // wraps to the first again
    await input.trigger('keydown', { key: 'ArrowUp' }) // wraps to the last
    expect(wrapper.findAll('[role="option"]')[1]?.attributes('aria-selected')).toBe('true')
    expect(input.attributes('aria-activedescendant')).toMatch(/-1$/)

    await input.trigger('keydown', { key: 'Enter' })

    expect(useClassificationStore().selected).toEqual(results[1])
  })

  it('selects with a click and keeps the list open', async () => {
    const wrapper = mountField()
    await search(wrapper, 'byggetilladelse')

    await wrapper.findAll('[role="option"]')[0]?.trigger('click')

    expect(useClassificationStore().selected).toEqual(results[0])
    await wrapper.get('input').trigger('blur')
    expect(wrapper.findAll('[role="option"]')).toHaveLength(2)
  })

  it('previews the highlighted suggestion and clears it when the list closes', async () => {
    const wrapper = mountField()
    await search(wrapper, 'byggetilladelse')
    const store = useClassificationStore()

    await wrapper.findAll('[role="option"]')[1]?.trigger('mouseenter')
    expect(store.previewed).toEqual(results[1])

    await wrapper.get('input').trigger('keydown', { key: 'ArrowDown' })
    expect(store.previewed).toEqual(results[0]) // wrapped from the last row

    await wrapper.get('input').trigger('keydown', { key: 'Escape' })
    expect(store.previewed).toBeNull()
  })

  it('marks the clicked row and deselects it when the text changes', async () => {
    const wrapper = mountField()
    await search(wrapper, 'byggetilladelse')

    await wrapper.findAll('[role="option"]')[1]?.trigger('click')
    expect(wrapper.get('.item.selected .code').text()).toBe('02.34.24')

    await wrapper.get('input').setValue('carport')
    expect(useClassificationStore().selected).toBeNull()
  })

  it('stops previewing when the mouse leaves the list', async () => {
    const wrapper = mountField()
    await search(wrapper, 'byggetilladelse')

    await wrapper.findAll('[role="option"]')[1]?.trigger('mouseenter')
    await wrapper.get('[role="listbox"]').trigger('mouseleave')

    expect(useClassificationStore().previewed).toBeNull()
  })

  it('closes the list with Escape', async () => {
    const wrapper = mountField()
    await search(wrapper, 'byggetilladelse')

    await wrapper.get('input').trigger('keydown', { key: 'Escape' })

    expect(wrapper.find('[role="listbox"]').exists()).toBe(false)
    expect(wrapper.get('input').attributes('aria-expanded')).toBe('false')
  })

  it('shows a loading message while the request runs', async () => {
    vi.mocked(suggest).mockReturnValue(new Promise(() => {}))
    const wrapper = mountField()

    await search(wrapper, 'byggetilladelse')

    expect(wrapper.get('[role="status"]').text()).toBe('Søger…')
  })

  it('shows the error message when the request fails', async () => {
    vi.mocked(suggest).mockRejectedValue(new Error('Kunne ikke kontakte serveren'))
    const wrapper = mountField()

    await search(wrapper, 'byggetilladelse')

    expect(wrapper.get('[role="alert"]').text()).toBe('Kunne ikke kontakte serveren')
  })

  it('says so when there are no suggestions', async () => {
    vi.mocked(suggest).mockResolvedValue([])
    const wrapper = mountField()

    await search(wrapper, 'xyzxyz')

    expect(wrapper.text()).toContain('Ingen forslag')
  })

  it('asks the LLM 5 s after the last keystroke and updates the list', async () => {
    const wrapper = mountField()
    await search(wrapper, 'byg')
    vi.advanceTimersByTime(4000)
    await search(wrapper, 'carport')
    vi.advanceTimersByTime(4699)
    expect(classify).not.toHaveBeenCalled()

    vi.advanceTimersByTime(1)
    await wrapper.vm.$nextTick()
    expect(classify).toHaveBeenCalledExactlyOnceWith('carport', expect.any(AbortSignal))
    expect(wrapper.findAll('[role="option"]')).toHaveLength(2) // search results stay meanwhile
    expect(wrapper.get('[role="status"]').text()).toBe('Søger…')
    await flushPromises()
    expect(wrapper.find('[role="status"]').exists()).toBe(false)

    const options = wrapper.findAll('[role="option"]')
    expect(options.map((o) => o.get('.code').text())).toEqual(['02.34.00', '02.34.02'])
    expect(wrapper.get('.action').text()).toBe('Handlingsfacet: G01 Generelle sager')
  })

  it('shows no handlingsfacet when the LLM gave none', async () => {
    vi.mocked(classify).mockResolvedValue({ ...recommended, action: null, action_title: null })
    const wrapper = mountField()
    await search(wrapper, 'carport')
    vi.advanceTimersByTime(5000)
    await flushPromises()

    expect(wrapper.findAll('[role="option"]')).toHaveLength(2)
    expect(wrapper.find('.action').exists()).toBe(false)
  })

  it('keeps the same emne highlighted when the LLM reorders the list', async () => {
    const wrapper = mountField()
    await search(wrapper, 'carport')
    await wrapper.findAll('[role="option"]')[0]?.trigger('mouseenter')

    vi.advanceTimersByTime(5000)
    await flushPromises()

    expect(wrapper.get('[aria-selected="true"] .code').text()).toBe('02.34.02')
    expect(wrapper.get('input').attributes('aria-activedescendant')).toMatch(/-1$/)
  })

  it('keeps the search results when the LLM request fails', async () => {
    vi.mocked(classify).mockRejectedValue(new Error('Serverfejl (500)'))
    const wrapper = mountField()
    await search(wrapper, 'carport')

    vi.advanceTimersByTime(5000)
    await flushPromises()

    expect(wrapper.findAll('[role="option"]')).toHaveLength(2)
    expect(wrapper.get('[role="alert"]').text()).toBe('Serverfejl (500)')
  })

  it('does not ask the LLM again after the Søg button', async () => {
    const wrapper = mountField()
    await search(wrapper, 'carport')
    await wrapper.get('button').trigger('click')

    vi.advanceTimersByTime(5000)
    await flushPromises()

    expect(classify).toHaveBeenCalledTimes(1)
  })

  it('asks for a recommendation with the Søg button', async () => {
    const wrapper = mountField()
    const button = wrapper.get('button')
    expect(button.text()).toBe('Søg')
    expect(button.attributes('disabled')).toBeDefined()

    await wrapper.get('input').setValue('  carport  ')
    await button.trigger('click')

    expect(classify).toHaveBeenCalledWith('carport', expect.any(AbortSignal))
  })

  it('asks for a recommendation with Enter when no suggestion is highlighted', async () => {
    const wrapper = mountField()
    await search(wrapper, 'carport')

    await wrapper.get('input').trigger('keydown', { key: 'Enter' })

    expect(classify).toHaveBeenCalledWith('carport', expect.any(AbortSignal))
    expect(useClassificationStore().selected).toBeNull()
  })

  it('clears the recommendation when the text changes', async () => {
    const wrapper = mountField()
    const recommendation = useRecommendationStore()
    recommendation.$patch({ error: 'gammel' })

    await wrapper.get('input').setValue('carport')
    await wrapper.get('input').trigger('input')

    expect(recommendation.error).toBeNull()
  })

  it('marks an unsure recommendation', async () => {
    vi.mocked(classify).mockResolvedValue({ ...recommended, confidence: 'low' })
    const wrapper = mountField()
    await search(wrapper, 'carport')
    vi.advanceTimersByTime(5000)
    await flushPromises()

    const options = wrapper.findAll('[role="option"]')
    expect(options.map((o) => o.classes('low'))).toEqual([true, false])
  })

  it('does not mark the search fallback as unsure, e.g. when the LLM is off', async () => {
    vi.mocked(classify).mockResolvedValue({ ...recommended, confidence: 'low', source: 'search' })
    const wrapper = mountField()
    await search(wrapper, 'carport')
    vi.advanceTimersByTime(5000)
    await flushPromises()

    expect(codes(wrapper)[0]).toBe('02.34.00')
    expect(wrapper.find('.item.low').exists()).toBe(false)
  })

  it('replaces the text and its suggestions with an uploaded document', async () => {
    const wrapper = mountField()
    await search(wrapper, 'carport')

    await upload(wrapper)

    expect(wrapper.get<HTMLInputElement>('[role="combobox"]').element.value).toBe('')
    expect(codes(wrapper)).toEqual(['02.34.30'])
    expect(wrapper.get('.action').text()).toBe('Handlingsfacet: P19 Godkendelser')
    expect(wrapper.text()).toContain('Dokument: byggesag.txt')

    vi.advanceTimersByTime(5000) // the text's LLM call was cancelled
    expect(classify).not.toHaveBeenCalled()
  })

  it('replaces the document with new text', async () => {
    const wrapper = mountField()
    await upload(wrapper)

    await search(wrapper, 'carport')

    expect(codes(wrapper)).toEqual(['02.34.02', '02.34.24'])
    expect(wrapper.find('.action').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('byggesag.txt')
  })

  it('shows that the document is being read, and an error from it', async () => {
    let fail!: (error: Error) => void
    vi.mocked(classifyDocument).mockReturnValue(new Promise((_, reject) => (fail = reject)))
    const wrapper = mountField()

    await upload(wrapper)
    expect(wrapper.get('[role="status"]').text()).toBe('Læser dokumentet…')

    fail(new Error('Filen kunne ikke læses.'))
    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toBe('Filen kunne ikke læses.')
    expect(wrapper.text()).not.toContain('Ingen forslag')
  })
})
