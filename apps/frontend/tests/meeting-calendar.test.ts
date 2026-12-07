import { describe, expect, it } from 'vitest'
import { calendarFile, calendarDate, meetingInstant, googleCalendarUrl, foldCalendarLine } from '../shared/utils/meeting-calendar'

const details = { date: '2027-01-15', time: '18:30', place: 'Cafe, Hall;\\test\nEND:VEVENT', location: null }

describe('meeting calendar', () => {
  it('converts an explicit offset to UTC with date rollover', () => {
    const instant = meetingInstant(details, 180)!
    expect(instant.iso).toBe('2027-01-15T18:30:00+03:00')
    expect(calendarDate(instant.start)).toBe('20270115T153000Z')
    expect(meetingInstant({ ...details, time: '00:30' }, 180)?.start.toISOString()).toBe('2027-01-14T21:30:00.000Z')
    expect(meetingInstant({ ...details, date: '2027-02-31' }, 0)).toBeNull()
    expect(meetingInstant({ ...details, time: '24:00' }, 0)).toBeNull()
    expect(meetingInstant(details, 841)).toBeNull()
  })
  it('escapes user-supplied calendar text and includes an alarm', () => {
    const file = calendarFile(details, meetingInstant(details, 180)!.start, 60, 15, 'fixture', new Date('2026-12-01T00:00:00Z'))
    expect(file).toContain('DTSTART:20270115T153000Z\r\nDTEND:20270115T163000Z')
    expect(file).toContain('LOCATION:Cafe\\, Hall\\;\\\\test\\nEND:VEVENT')
    expect(file.split('\r\n').filter(line => line === 'END:VEVENT')).toHaveLength(1)
    expect(file).toContain('TRIGGER:-PT15M')
    expect(file).toContain('UID:fixture@lovrenta')
  })
  it('folds UTF-8 by bytes and builds an encoded external URL', () => {
    const value = 'LOCATION:' + 'Ж'.repeat(100)
    const folded = foldCalendarLine(value)
    expect(folded.replace(/\r\n /g, '')).toBe(value)
    expect(folded.split('\r\n').every(line => new TextEncoder().encode(line).length <= 75)).toBe(true)
    const url = new URL(googleCalendarUrl(details, meetingInstant(details, 180)!.start, 60))
    expect(url.origin).toBe('https://calendar.google.com')
    expect(url.searchParams.get('dates')).toBe('20270115T153000Z/20270115T163000Z')
    expect(url.searchParams.get('location')).toBe(details.place)
  })
})
