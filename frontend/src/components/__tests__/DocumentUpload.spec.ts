import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'

import { useDocumentStore } from '../../stores/document'
import DocumentUpload from '../DocumentUpload.vue'

vi.mock('../../api/classifier')

function mountUpload() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(DocumentUpload, { global: { plugins: [pinia] } })
}

/** Simulate the user picking a file in the file dialog. */
async function choose(wrapper: ReturnType<typeof mountUpload>, file: File) {
  const input = wrapper.get('input[type="file"]')
  Object.defineProperty(input.element, 'files', { value: [file], configurable: true })
  await input.trigger('change')
}

describe('DocumentUpload', () => {
  it('accepts only PDF, DOCX and TXT', () => {
    expect(mountUpload().get('input').attributes('accept')).toBe('.pdf,.docx,.txt')
  })

  it('opens the file dialog with the button', async () => {
    const wrapper = mountUpload()
    const open = vi.spyOn(wrapper.get<HTMLInputElement>('input').element, 'click')

    await wrapper.get('button').trigger('click')

    expect(open).toHaveBeenCalledOnce()
  })

  it('passes on the chosen file', async () => {
    const wrapper = mountUpload()
    const file = new File(['carport'], 'byggesag.txt', { type: 'text/plain' })

    await choose(wrapper, file)

    expect(wrapper.emitted('upload')).toEqual([[file]])
  })

  it('shows the file name, and is disabled while the document is read', async () => {
    const wrapper = mountUpload()
    const store = useDocumentStore()

    store.$patch({ filename: 'byggesag.txt', loading: true })
    await wrapper.vm.$nextTick()
    expect(wrapper.text()).toContain('Dokument: byggesag.txt')
    expect(wrapper.get('button').attributes('disabled')).toBeDefined()

    store.$patch({ loading: false })
    await wrapper.vm.$nextTick()
    expect(wrapper.get('button').attributes('disabled')).toBeUndefined()
  })

  it('says when only the start of the document was read', async () => {
    const wrapper = mountUpload()
    const store = useDocumentStore()

    store.$patch({ filename: 'lang.pdf' })
    await wrapper.vm.$nextTick()
    expect(wrapper.text()).not.toContain('kun starten')

    store.$patch({ truncated: true })
    await wrapper.vm.$nextTick()
    expect(wrapper.text()).toContain('Dokument: lang.pdf – kun starten af dokumentet blev læst')
  })

  it('does nothing when the dialog is cancelled', async () => {
    const wrapper = mountUpload()
    Object.defineProperty(wrapper.get('input').element, 'files', { value: [] })
    await wrapper.get('input').trigger('change')

    expect(wrapper.emitted('upload')).toBeUndefined()
  })
})
