function luminance(color: string): number {
  const rgb = [1, 3, 5].map(i => Number.parseInt(color.slice(i, i + 2), 16) / 255)
  const [r = 0, g = 0, b = 0] = rgb.map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

export function brandForeground(color: string): string {
  return luminance(color) > 0.179 ? '#000000' : '#ffffff'
}

/** WCAG 2.1 contrast ratio between two hex colors (1..21). */
export function contrastRatio(a: string, b: string): number {
  const [light = 0, dark = 0] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (light + 0.05) / (dark + 0.05)
}

export function brandInk(color: string): string {
  return luminance(color) > 0.15 ? '#30252a' : color
}
