import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { classifyDocument } from '../../api/classifier'
import { useDocumentStore } from '../../stores/document'
import type { DocumentResult } from '../../types/kle'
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
  beforeEach(() => vi.mocked(classifyDocument).mockReset())

  it('accepts only PDF, DOCX and TXT', () => {
    expect(mountUpload().get('input').attributes('accept')).toBe('.pdf,.docx,.txt')
  })

  it('uploads the chosen file, disables the field meanwhile and shows its name', async () => {
    let finish!: (value: DocumentResult) => void
    vi.mocked(classifyDocument).mockReturnValue(new Promise((resolve) => (finish = resolve)))
    const wrapper = mountUpload()
    const file = new File(['carport'], 'byggesag.txt', { type: 'text/plain' })

    await choose(wrapper, file)
    expect(classifyDocument).toHaveBeenCalledWith(file, expect.any(AbortSignal))
    expect(wrapper.get('input').attributes('disabled')).toBeDefined()

    finish({
      filename: 'byggesag.txt',
      characters: 10,
      chunks: 1,
      truncated: false,
      suggestions: [],
      classification: null,
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Dokument: byggesag.txt')
    expect(wrapper.get('input').attributes('disabled')).toBeUndefined()
  })

  it('does nothing when the dialog is cancelled', async () => {
    const wrapper = mountUpload()
    Object.defineProperty(wrapper.get('input').element, 'files', { value: [] })
    await wrapper.get('input').trigger('change')

    expect(classifyDocument).not.toHaveBeenCalled()
    expect(useDocumentStore().filename).toBeNull()
  })
})
