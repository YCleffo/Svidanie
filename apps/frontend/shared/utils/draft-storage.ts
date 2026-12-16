export const tabDraftKey = 'loventra:constructor-draft:v1'
export const guestClaimDraftKey = 'loventra:constructor-guest-claim:v1'
const devicePrefix = 'loventra:constructor-device:v1:'
export const draftMaxAge = 24 * 60 * 60 * 1000
export const guestClaimMaxAge = 15 * 60 * 1000

export function deviceDraftKey(scope: string) { return devicePrefix + scope }
export function freshDraft(updated: unknown, now = Date.now()) {
  return typeof updated === 'number' && Number.isFinite(updated) && now >= updated && now - updated <= draftMaxAge
}
export function freshGuestClaim(updated: unknown, now = Date.now()) {
  return typeof updated === 'number' && Number.isFinite(updated) && now >= updated && now - updated <= guestClaimMaxAge
}

export function pruneDeviceDrafts(storage: Storage, now = Date.now()) {
  for (const key of Array.from({ length: storage.length }, (_, i) => storage.key(i))) {
    if (!key?.startsWith(devicePrefix)) continue
    try {
      const value = JSON.parse(storage.getItem(key) ?? 'null')
      if (!value || key !== deviceDraftKey(value.scope) || !freshDraft(value.updated, now)) storage.removeItem(key)
    } catch { storage.removeItem(key) }
  }
}

export function clearCreatorRecovery(creatorId: string) {
  const scope = 'creator:' + creatorId
  try { localStorage.removeItem(deviceDraftKey(scope)) } catch { /* optional storage */ }
  try { localStorage.removeItem(guestClaimDraftKey) } catch { /* optional storage */ }
  try {
    const raw = sessionStorage.getItem(tabDraftKey)
    if (raw && JSON.parse(raw)?.scope === scope) sessionStorage.removeItem(tabDraftKey)
  } catch { /* optional storage */ }
}
