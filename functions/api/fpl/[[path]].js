// Read-only pass-through for three public FPL pages. FPL sends no CORS headers, so the browser cannot call them directly.
// Nothing here signs in, stores an ID or changes a team.
const OK = [/^entry\/\d{1,9}$/, /^entry\/\d{1,9}\/history$/, /^entry\/\d{1,9}\/event\/([1-9]|[12]\d|3[0-8])\/picks$/];
const say = (status, message) => Response.json({ message }, { status, headers: { 'cache-control': 'no-store' } });
export async function onRequestGet({ params, waitUntil, request }) {
  const p = (params.path || []).join('/').replace(/\/+$/, ''); if (!OK.some(r => r.test(p))) return say(404, 'Not available');
  const key = new Request(new URL(request.url).origin + '/api/fpl/' + p), cache = globalThis.caches && caches.default, hit = cache && await cache.match(key); if (hit) return hit;
  let r; try { r = await fetch(`https://fantasy.premierleague.com/api/${p}/`, { headers: { accept: 'application/json', 'user-agent': 'fantasy-edge (personal companion app)' }, signal: AbortSignal.timeout(8000) }); } catch { return say(504, 'FPL did not respond'); }
  if (!r.ok) return say(r.status === 404 ? 404 : 502, r.status === 404 ? 'No such team' : 'FPL is unavailable');
  let j; try { j = await r.json(); } catch { return say(502, 'FPL is updating'); }
  // keep only what the app uses, so names and leagues never reach the browser cache
  const out = p.endsWith('picks') ? { active_chip: j.active_chip, picks: j.picks, entry_history: { bank: j.entry_history?.bank, value: j.entry_history?.value } } : p.endsWith('history') ? { current: (j.current || []).map(({ event, event_transfers }) => ({ event, event_transfers })), chips: j.chips || [] } : { name: j.name };
  const res = Response.json(out, { headers: { 'cache-control': 'public, max-age=300' } }); if (cache) waitUntil(cache.put(key, res.clone())); return res;
}
