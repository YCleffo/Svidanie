export interface MetricaStatus {
  configured: boolean
  vault_available: boolean
  client_id: string | null
  connected: boolean
  pending: boolean
  counter_id: string | null
  expires_at: string | null
  can_refresh: boolean
}
export interface MetricaCounter {
  id: number
  name: string
  site: string | null
  status: string | null
}
export interface MetricaReport {
  columns: string[]
  totals: (number | null)[]
  rows: { label: string, values: (number | null)[] }[]
  total_rows: number
  sampled: boolean
  sample_share: number | null
}
