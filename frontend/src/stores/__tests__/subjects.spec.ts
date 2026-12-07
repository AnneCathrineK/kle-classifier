import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getSubject } from '../../api/classifier'
import type { SubjectDetail } from '../../types/kle'
import { useSubjectStore } from '../subjects'

vi.mock('../../api/classifier')

const byggetilladelse: SubjectDetail = {
  code: '02.34.02',
  title: 'Byggetilladelse',
  breadcrumb: [
    { code: '02', title: 'Byggeri' },
    { code: '02.34', title: 'Byggetilladelse og anmeldelse om byggearbejde' },
    { code: '02.34.02', title: 'Byggetilladelse' },
  ],
  description: 'Emnet dækker sager om byggetilladelse.',
}

describe('subject store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(getSubject).mockReset()
  })

  it('loads details once and serves them from the cache afterwards', async () => {
    vi.mocked(getSubject).mockResolvedValue(byggetilladelse)
    const store = useSubjectStore()

    await store.load('02.34.02')
    await store.load('02.34.02')

    expect(getSubject).toHaveBeenCalledTimes(1)
    expect(store.details['02.34.02']).toEqual(byggetilladelse)
    expect(store.loading['02.34.02']).toBeUndefined()
  })

  it('shares one request between simultaneous loads of the same code', async () => {
    vi.mocked(getSubject).mockResolvedValue(byggetilladelse)
    const store = useSubjectStore()

    const first = store.load('02.34.02')
    expect(store.loading['02.34.02']).toBe(true)
    await Promise.all([first, store.load('02.34.02')])

    expect(getSubject).toHaveBeenCalledTimes(1)
  })

  it('records an error and retries on the next load', async () => {
    vi.mocked(getSubject)
      .mockRejectedValueOnce(new Error('Ukendt KLE-kode: 02.34.02'))
      .mockResolvedValueOnce(byggetilladelse)
    const store = useSubjectStore()

    await store.load('02.34.02')
    expect(store.errors['02.34.02']).toBe('Ukendt KLE-kode: 02.34.02')

    await store.load('02.34.02')
    expect(store.errors['02.34.02']).toBeUndefined()
    expect(store.details['02.34.02']).toEqual(byggetilladelse)
  })
})
