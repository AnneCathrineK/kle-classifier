import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getSubject } from '../../api/classifier'
import type { SubjectDetail } from '../../types/kle'
import SubjectDetails from '../SubjectDetails.vue'

vi.mock('../../api/classifier')

const byggetilladelse: SubjectDetail = {
  code: '02.34.02',
  title: 'Byggetilladelse',
  breadcrumb: [
    { code: '02', title: 'Byggeri' },
    { code: '02.34', title: 'Byggetilladelse og anmeldelse om byggearbejde' },
    { code: '02.34.02', title: 'Byggetilladelse' },
  ],
  description: 'Emnet dækker sager om byggetilladelse.\nFærdigmelding placeres også her.',
}

function mountDetails(code: string) {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(SubjectDetails, { props: { code }, global: { plugins: [pinia] } })
}

describe('SubjectDetails', () => {
  beforeEach(() => {
    vi.mocked(getSubject).mockReset()
  })

  it('shows the breadcrumb and description', async () => {
    vi.mocked(getSubject).mockResolvedValue(byggetilladelse)
    const wrapper = mountDetails('02.34.02')
    await flushPromises()

    const crumbs = wrapper.findAll('.breadcrumb li').map((li) => li.text())
    expect(crumbs).toEqual([
      '02 Byggeri',
      '02.34 Byggetilladelse og anmeldelse om byggearbejde',
      '02.34.02 Byggetilladelse',
    ])
    expect(wrapper.get('.description').text()).toContain('Færdigmelding placeres også her.')
  })

  it('shows a loading message first', () => {
    vi.mocked(getSubject).mockReturnValue(new Promise(() => {}))
    const wrapper = mountDetails('02.34.02')

    expect(wrapper.text()).toContain('Henter beskrivelse…')
  })

  it('says so when KL has no description', async () => {
    vi.mocked(getSubject).mockResolvedValue({ ...byggetilladelse, description: '' })
    const wrapper = mountDetails('02.34.02')
    await flushPromises()

    expect(wrapper.text()).toContain('Ingen beskrivelse fra KL.')
  })

  it('shows the error message', async () => {
    vi.mocked(getSubject).mockRejectedValue(new Error('Ukendt KLE-kode: 99.99.99'))
    const wrapper = mountDetails('99.99.99')
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toBe('Ukendt KLE-kode: 99.99.99')
  })

  it('loads the new code when the prop changes', async () => {
    vi.mocked(getSubject).mockImplementation(async (code) => ({ ...byggetilladelse, code }))
    const wrapper = mountDetails('02.34.02')
    await flushPromises()

    await wrapper.setProps({ code: '02.34.24' })
    await flushPromises()

    expect(vi.mocked(getSubject).mock.calls.map((call) => call[0])).toEqual([
      '02.34.02',
      '02.34.24',
    ])
  })
})
