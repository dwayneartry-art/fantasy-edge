// Started before midnight UK time, when FPL changes prices. Waits for the new prices to appear, then the workflow updates the app at once.
import fs from 'node:fs';
const uk = t => new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(t).split(':').map(Number), wait = ms => new Promise(r => setTimeout(r, ms));
export const toMidnight = t => { const [h, m] = uk(t); return h >= 22 ? (24 - h) * 60 - m : h < 2 ? 0 : null; };
if (process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(import.meta.filename)) {
  const say = v => { console.log('changed=' + v); if (process.env.GITHUB_OUTPUT) fs.appendFileSync(process.env.GITHUB_OUTPUT, `changed=${v}\n`); }, get = async () => { const r = await fetch('https://fantasy.premierleague.com/api/bootstrap-static/', { headers: { 'user-agent': 'fantasy-edge (personal FPL helper)' }, signal: AbortSignal.timeout(30000) }); if (!r.ok) throw new Error(r.status); return new Map((await r.json()).elements.map(e => [e.id, e.now_cost])); };
  const left = toMidnight(Date.now()); if (left == null) { say(false); process.exit(0); } const before = await get().catch(() => null), late = left === 0; console.log(`${left} minutes to go`); await wait(left * 6e4);
  /* most nights some prices move; if nothing has after 25 minutes, update anyway */
  if (!late) for (const end = Date.now() + 25 * 6e4; Date.now() < end; await wait(45000)) { const now = await get().catch(() => null); if (now && before) { const n = [...now].filter(([i, c]) => before.has(i) && before.get(i) !== c).length; if (n) { console.log(n + ' prices changed'); await wait(30000); break; } } }
  say(true);
}
