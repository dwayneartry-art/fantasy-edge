// Fetches today's prices, price meter and injury flags straight from FPL into live.json, and says whether the forecasts need a full refresh.
// Usage: node pipeline/live.mjs <out file> [address of the live copy, used if FPL can't be reached]
import fs from 'node:fs'; import path from 'node:path'; import { createRequire } from 'node:module';
const A = path.join(import.meta.dirname, '../app'), [out, old] = process.argv.slice(2), req = createRequire(import.meta.url), D = JSON.parse(fs.readFileSync(path.join(A, 'data.json')));
const say = (k, v) => { console.log(`${k}=${v}`); if (process.env.GITHUB_OUTPUT) fs.appendFileSync(process.env.GITHUB_OUTPUT, `${k}=${v}\n`); };
const get = async u => { const r = await fetch(u, { headers: { 'user-agent': 'fantasy-edge (personal FPL helper)' }, signal: AbortSignal.timeout(30000) }); if (!r.ok) throw new Error(`${u} ${r.status}`); return r.json(); };
const num = (v, d = 0) => Number.isFinite(+v) ? +v : d;
export function build(b, at, built) {
  const ev = b.events || [], el = b.elements || []; if (el.length < 500 || ev.length !== 38) throw new Error('FPL data looks incomplete');
  const p = {}; for (const e of el) { if (!Number.isInteger(e.id) || !(e.now_cost >= 30 && e.now_cost <= 200) || !/^[adnisu]$/.test(e.status)) throw new Error(`FPL data looks wrong for player ${e.id}`); p[e.id] = [e.now_cost, num(e.cost_change_event), num(e.selected_by_percent), num(e.transfers_in_event), num(e.transfers_out_event), num(e.price_change_percent), e.status, e.chance_of_playing_next_round ?? null, String(e.news || '').slice(0, 200)]; }
  return { at, built, next: ev.find(x => x.is_next)?.id ?? null, p };
}
/* A full refresh is due when the forecasts are old, a new gameweek has begun, the news on a player people own has changed, or there are new betting odds. */
export function due(d, L, now = Date.now(), odds = null) {
  const h = (now - Date.parse(d.snap)) / 36e5, left = (Date.parse(d.events[d.next - 1]?.[1]) - now) / 36e5; if (L.next !== d.next) return 'new gameweek'; if (h > 8) return 'forecasts over 8 hours old'; if (left > 0 && left < 8 && h > 3) return 'deadline day'; if (odds && odds !== d.odds?.at && left > 0 && left < 72 && h > .5) return 'new betting odds';
  const n = d.players.filter(p => { const v = L.p[p.id]; return v && p.own >= 2 && (v[6] !== p.st || (v[7] ?? 100) !== (p.ch ?? 100)); }); return n.length && h > 1 ? 'news on ' + n.slice(0, 4).map(p => p.n).join(', ') : '';
}
/* the app must be able to plan with these numbers, or they are not published */
export function check(d, L) {
  const FE = req(path.join(A, 'engine.js')), FA = req(path.join(A, 'analysis.js')), c = structuredClone(d), ch = FA.applyLive(c, L); FE.init(c); FA.setHist(JSON.parse(fs.readFileSync(path.join(A, 'hist.json')))); const bad = c.players.filter(p => ![p.cost, p.pc, ...p.x, ...p.s].every(Number.isFinite)), miss = c.players.filter(p => !L.p[p.id]);
  if (bad.length) throw new Error(`bad numbers for ${bad[0].n}`); if (miss.length > 20) throw new Error(`${miss.length} players missing`); if (ch.price.some(([, a, b]) => Math.abs(a - b) > 10)) throw new Error('a price moved by more than £1.0m'); const s = FA.sample(), r = FA.analyse({ ids: s.ids, bank: s.bank, ft: 1, buy: {} }, { H: 3 }); if (r.fail || !r.options.length) throw new Error('no plan'); return ch;
}
if (process.argv[1] && fs.realpathSync(process.argv[1]) === fs.realpathSync(import.meta.filename)) {
  let L = null; for (let i = 0; i < 3 && !L; i++) try { L = build(await get('https://fantasy.premierleague.com/api/bootstrap-static/'), new Date().toISOString(), D.built); } catch (e) { console.log('FPL:', e.message); await new Promise(r => setTimeout(r, 4000)); }
  if (L) { const ch = check(D, L); fs.writeFileSync(out, JSON.stringify(L)); console.log(`${Object.keys(L.p).length} players, ${ch.price.length} prices and ${ch.flag.length} flags differ from the forecasts`); let odds = null; try { const o = JSON.parse(fs.readFileSync(path.join(A, '../odds/matches.json'))); if (Object.keys(o.next).length) odds = o.at; } catch {} const w = due(D, L, Date.now(), odds); say('full', !!w); if (w) console.log('Full refresh:', w); }
  else { say('full', false); if (old) try { const z = await get(old); check(D, z); z.built = D.built; fs.writeFileSync(out, JSON.stringify(z)); console.log('Kept the last live prices from', z.at); } catch (e) { console.log('No live prices this time:', e.message); } }
}
