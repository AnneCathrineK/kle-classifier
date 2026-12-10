import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { classifyDocument, getSubject } from '../api/classifier'
import App from '../App.vue'
import DocumentUpload from '../components/DocumentUpload.vue'
import { useClassificationStore } from '../stores/classification'
import type { Suggestion } from '../types/kle'

vi.mock('../api/classifier')

function suggestion(code: string): Suggestion {
  return { code, title: `Titel ${code}`, main_group: 'Byggeri', group: 'Byggesager', score: 0.8 }
}

function mountApp() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(App, { global: { plugins: [pinia] }, attachTo: document.body })
}

enableAutoUnmount(afterEach) // App listens on the document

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

  it('keeps the clicked emne until another is clicked, or a click elsewhere', async () => {
    vi.mocked(classifyDocument).mockResolvedValue({
      filename: 'a.txt',
      characters: 10,
      chunks: 1,
      truncated: false,
      suggestions: ['02.34.02', '02.34.24'].map((code) => ({ ...suggestion(code), hits: 1 })),
      classification: null,
    })
    const wrapper = mountApp()
    wrapper.getComponent(DocumentUpload).vm.$emit('upload', new File(['x'], 'a.txt'))
    await flushPromises()
    const [first, second] = wrapper.findAll('[role="option"]')
    const details = () => wrapper.get('.details').text()

    await first!.trigger('mouseenter')
    await flushPromises()
    expect(details()).toContain('Beskrivelse af 02.34.02')

    await first!.trigger('click')
    await second!.trigger('mouseenter') // hovering doesn't replace a clicked emne
    await flushPromises()
    expect(details()).toContain('Beskrivelse af 02.34.02')
    expect(first!.classes()).toContain('selected')

    await second!.trigger('click')
    await first!.trigger('mouseenter')
    await flushPromises()
    expect(details()).toContain('Beskrivelse af 02.34.24')

    await wrapper.get('.details').trigger('click') // e.g. to copy text
    expect(details()).toContain('Beskrivelse af 02.34.24')

    await wrapper.get('h1').trigger('click')
    await flushPromises()
    expect(details()).toContain('Beskrivelse af 02.34.02') // back to the hovered row
    await wrapper.get('[role="listbox"]').trigger('mouseleave')
    expect(wrapper.find('.details').exists()).toBe(false)
  })

  it('deselects with Escape', async () => {
    const wrapper = mountApp()
    useClassificationStore().select(suggestion('02.34.02'))
    await flushPromises()
    expect(wrapper.find('.details').exists()).toBe(true)

    await wrapper.get('input[role="combobox"]').trigger('keydown', { key: 'Escape' })

    expect(wrapper.find('.details').exists()).toBe(false)
  })
})
