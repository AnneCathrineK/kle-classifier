import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getSubject } from '../api/classifier'
import App from '../App.vue'
import { useClassificationStore } from '../stores/classification'
import type { Suggestion } from '../types/kle'

vi.mock('../api/classifier')

function suggestion(code: string, title: string): Suggestion {
  return { code, title, main_group: 'Byggeri', group: 'Byggesager', score: 0.8 }
}

function mountApp() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(App, { global: { plugins: [pinia] } })
}

describe('App', () => {
  beforeEach(() => {
    vi.mocked(getSubject).mockReset()
    vi.mocked(getSubject).mockImplementation(async (code) => ({
      code,
      title: `Titel ${code}`,
      breadcrumb: [{ code, title: `Titel ${code}` }],
      description: `Beskrivelse af ${code}`,
    }))
  })

  it('renders the suggestion field and no details yet', () => {
    const wrapper = mountApp()

    expect(wrapper.text()).toContain('KLE-forslag')
    expect(wrapper.find('input[role="combobox"]').exists()).toBe(true)
    expect(wrapper.find('.details').exists()).toBe(false)
  })

  it('shows details for the highlighted suggestion, then for the selected one', async () => {
    const wrapper = mountApp()
    const store = useClassificationStore()

    store.select(suggestion('02.34.02', 'Byggetilladelse'))
    await flushPromises()
    expect(wrapper.get('.details').text()).toContain('Beskrivelse af 02.34.02')

    store.preview(suggestion('02.34.24', 'Byggearbejder uden tilladelse'))
    await flushPromises()
    expect(wrapper.get('.details').text()).toContain('Beskrivelse af 02.34.24')

    store.preview(null)
    await flushPromises()
    expect(wrapper.get('.details').text()).toContain('Beskrivelse af 02.34.02')
  })
})
