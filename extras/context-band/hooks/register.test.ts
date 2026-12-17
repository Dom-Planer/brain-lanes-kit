import { expect, test } from 'claude-code/testing'

const SURFACES = ['terminal', 'desktop'] as const
const PROPS = { hasSurvey: false, isWorking: false, maxRows: 10 }

test('shows tokens as a share of the model window, and the command hides it', async ($, on) => {
  on('session.usage', () => ({ value: { startedAt: 0, context: { tokens: 450_000, window: 1_000_000, percent: 45 }, rateLimits: [] } }) as never)
  const store = new Map<string, unknown>()
  on('store.get', (_$, e) => ({ value: store.get((e as { key: string }).key) }) as never)
  on('store.set', (_$, e) => {
    const { key, value } = e as { key: string; value: unknown }
    store.set(key, value)
    return { value: undefined } as never
  })
  on('turn.complete', () => ({ text: '' }))
  on('command.run', () => ({ text: '' }) as never)
  on('ui.render', () => ({ type: 'Box', props: {}, children: [] }) as never)

  await $.turn.complete({ reason: 'answer', answer: '' } as never)

  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ plugin: 'context-band', surface, component: 'AbovePrompt', props: PROPS })
    expect((await ui.find({ type: 'Text' }))?.text).toBe('Context 450k / 1M · 45%')
    await ui.unmount()
  }

  await $.command.run({ command: 'context-band', args: '' } as never)
  const ui = await $.ui.mount({ plugin: 'context-band', surface: 'desktop', component: 'AbovePrompt', props: PROPS })
  expect(await ui.find({ type: 'Text', text: /Context/ })).toBeUndefined()
})
