import { describe, expect, it } from 'vitest'

import { safeNextPath } from '../shared/lib/safe-next-path'

describe('safeNextPath', () => {
  it('keeps same-origin paths with their query string', () => {
    expect(safeNextPath('/oidc/authorize?client_id=abc&state=x')).toBe(
      '/oidc/authorize?client_id=abc&state=x',
    )
  })

  it('returns null when next is missing', () => {
    expect(safeNextPath(null)).toBeNull()
    expect(safeNextPath('')).toBeNull()
  })

  it.each([
    'https://evil.example',
    '//evil.example',
    '/\\evil.example',
    '\\/evil.example',
    '/\t/evil.example',
    '/\n/evil.example',
    '\t//evil.example',
    'javascript:alert(1)',
  ])('rejects %j, which would leave this origin', (next) => {
    expect(safeNextPath(next)).toBeNull()
  })
})
