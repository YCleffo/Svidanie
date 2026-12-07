import type { Background } from './background'
import type { Theme } from './catalog'
import type { OpeningEffect } from '../utils/recipient-flow'

export interface PresetSettings {
  name: string
  template_id: string
  theme: Theme
  background: Background
  opening_effect: OpeningEffect
}

export interface VisualPreset extends PresetSettings {
  id: string
  updated_at: string
}
