import { describe, expect, it } from 'vitest'

import { changeColor } from '../heatmap-color'

describe('heatmap exchange bands', () => {
  it('normalizes color intensity by the exchange normal band', () => {
    expect(changeColor(7, 'HOSE')).toBe(changeColor(10, 'HNX'))
    expect(changeColor(10, 'HNX')).toBe(changeColor(15, 'UPCOM'))
    expect(changeColor(7, 'HNX')).not.toBe(changeColor(7, 'HOSE'))
    expect(changeColor(-7, 'HOSE')).toBe(changeColor(-10, 'HNX'))
  })

  it('keeps white text readable on every tile', () => {
    const channel = (value: number) => (value / 255 <= 0.04045 ? value / 255 / 12.92 : ((value / 255 + 0.055) / 1.055) ** 2.4)
    const luminance = (color: string) => {
      const [r, g, b] = color.startsWith('#')
        ? [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16))
        : color.match(/\d+/g)!.map(Number)
      return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
    }
    for (let change = -16; change <= 16; change += 0.1) {
      expect(1.05 / (luminance(changeColor(change, 'UPCOM')) + 0.05)).toBeGreaterThanOrEqual(4.5)
    }
  })
})
