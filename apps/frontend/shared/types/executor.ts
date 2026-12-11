export type ExecutorType = 'ip' | 'company' | 'self_employed'
export type ExecutorField =
  | 'legal_name' | 'legal_short_name' | 'legal_type' | 'inn' | 'ogrn' | 'kpp'
  | 'legal_address' | 'postal_address' | 'email' | 'phone' | 'support'
  | 'support_telegram' | 'website' | 'tax_regime'
export type ExecutorInput = Record<Exclude<ExecutorField, 'legal_type'>, string | null> & {
  legal_type: ExecutorType | null
  revision: number
}
export interface ExecutorView extends ExecutorInput {
  required_fields: ExecutorField[]
  missing_fields: ExecutorField[]
  ready: boolean
  legal_types: Record<ExecutorType, string>
  required_by_type: Record<ExecutorType, ExecutorField[]>
}
