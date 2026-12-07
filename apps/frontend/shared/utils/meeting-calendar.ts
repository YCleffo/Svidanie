import type { MeetingDetails } from '../types/invitations'

export type ReminderLead = 15 | 60 | 1440
export type CalendarZone = 'local' | number

export function offsetLabel(minutes: number) {
  const sign = minutes < 0 ? '-' : '+'
  const value = Math.abs(minutes)
  return sign + String(Math.floor(value / 60)).padStart(2, '0') + ':' + String(value % 60).padStart(2, '0')
}

export function meetingInstant(details: MeetingDetails, zone: CalendarZone) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(details.date) || !/^\d{2}:\d{2}$/.test(details.time)) return null
  const wall = details.date + 'T' + details.time + ':00'
  const utc = new Date(wall + 'Z')
  if (!Number.isFinite(utc.getTime()) || utc.toISOString().slice(0, 19) !== wall) return null
  const local = new Date(wall)
  const offset = zone === 'local' ? -local.getTimezoneOffset() : zone
  if (zone === 'local') {
    const roundtrip = new Date(local.getTime() + offset * 60000)
    if (!Number.isFinite(roundtrip.getTime()) || roundtrip.toISOString().slice(0, 19) !== wall) return null
    // Repeated wall times at a daylight-saving rollback require an explicit offset.
    for (const shift of [-120, -90, -60, -30, 30, 60, 90, 120]) {
      const other = new Date(local.getTime() + shift * 60000)
      const otherWall = new Date(other.getTime() - other.getTimezoneOffset() * 60000)
      if (otherWall.toISOString().slice(0, 19) === wall) return null
    }
  }
  if (!Number.isInteger(offset) || offset < -720 || offset > 840) return null
  const start = new Date(utc.getTime() - offset * 60000)
  return { start, offset, iso: wall + offsetLabel(offset) }
}

export function calendarDate(date: Date) {
  return date.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}Z$/, 'Z')
}
export function calendarEscape(value: string) {
  return Array.from(value).filter(char => { const code = char.charCodeAt(0); return code === 9 || code === 10 || code === 13 || (code >= 32 && code !== 127) }).join('').replace(/\\/g, '\\\\').replace(/\r\n|\r|\n/g, '\\n').replace(/;/g, '\\;').replace(/,/g, '\\,')
}
export function foldCalendarLine(line: string) {
  const encoder = new TextEncoder()
  let result = '', bytes = 0
  for (const char of line) {
    const length = encoder.encode(char).length
    if (bytes + length > 75) { result += '\r\n '; bytes = 1 }
    result += char
    bytes += length
  }
  return result
}
function place(details: MeetingDetails) { return details.place || details.location?.address || (details.location ? details.location.latitude + ', ' + details.location.longitude : '') }
export function calendarFile(details: MeetingDetails, start: Date, duration: number, lead: ReminderLead, uid: string, now = new Date()) {
  const end = new Date(start.getTime() + duration * 60000)
  return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Lovrenta//Meeting//RU', 'CALSCALE:GREGORIAN', 'BEGIN:VEVENT',
    'UID:' + calendarEscape(uid) + '@lovrenta', 'DTSTAMP:' + calendarDate(now), 'DTSTART:' + calendarDate(start), 'DTEND:' + calendarDate(end),
    'SUMMARY:Встреча', 'LOCATION:' + calendarEscape(place(details)), 'BEGIN:VALARM', 'ACTION:DISPLAY',
    'TRIGGER:-PT' + lead + 'M', 'DESCRIPTION:Напоминание о встрече', 'END:VALARM', 'END:VEVENT', 'END:VCALENDAR',
  ].map(foldCalendarLine).join('\r\n') + '\r\n'
}
export function googleCalendarUrl(details: MeetingDetails, start: Date, duration: number) {
  const query = new URLSearchParams({ action: 'TEMPLATE', text: 'Встреча', dates: calendarDate(start) + '/' + calendarDate(new Date(start.getTime() + duration * 60000)), location: place(details) })
  return 'https://calendar.google.com/calendar/render?' + query
}
