export default defineNuxtPlugin(() => {
  function preventDrag(event: DragEvent) {
    const element = event.target instanceof Element ? event.target : null
    if (!element || element.closest('[draggable="true"], [contenteditable="true"]')) return
    if (element.closest('img, svg, .step-art, .cta-mascot, .recipient-occasion-art, .preview-sparkle, .card-ornaments, .envelope, .template-style-art, .ambient-layer, .ambient-burst')) {
      event.preventDefault()
    }
  }
  document.addEventListener('dragstart', preventDrag, true)
  if (import.meta.hot) import.meta.hot.dispose(() => document.removeEventListener('dragstart', preventDrag, true))
})