// Live points while matches are on. Reads FPL every minute and keeps one small file, gw.json, on the `live` branch, which the app reads directly.
// Usage: node pipeline/matchday.mjs <folder that is a checkout of the live branch> [once]
//        node pipeline/matchday.mjs due     says whether a match is on or about to start
import fs from 'node:fs'; import path from 'node:path'; import { execFileSync } from 'node:child_process';
const API = 'https://fantasy.premierleague.com/api/', ROOT = path.join(import.meta.dirname, '..'), sleep = ms => new Promise(r => setTimeout(r, ms)), MIN = 6e4, int = v => Number.isFinite(+v) ? Math.trunc(+v) : 0;
const get = async u => { const r = await fetch(API + u, { headers: { 'user-agent': 'fantasy-edge (personal FPL helper)' }, signal: AbortSignal.timeout(20000) }); if (!r.ok) throw new Error(`${u} ${r.status}`); return r.json(); };
/* Bonus from the running bonus-point scores, by FPL's own tie rules: two level at the top get 3 each and the next gets 1; two level in second get 2 each and nobody gets 1. */
export function bonusOf(bps) {
  const a = bps.filter(x => x.value > 0).sort((x, y) => y.value - x.value), out = {}; let place = 1;
  while (place <= 3) { const top = a.filter(x => !(x.element in out)); if (!top.length) break; const same = top.filter(x => x.value === top[0].value); for (const x of same) out[x.element] = 4 - place; place += same.length; }
  return out;
}
/* minutes, goals, assists, clean sheet, goals conceded, saves, yellow, red, own goals, penalties saved, penalties missed, defensive points scored, bonus-point score */
const line = s => [s.minutes, s.goals_scored, s.assists, s.clean_sheets, s.goals_conceded, s.saves, s.yellow_cards, s.red_cards, s.own_goals, s.penalties_saved, s.penalties_missed, s.defensive_contribution ?? 0, s.bps].map(int);
export function build(boot, fixtures, live, forecast, at) {
  const ev = boot.events.find(e => e.is_current); if (!ev) return null; const fx = fixtures.filter(f => f.event === ev.id), team = Object.fromEntries(boot.elements.map(e => [e.id, e.team])); if (!fx.length || !Array.isArray(live.elements) || live.elements.length < 300) throw new Error('live data looks incomplete');
  const pb = {}, F = fx.map(f => { const st = k => { const s = (f.stats || []).find(x => x.identifier === k); return s ? [...s.h, ...s.a] : []; }, given = st('bonus').length > 0, b = f.started && !given ? bonusOf(st('bps')) : {}; for (const [i, v] of Object.entries(b)) pb[i] = (pb[i] || 0) + v; return [f.id, f.team_h, f.team_a, f.kickoff_time, f.finished ? 3 : f.finished_provisional ? 2 : f.started ? 1 : 0, int(f.minutes), f.team_h_score ?? null, f.team_a_score ?? null, given ? 1 : 0]; });
  const p = {}; for (const e of live.elements) { const s = e.stats, m = int(s.minutes), t = int(s.total_points); if (!Number.isInteger(e.id) || t < -20 || t > 60) throw new Error('live data looks wrong'); if (m || t || pb[e.id]) p[e.id] = [t, pb[e.id] || 0, int(s.bonus), ...line(s)]; }
  return { v: 1, gw: ev.id, at, done: !!(ev.finished && ev.data_checked), avg: int(ev.average_entry_score), top: int(ev.highest_score), fx: F, p, team: Object.fromEntries(Object.keys(p).map(i => [i, team[i]])), x: forecast || {} };
}
/* what we forecast for this gameweek, from the last forecast saved before its deadline */
function forecastOf(gw, deadline) {
  const d = path.join(ROOT, 'forecasts'), f = fs.existsSync(d) ? fs.readdirSync(d).filter(n => n.startsWith(`gw${gw}-`)).sort() : []; for (const n of f.reverse()) { const z = JSON.parse(fs.readFileSync(path.join(d, n))); if (Date.parse(z.savedAt) <= Date.parse(deadline)) { const i = z.columns.indexOf('id'), a = i < 0 ? 0 : i; return Object.fromEntries(z.players.filter(r => r[2] >= .3).map(r => [r[a], Math.round(r[2] * 10) / 10])); } } return {};
}
/* how long until there is something to watch: 0 means now */
export function wait(fx, now = Date.now()) {
  if (fx.some(f => f[4] === 1 || (f[4] === 0 && f[3] && Date.parse(f[3]) <= now && now - Date.parse(f[3]) < 4 * 36e5))) return 0; if (fx.some(f => f[4] === 2)) return 5 * MIN; /* waiting for the bonus to be confirmed */
  const n = fx.filter(f => f[4] === 0 && f[3]).map(f => Date.parse(f[3]) - now).filter(d => d > 0).sort((a, b) => a - b)[0]; return n ?? Infinity;
}
const git = (dir, ...a) => execFileSync('git', ['-C', dir, ...a], { stdio: ['ignore', 'pipe', 'pipe'] }).toString().trim();
if (process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(import.meta.filename)) {
  if (process.argv[2] === 'due') { let w = Infinity; try { const ev = (await get('bootstrap-static/')).events.find(e => e.is_current); if (ev) w = wait((await get(`fixtures/?event=${ev.id}`)).map(f => [f.id, f.team_h, f.team_a, f.kickoff_time, f.finished ? 3 : f.finished_provisional ? 2 : f.started ? 1 : 0])); } catch (e) { console.error(e.message); } console.log(w < 80 * MIN ? 'yes' : 'no'); process.exit(0); }
  const [dir, once] = process.argv.slice(2), file = path.join(dir, 'gw.json'), end = Date.now() + 330 * MIN; let sent = 0, fails = 0, more = true, sentAt = 0, last = fs.existsSync(file) ? fs.readFileSync(file, 'utf8') : '', fc = null, fcGw = 0;
  const same = (a, b) => { try { const x = JSON.parse(a), y = JSON.parse(b); delete x.at; delete y.at; return JSON.stringify(x) === JSON.stringify(y); } catch { return false; } };
  while (Date.now() < end) {
    let L = null; try { const boot = await get('bootstrap-static/'), ev = boot.events.find(e => e.is_current); if (!ev) { console.log('no gameweek yet'); break; } if (fcGw !== ev.id) { fc = forecastOf(ev.id, ev.deadline_time); fcGw = ev.id; console.log(`GW${ev.id}: forecasts for ${Object.keys(fc).length} players`); } const [fx, live] = await Promise.all([get(`fixtures/?event=${ev.id}`), get(`event/${ev.id}/live/`)]); L = build(boot, fx, live, fc, new Date().toISOString()); fails = 0; } catch (e) { console.log('FPL:', e.message); if (++fails > 20) break; }
    if (L) {
      const t = JSON.stringify(L); /* at half-time nothing changes, so check in every five minutes to show the scores are still being read */ if (!same(t, last) || wait(L.fx) === 0 && Date.now() - sentAt > 5 * MIN) { sentAt = Date.now(); fs.writeFileSync(file, t); last = t; if (git(dir, 'status', '--porcelain')) { git(dir, 'add', 'gw.json'); git(dir, 'commit', '-q', '--amend', '-m', `GW${L.gw} live ${L.at.slice(0, 16)}`); try { git(dir, 'push', '-q', '--force', 'origin', 'HEAD:live'); sent++; if (sent === 1 || sent % 20 === 0) console.log(`sent ${sent}, ${t.length} bytes, ${Object.keys(L.p).length} players`); } catch (e) { console.log('push:', String(e.stderr || e.message).slice(0, 200)); last = ''; } } }
      const w = wait(L.fx); if (once || w > 80 * MIN) { console.log(once ? 'once' : Number.isFinite(w) ? `next match in ${Math.round(w / MIN)} min` : 'no more matches'); more = false; break; }
      await sleep(w ? Math.min(w, 5 * MIN) : MIN);
    } else await sleep(MIN);
  }
  console.log(`finished, sent ${sent}`); if (process.env.GITHUB_OUTPUT) fs.appendFileSync(process.env.GITHUB_OUTPUT, `more=${more}\n`); /* stopped by the clock, not the fixtures: another run takes over */
}
