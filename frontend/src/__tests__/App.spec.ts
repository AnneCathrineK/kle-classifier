import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { describe, expect, it } from 'vitest'

import App from '../App.vue'

describe('App', () => {
  it('renders the suggestion field', () => {
    const wrapper = mount(App, { global: { plugins: [createPinia()] } })

    expect(wrapper.text()).toContain('KLE-forslag')
    expect(wrapper.find('input[role="combobox"]').exists()).toBe(true)
  })
})
