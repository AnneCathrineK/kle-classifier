import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useClassificationStore } from '../../stores/classification'
import type { Classification, Recommendation } from '../../types/kle'
import RecommendationCard from '../RecommendationCard.vue'

vi.mock('../../api/classifier')

const result: Classification = {
  code: '02.34.02',
  title: 'Byggetilladelse',
  action: 'G01',
  action_title: 'Generelle sager',
  confidence: 'high',
  reason: 'Sagen er en ansøgning om byggetilladelse.',
  source: 'llm',
  alternatives: [
    {
      code: '02.34.24',
      main_group: 'Byggeri',
      group: 'Byggetilladelse og anmeldelse om byggearbejde',
      title: 'Byggearbejder der kan udføres uden byggetilladelse',
      score: 0.83,
    },
  ],
}

function mountCard(props: {
  result?: Recommendation | null
  loading?: boolean
  error?: string
  heading?: string
}) {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(RecommendationCard, {
    props: { result: null, ...props },
    global: { plugins: [pinia] },
  })
}

describe('RecommendationCard', () => {
  beforeEach(() => vi.clearAllMocks())

  it('shows the recommendation with its reason and alternatives', () => {
    const wrapper = mountCard({ result })

    expect(wrapper.text()).toContain('02.34.02 Byggetilladelse')
    expect(wrapper.text()).toContain('Handlingsfacet G01 Generelle sager')
    expect(wrapper.text()).toContain('Høj sikkerhed')
    expect(wrapper.text()).toContain('Sagen er en ansøgning om byggetilladelse.')
    expect(wrapper.get('.alternatives').text()).toContain('02.34.24')
    expect(wrapper.classes()).not.toContain('low')
    expect(wrapper.find('.warning').exists()).toBe(false)
  })

  it('selects the recommendation or an alternative', async () => {
    const wrapper = mountCard({ result })
    const classification = useClassificationStore()
    const buttons = wrapper.findAll('button')

    await buttons[0]!.trigger('click')
    expect(classification.selected?.code).toBe('02.34.02')

    await buttons[1]!.trigger('click')
    expect(classification.selected?.code).toBe('02.34.24')
  })

  it('warns when the model is unsure', () => {
    const wrapper = mountCard({ result: { ...result, confidence: 'low' } })

    expect(wrapper.classes()).toContain('low')
    expect(wrapper.text()).toContain('Lav sikkerhed')
    expect(wrapper.get('.warning').text()).toContain('Forslaget er usikkert')
  })

  it('says so when the result is only the top search result', () => {
    const wrapper = mountCard({
      result: { ...result, confidence: 'low', source: 'search', reason: 'Bedste match' },
    })

    expect(wrapper.get('.warning').text()).toContain('Sprogmodellen gav ikke et svar')
    expect(wrapper.text()).not.toContain('Bedste match') // the backend's generic reason
  })

  it('shows loading and error states', () => {
    expect(mountCard({ loading: true }).text()).toContain('Finder det bedste forslag')
    expect(mountCard({ error: 'Serverfejl (500)' }).get('[role="alert"]').text()).toBe(
      'Serverfejl (500)',
    )
  })

  it('shows a document result without a confidence label', () => {
    const wrapper = mountCard({
      result: { ...result, confidence: null, source: 'document', reason: 'Fundet i 2 af 3 dele.' },
      heading: 'Anbefalet KLE-emne for dokumentet',
    })

    expect(wrapper.get('h2').text()).toBe('Anbefalet KLE-emne for dokumentet')
    expect(wrapper.find('.confidence').exists()).toBe(false)
    expect(wrapper.text()).toContain('Fundet i 2 af 3 dele.')
    expect(wrapper.classes()).not.toContain('low')
  })
})
