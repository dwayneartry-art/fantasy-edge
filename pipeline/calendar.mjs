// Writes every coming FPL deadline as a calendar people can subscribe to. Usage: node pipeline/calendar.mjs <data.json> <out.ics>
import fs from 'node:fs'; import path from 'node:path';
const z = d => new Date(d).toISOString().replace(/[-:]/g, '').replace(/\.\d+/, ''), txt = s => s.replace(/[\\;,]/g, m => '\\' + m).replace(/\n/g, '\\n');
const fold = l => { const out = []; while (Buffer.byteLength(l) > 73) { let n = 73; while (Buffer.byteLength(l.slice(0, n)) > 73) n--; out.push(l.slice(0, n)); l = ' ' + l.slice(n); } return [...out, l].join('\r\n'); };
export function calendar(events, now = Date.now(), url = 'https://dwayneartry-art.github.io/fantasy-edge/') {
  const alarm = (t, d) => ['BEGIN:VALARM', 'ACTION:DISPLAY', `TRIGGER:${t}`, `DESCRIPTION:${d}`, 'END:VALARM'];
  return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Fantasy Edge//FPL deadlines//EN', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', 'X-WR-CALNAME:FPL deadlines', 'X-WR-CALDESC:Every Fantasy Premier League deadline. Unofficial.', 'REFRESH-INTERVAL;VALUE=DURATION:PT12H', 'X-PUBLISHED-TTL:PT12H',
    ...events.filter(e => Date.parse(e[1]) > now - 7 * 864e5).flatMap(([g, d]) => ['BEGIN:VEVENT', `UID:gw${g}-2026-27@fantasy-edge`, `DTSTAMP:${z(now)}`, `DTSTART:${z(d)}`, `DTEND:${z(Date.parse(d) + 9e5)}`, `SUMMARY:FPL deadline: GW${g}`, `DESCRIPTION:${txt(`Your moves for this week: ${url}`)}`, `URL:${url}`, 'TRANSP:TRANSPARENT', ...alarm('-P1D', `FPL deadline tomorrow: GW${g}`), ...alarm('-PT90M', `FPL deadline in 90 minutes: GW${g}`), 'END:VEVENT']), 'END:VCALENDAR'].map(fold).join('\r\n') + '\r\n';
}
if (process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(import.meta.filename)) { const D = JSON.parse(fs.readFileSync(process.argv[2])); const t = calendar(D.events); fs.writeFileSync(process.argv[3], t); console.log(`${path.basename(process.argv[3])}: ${t.split('BEGIN:VEVENT').length - 1} deadlines`); }
