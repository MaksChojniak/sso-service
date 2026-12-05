export interface DatabaseModelSummary {
  key: string
  label: string
  count: number
}

export interface DatabaseColumn {
  key: string
  label: string
}

export interface DatabaseFieldOption {
  value: string | number
  label: string
}

export interface DatabaseFormField {
  key: string
  label: string
  type: string
  required: boolean
  max_length: number | null
  initial: unknown
  choices?: DatabaseFieldOption[]
  options?: DatabaseFieldOption[]
}
