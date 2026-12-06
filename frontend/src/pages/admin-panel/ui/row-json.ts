import type { DatabaseColumn } from './types'

/** The visible fields of a database row as pretty-printed JSON, in column order. */
export function rowAsJson(row: Record<string, unknown>, columns: DatabaseColumn[]): string {
  const ordered = Object.fromEntries(columns.map(col => [col.key, row[col.key] ?? null]))
  return JSON.stringify(ordered, null, 2)
}
