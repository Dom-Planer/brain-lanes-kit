import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Fill } from '../types'

const HIDDEN = 'hidden'

// The point where you want to run /pre-compact and compact, in tokens. Colours are measured against THIS,
// not against the model window: with a 1M window and COMPACT_AT of 400_000 the bar is yellow near 280k and red
// near 360k. Change this one number to move the thresholds (for example 700_000), then restart the app.
const COMPACT_AT = 400_000

// green under 50% of COMPACT_AT, light green to 70%, yellow to 90%, red above: [band background, text]
function colorsFor(tokens: number): [string, string] {
  const ratio = tokens / COMPACT_AT
  if (ratio < 0.5) return ['#bbf7d0', '#14532d']
  if (ratio < 0.7) return ['#d9f99d', '#365314']
  if (ratio < 0.9) return ['#fde68a', '#713f12']
  return ['#fecaca', '#7f1d1d']
}

const fill = atom({ plugin: 'context-band', key: 'fill' } as const, null)

async function refresh($: EngineInterface) {
  try {
    const { context } = await $.session.usage()
    const now: Fill | null = context.tokens === undefined ? null : { tokens: context.tokens, window: context.window }
    await update($, fill, () => now)
  } catch {
    // a missed refresh only leaves the band one step stale
  }
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'context-band', description: 'Show or hide the context usage band' })
    const ran = await next(e)
    await refresh($)

    return ran
  })

  on('command.run', { command: 'context-band' }, async $ => {
    const isHidden = !(await $.store.get(HIDDEN))
    await $.store.set(HIDDEN, isHidden)

    return { text: isHidden ? 'Context band hidden.' : 'Context band shown.' }
  })

  on('tool.call', async ($, e, next) => {
    const ran = await next(e)
    await refresh($)

    return ran
  })

  on('turn.complete', async ($, e, next) => {
    const ran = await next(e)
    await refresh($)

    return ran
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const now = await read($, fill)
    if (e.props.hasSurvey || now === null || (await $.store.get(HIDDEN))) {
      return next(e)
    }

    const { Box, Text } = $.ui.resolve(e)
    const k = Math.round(now.tokens / 1000)
    const pct = Math.round((now.tokens / now.window) * 100)
    const size = now.window >= 1_000_000 ? `${now.window / 1_000_000}M` : `${Math.round(now.window / 1000)}k`

    const [bg, fg] = colorsFor(now.tokens)

    return (
      <Box backgroundColor={bg} paddingX={1} flexGrow={1}>
        <Text color={fg} backgroundColor={bg}>
          Context {k}k / {size} · {pct}%
        </Text>
      </Box>
    )
  })
}
