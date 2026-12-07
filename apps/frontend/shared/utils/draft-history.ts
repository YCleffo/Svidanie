// Bounded in-memory history. JSON snapshots contain no files, credentials or PIN answers.
export class DraftHistory {
  private past: string[] = []
  private future: string[] = []
  private value = ''
  private lastGroup = ''
  private lastAt = 0

  get current() { return this.value }
  get canUndo() { return this.past.length > 0 }
  get canRedo() { return this.future.length > 0 }

  reset(value: string) {
    this.past = []; this.future = []; this.value = value; this.lastGroup = ''; this.lastAt = 0
  }

  record(value: string, group = '', now = Date.now()) {
    if (value === this.value) return
    if (!this.value) { this.reset(value); return }
    const coalesce = !!group && group === this.lastGroup && now - this.lastAt < 700 && this.future.length === 0
    if (!coalesce) {
      this.past.push(this.value)
      if (this.past.length > 50) this.past.shift()
    }
    this.value = value; this.future = []; this.lastGroup = group; this.lastAt = now
  }

  undo(): string | undefined {
    const previous = this.past.pop()
    if (previous === undefined) return
    this.future.push(this.value); this.value = previous; this.lastGroup = ''; this.lastAt = 0
    return previous
  }

  redo(): string | undefined {
    const next = this.future.pop()
    if (next === undefined) return
    this.past.push(this.value); this.value = next; this.lastGroup = ''; this.lastAt = 0
    return next
  }
}
