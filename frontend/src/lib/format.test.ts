import { describe, expect, it } from 'vitest'

import { formatDistance, formatKes, formatKesCompact, initials, isValidKenyanPhone } from './format'

// Intl puts a no-break space between KES and the number.
const plain = (text: string) => text.replace(/\u00a0/g, ' ')

describe('money', () => {
  it('turns cents into whole shillings', () => {
    expect(plain(formatKes(250_000))).toBe('Ksh 2,500')
  })

  it('shows a dash for a missing amount, but not for zero', () => {
    expect(formatKes(null)).toBe('—')
    expect(plain(formatKes(0))).toBe('Ksh 0')
  })

  it('shortens large amounts', () => {
    expect(formatKesCompact(4_500_000)).toBe('KES 45K')
    expect(formatKesCompact(120_000_000)).toBe('KES 1.2M')
  })
})

describe('Kenyan phone numbers', () => {
  it.each(['0712 345 678', '0112345678', '+254 712 345 678', '712345678'])('accepts %s', (phone) => {
    expect(isValidKenyanPhone(phone)).toBe(true)
  })

  it.each(['', '0812345678', '071234567', '+255712345678', 'abc'])('refuses %s', (phone) => {
    expect(isValidKenyanPhone(phone)).toBe(false)
  })
})

it('shows short distances in metres', () => {
  expect(formatDistance(0.35)).toBe('350 m away')
  expect(formatDistance(4.26)).toBe('4.3 km away')
  expect(formatDistance(null)).toBeNull()
})

it('makes initials from up to two names', () => {
  expect(initials('  wanjiru  kamau otieno')).toBe('WK')
  expect(initials(undefined)).toBe('?')
})
