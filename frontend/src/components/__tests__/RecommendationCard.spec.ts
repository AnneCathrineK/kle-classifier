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
  loadingText?: string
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

  it('shows the recommendation with its handlingsfacet and alternatives', () => {
    const wrapper = mountCard({ result })

    expect(wrapper.get('.choice').text()).toContain('02.34.02 Byggetilladelse')
    expect(wrapper.get('.action').text()).toBe('Handlingsfacet G01 Generelle sager')
    expect(wrapper.get('.alternatives').text()).toContain('02.34.24')
    expect(wrapper.classes()).not.toContain('low')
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

  it('marks an unsure result', () => {
    expect(mountCard({ result: { ...result, confidence: 'low' } }).classes()).toContain('low')
    // The search's fallback when the LLM gave no answer is always low.
    const fallback = { ...result, confidence: 'low' as const, source: 'search' as const }
    expect(mountCard({ result: fallback }).classes()).toContain('low')
  })

  it('shows loading and error states', () => {
    expect(mountCard({ loading: true }).text()).toBe('Søger…')
    expect(mountCard({ loading: true, loadingText: 'Læser dokumentet…' }).text()).toBe(
      'Læser dokumentet…',
    )
    expect(mountCard({ error: 'Serverfejl (500)' }).get('[role="alert"]').text()).toBe(
      'Serverfejl (500)',
    )
  })

  it('shows a document result without a handlingsfacet or warning', () => {
    const wrapper = mountCard({
      result: { ...result, action: null, action_title: null, confidence: null, source: 'document' },
    })

    expect(wrapper.text()).toContain('02.34.02 Byggetilladelse')
    expect(wrapper.find('.action').exists()).toBe(false)
    expect(wrapper.classes()).not.toContain('low')
  })
})
