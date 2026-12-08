import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { classify, suggest } from '../../api/classifier'
import { useClassificationStore } from '../../stores/classification'
import { useRecommendationStore } from '../../stores/recommendation'
import type { Suggestion } from '../../types/kle'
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

describe('SuggestField', () => {
  beforeEach(() => {
    // Only fake timers; flushPromises needs the real setImmediate.
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    vi.mocked(suggest).mockReset()
    vi.mocked(suggest).mockResolvedValue(results)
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
    expect(wrapper.emitted('select')).toEqual([[results[1]]])
    expect(wrapper.find('[role="listbox"]').exists()).toBe(false)
  })

  it('selects with a click', async () => {
    const wrapper = mountField()
    await search(wrapper, 'byggetilladelse')

    await wrapper.findAll('[role="option"]')[0]?.trigger('click')

    expect(useClassificationStore().selected).toEqual(results[0])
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

  it('asks for a recommendation with the Foreslå button', async () => {
    const wrapper = mountField()
    const button = wrapper.get('button')
    expect(button.text()).toBe('Foreslå')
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
})
