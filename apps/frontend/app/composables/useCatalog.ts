import type { PublicCatalog } from '#shared/types/catalog'
import { createPreviewDraft } from '#shared/utils/invitation-preview'
import type { ScenarioSettings } from '#shared/utils/recipient-flow'

export async function useCatalog() {
  const { data, error, refresh } = await useAsyncData<PublicCatalog>('public-catalog', () => $fetch('/internal/catalog'), { default: () => ({ categories: [], templates: [] }) })
  const categories = computed(() => data.value?.categories ?? [])
  const templates = computed(() => data.value?.templates ?? [])
  const draft = reactive(createPreviewDraft())
  const scenario = ref<ScenarioSettings>({ mode: 'greeting' })
  const matching = computed(() => templates.value.filter(item => item.category_id === draft.category))
  const selected = computed(() => matching.value.find(item => item.id === draft.templateId))
  function selectTemplate(id: string) {
    const template = templates.value.find(item => item.id === id)
    const category = categories.value.find(item => item.id === template?.category_id)
    if (!template || !category) return
    const { recipient, message } = draft
    Object.assign(draft, createPreviewDraft(template, category), { recipient, message })
    scenario.value = { mode: template.content.mode }
  }
  function selectCategory(id: string) {
    const template = templates.value.find(item => item.category_id === id)
    if (template) selectTemplate(template.id)
  }
  if (templates.value[0]) selectTemplate(templates.value[0].id)
  return { categories, templates, draft, scenario, matching, selected, selectCategory, selectTemplate, error, refresh }
}
