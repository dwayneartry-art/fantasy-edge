/* A small read-only helper for Fantasy Edge. FPL doesn't let other websites read it directly, so this passes on a few public pages and nothing else.
   It has no login, keeps no IDs, stores nothing and can't change a team. */
const SITES = ['https://dwayneartry-art.github.io', 'http://localhost:8341', 'http://localhost:8300'];
const N = '([1-9]\\d{0,9})', GW = '([1-9]|[12]\\d|3[0-8])', num = v => Number.isFinite(+v) ? +v : null, str = (s, n = 60) => String(s ?? '').slice(0, n);
/* each route: pattern, FPL's address, seconds to keep, and only the fields the app uses */
const ROUTES = [
  [`^/entry/${N}$`, ([i]) => `entry/${i}/`, 300, j => ({ id: num(j.id), team: str(j.name), points: num(j.summary_overall_points), rank: num(j.summary_overall_rank), gw: num(j.current_event), leagues: (j.leagues?.classic || []).filter(l => l.league_type === 'x').slice(0, 30).map(l => ({ id: num(l.id), name: str(l.name), rank: num(l.entry_rank) })) })],
  [`^/entry/${N}/history$`, ([i]) => `entry/${i}/history/`, 300, j => ({ current: (j.current || []).map(({ event, event_transfers, event_transfers_cost }) => ({ event, event_transfers, event_transfers_cost })), chips: (j.chips || []).map(({ name, event }) => ({ name, event })) })],
  [`^/entry/${N}/picks/${GW}$`, ([i, g]) => `entry/${i}/event/${g}/picks/`, 600, j => ({ chip: j.active_chip || '', hit: num(j.entry_history?.event_transfers_cost) || 0, bank: num(j.entry_history?.bank), points: num(j.entry_history?.points) || 0, before: (num(j.entry_history?.total_points) || 0) - (num(j.entry_history?.points) || 0) + (num(j.entry_history?.event_transfers_cost) || 0), picks: (j.picks || []).map(p => ({ element: num(p.element), position: num(p.position), is_captain: !!p.is_captain, is_vice_captain: !!p.is_vice_captain })) })],
  [`^/league/${N}$`, ([i]) => `leagues-classic/${i}/standings/`, 300, j => ({ id: num(j.league?.id), name: str(j.league?.name), more: !!j.standings?.has_next, teams: (j.standings?.results || []).slice(0, 50).map(r => ({ id: num(r.entry), team: str(r.entry_name), manager: str(r.player_name), rank: num(r.rank), total: num(r.total) })) })],
  [`^/entry/${N}/transfers$`, ([i]) => `entry/${i}/transfers/`, 600, j => (Array.isArray(j) ? j : []).slice(0, 400).map(t => ({ in: num(t.element_in), cost: num(t.element_in_cost), gw: num(t.event) }))],
  ['^/check$', () => 'bootstrap-static/', 60, j => ({ ok: true, v: 1, fpl: true, gw: num((j.events || []).find(e => e.is_current)?.id) })]
].map(([re, ...r]) => [new RegExp(re), ...r]);
export async function handle(req, ask = fetch) {
  const from = req.headers.get('origin'), head = { 'access-control-allow-origin': SITES.includes(from) ? from : SITES[0], vary: 'origin', 'x-content-type-options': 'nosniff' }, say = (b, status = 200, keep = 0) => new Response(JSON.stringify(b), { status, headers: { ...head, 'content-type': 'application/json', 'cache-control': keep ? `public, max-age=${keep}` : 'no-store' } });
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: { ...head, 'access-control-allow-methods': 'GET', 'access-control-max-age': '86400' } });
  if (req.method !== 'GET') return say({ error: 'Read only' }, 405); if (from && !SITES.includes(from)) return say({ error: 'This helper only works with Fantasy Edge' }, 403);
  const path = new URL(req.url).pathname.replace(/\/+$/, ''); if (!path) return say({ ok: true, v: 1, name: 'Fantasy Edge helper' });
  for (const [re, url, keep, pick] of ROUTES) {
    const m = path.match(re); if (!m) continue; let r, j;
    try { r = await ask('https://fantasy.premierleague.com/api/' + url(m.slice(1)), { headers: { accept: 'application/json', 'user-agent': 'fantasy-edge (personal FPL helper)' }, signal: AbortSignal.timeout(9000), cf: { cacheEverything: true, cacheTtlByStatus: { '200-299': keep, '400-599': 0 } } }); } catch { return say({ error: 'FPL did not respond' }, 504); }
    if (!r.ok) return say({ error: r.status === 404 ? 'Not found' : 'FPL is unavailable', status: r.status }, r.status === 404 ? 404 : 502);
    try { j = pick(await r.json()); } catch { return say({ error: 'FPL is updating' }, 503); } return say(j, 200, keep);
  }
  return say({ error: 'Not available' }, 404);
}
export default { fetch: req => handle(req) };
