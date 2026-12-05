// A guard is attached to the actual editable state, not to focus or dialog visibility.
export function useUnsavedChanges(isDirty: () => boolean, message = 'Несохранённые изменения будут потеряны. Продолжить?') {
  function canLeave() {
    return !isDirty() || window.confirm(message)
  }
  function beforeUnload(event: BeforeUnloadEvent) {
    if (!isDirty()) return
    event.preventDefault()
    event.returnValue = ''
  }
  onBeforeRouteLeave(canLeave)
  onMounted(() => window.addEventListener('beforeunload', beforeUnload))
  onBeforeUnmount(() => window.removeEventListener('beforeunload', beforeUnload))
  return canLeave
}
