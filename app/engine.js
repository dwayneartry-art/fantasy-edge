/* Fantasy Edge engine: FPL rules, lineup, match simulation, transfer planning, chips, wildcard.
   Pure functions, no page code. Loaded by the page, by worker.js and by the tests. Prices are in tenths of £1m. */
(function (root, make) { const x = make(); if (typeof module === 'object' && module.exports) module.exports = x; else root.FE = x; })(typeof self !== 'undefined' ? self : this, function () {
  const POS = ['', 'GKP', 'DEF', 'MID', 'FWD'], NEED = [0, 2, 5, 5, 3], GOAL = [0, 10, 6, 5, 4], CS = [0, 4, 4, 1, 0], DCT = [0, 1e9, 10, 12, 12];
  let D, P, byPos, byTeam, FTCAP = 5, CLUB = 3;
  function init(data) {
    D = data; P = {}; byPos = [[], [], [], [], []]; byTeam = {}; FTCAP = data.rules.cap; CLUB = data.rules.club;
    let ix = 0; for (const p of data.players) { P[p.id] = p; p.ix = ix++; safety(p); byPos[p.p].push(p); (byTeam[p.t] ||= []).push(p); const r = p.ps < .98 ? p.sub / (1 - p.ps) : .5; p.any = p.x.map((_, h) => h === 0 ? p.ps + p.sub : Math.min(1, p.s[h] + (1 - p.s[h]) * Math.max(r, .3))); }
    return api;
  }
  /* ---------- safety ----------
     If nearly every top manager has a player and you don't, one big week from him costs you thousands of places. So keeping him is worth something beyond his
     forecast: a quarter of his usual week-to-week swing if 95% of them own him, nothing at 65% or less. The captain most of them choose gets up to 1 point,
     because over 46 past gameweeks, switching away from him for less than that gained nothing on average (pipeline/captain.py).
     These values steer the choice. They are never added to the points shown. */
  const ramp = (v, a, b) => Math.min(1, Math.max(0, (v - a) / (b - a)));
  function safety(p) {
    const t = p.tm; p.to = t ? (t[0] + t[2]) / 200 : Math.min(1, p.own * .0115); p.tc = t ? (t[1] + t[3]) / 200 : D.top ? 0 : p.own >= 60 ? .6 : 0;
    const on = h => ramp(p.s[h], .35, .7); p.sh = p.x.map((x, h) => .25 * (1.4 + .49 * x) * ramp(p.to, .65, .95) * on(h)); p.cs = p.x.map((x, h) => ramp(p.tc, .3, .7) * on(h));
  }
  const sum = (a, f) => { let s = 0; for (const x of a) s += f(x); return s; };

  /* ---------- rules ---------- */
  const sellPrice = (buy, now) => buy == null || now <= buy ? now : buy + Math.floor((now - buy) * D.rules.fee + 1e-9);
  const sellOf = (id, buy) => sellPrice(buy && buy[id], P[id].cost);
  function validSquad(ids) {
    const e = [], c = [0, 0, 0, 0, 0], t = {};
    if (new Set(ids).size !== ids.length) e.push('The same player appears twice.');
    for (const i of ids) { c[P[i].p]++; t[P[i].t] = (t[P[i].t] || 0) + 1; }
    for (let p = 1; p < 5; p++) if (c[p] !== NEED[p]) e.push(`Needs ${NEED[p]} ${POS[p]}, has ${c[p]}.`);
    for (const k in t) if (t[k] > CLUB) e.push(`${D.teams.find(x => x.id == k).n}: ${t[k]} players, the limit is ${CLUB}.`);
    return e;
  }
  function validXI(xi) { const c = [0, 0, 0, 0, 0]; for (const i of xi) c[P[i].p]++; return xi.length === 11 && c[1] === 1 && c[2] >= 3 && c[3] >= 2 && c[4] >= 1; }

  /* ---------- lineup: the best 11 is exact because the formation rules only set minimums ---------- */
  function lineup(ids, h = 0, val) {
    const v = val || (p => p.x[h]), g = [[], [], [], [], []];
    for (const i of ids) g[P[i].p].push(P[i]);
    for (let p = 1; p < 5; p++) g[p].sort((a, b) => v(b) - v(a));
    const xi = [g[1][0], ...g[2].slice(0, 3), ...g[3].slice(0, 2), ...g[4].slice(0, 1)], rest = [...g[2].slice(3), ...g[3].slice(2), ...g[4].slice(1)].sort((a, b) => v(b) - v(a));
    xi.push(...rest.slice(0, 4)); const bench = [g[1][1], ...rest.slice(4)].filter(Boolean), c = val || (p => p.x[h] + p.cs[h]), r = xi.slice().sort((a, b) => c(b) - c(a));
    return { xi: xi.map(p => p.id), bench: bench.map(p => p.id), cap: r[0].id, vc: r[1].id };
  }
  /* expected score of a chosen lineup: starters + captain (vice if the captain is absent) + likely automatic substitutes */
  function evLineup(L, h = 0, mult = 2, bb = false) {
    let s = 0, lam = 0; for (const i of L.xi) { const p = P[i]; s += p.x[h]; if (p.p > 1) lam += 1 - p.any[h]; }
    const c = P[L.cap], w = P[L.vc]; s += (mult - 1) * (c.x[h] + (1 - c.any[h]) * w.x[h]);
    const gk = L.bench.find(i => P[i].p === 1), out = L.bench.filter(i => P[i].p !== 1), e = Math.exp(-lam), q = [1 - e, 1 - e * (1 + lam), 1 - e * (1 + lam + lam * lam / 2)];
    if (bb) return s + sum(L.bench, i => P[i].x[h]);
    if (gk) s += (1 - P[L.xi.find(i => P[i].p === 1)].any[h]) * P[gk].x[h];
    out.forEach((i, k) => s += q[k] * P[i].x[h]); return s;
  }
  /* Without V: the same number as evLineup for the line-up the app would pick, with no allocation. With V (a style's values): the score the search aims for. */
  const _a = [new Float64Array(8), new Float64Array(8), new Float64Array(8), new Float64Array(8), new Float64Array(8)], _n = [0, 0, 0, 0, 0], _r = new Float64Array(16);
  const _q = [new Float64Array(8), new Float64Array(8), new Float64Array(8), new Float64Array(8), new Float64Array(8)], _rq = new Float64Array(16), _c = [0, 1, 2, 3, 4].map(() => new Float64Array(8)), _rc = new Float64Array(16);
  let _tp = new Uint8Array(0), _tv, _tc, _ta; /* one row per player, ten gameweeks wide: position, worth, worth as captain, chance he is absent */
  function fast(pl, h, V) {
    for (let p = 1; p < 5; p++) _n[p] = 0;
    for (let k = 0; k < pl.length; k++) { const p = pl[k], i = V ? p.ix * 10 + h : 0, z = V ? _tp[p.ix] : p.p, a = _a[z], q = _q[z], c = _c[z], x = V ? _tv[i] : p.x[h]; let j = _n[z]++; while (j > 0 && a[j - 1] < x) { a[j] = a[j - 1]; q[j] = q[j - 1]; c[j] = c[j - 1]; j--; } a[j] = x; q[j] = V ? _ta[i] : 1 - p.any[h]; c[j] = V ? _tc[i] : x + p.cs[h]; }
    let s = _a[1][0] + _q[1][0] * _a[1][1], top = _c[1][0], tq = _q[1][0], sec = -9, lam = 0, tv = V ? top : _a[1][0], sv = 0; /* captain chosen by c; counted at his forecast, or at c when the search is scoring by V */
    const see = (x, q, c) => { s += x; lam += q; const v = V ? c : x; if (c > top) { sec = top; sv = tv; top = c; tv = v; tq = q; } else if (c > sec) { sec = c; sv = v; } };
    let n = 0; for (let p = 2; p < 5; p++) { const m = p === 2 ? 3 : p === 3 ? 2 : 1, a = _a[p], q = _q[p], c = _c[p]; for (let k = 0; k < _n[p]; k++) if (k < m) see(a[k], q[k], c[k]); else { let j = n++; while (j > 0 && _r[j - 1] < a[k]) { _r[j] = _r[j - 1]; _rq[j] = _rq[j - 1]; _rc[j] = _rc[j - 1]; j--; } _r[j] = a[k]; _rq[j] = q[k]; _rc[j] = c[k]; } }
    for (let k = 0; k < 4; k++) see(_r[k], _rq[k], _rc[k]);
    s += tv + tq * sv; const e = Math.exp(-lam); return s + (1 - e) * _r[4] + (1 - e * (1 + lam)) * _r[5] + (1 - e * (1 + lam + lam * lam / 2)) * _r[6];
  }
  const horizon = (pl, a, b, V) => { let s = 0; for (let h = a; h < b; h++) s += fast(pl, h, V); return s; };

  /* ---------- simulation ---------- */
  function rng(seed) { let a = seed >>> 0; return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  const pois = (l, R) => { const L = Math.exp(-l); let k = 0, p = 1; do { k++; p *= R(); } while (p > L); return k - 1; };
  function nbTable(mu, k) { const t = []; let p = Math.pow(k / (k + mu), k), c = p; t.push(c); for (let i = 1; i < 34; i++) { p *= (k + i - 1) / i * mu / (k + mu); c += p; t.push(c); } return t; }
  /* plays every fixture of the next gameweek n times. Teammates share goals and clean sheets, opponents trade them, bonus is ranked within each match. */
  function simulate(n = 4000, seed = 19, want) {
    const R = rng(seed), out = {}, mins = {}, gw = D.next, gauss = () => Math.sqrt(-2 * Math.log(1 - R())) * Math.cos(6.283185307 * R());
    const tally = simulate.tally; const keep = want && new Set(want), teams = keep && new Set([...keep].map(i => P[i].t));
    for (const p of D.players) if (!keep || keep.has(p.id)) { out[p.id] = new Int8Array(n); mins[p.id] = new Uint8Array(n); }
    for (const f of D.fx.filter(f => f[0] === gw && (!teams || teams.has(f[1]) || teams.has(f[2])))) {
      const lam = [f[6], f[7]], A = [];
      [f[1], f[2]].forEach((t, s) => { for (const p of byTeam[t] || []) if (p.ps + p.sub > .015) { const fr = Math.max(p.xm, 1) / 90, nb = D.nb[POS[p.p]]; A.push({ p, s, g: p.eg / fr * (p.k ? p.k[0] : 1), a: p.ea / fr * (p.k ? p.k[1] : 1), full: Math.min(1, p.p90 / Math.max(p.p60, 1e-6)), t1: nb && nbTable(p.mudc * p.sm / 90, nb), t2: nb && nbTable(p.mudc * .4, nb), b: D.bps[POS[p.p]], o: out[p.id], m: mins[p.id] }); } });
      const M = A.length, on = new Float64Array(M), off = new Float64Array(M), G = new Int8Array(M), As = new Int8Array(M), GC = new Int8Array(M), pt = new Int16Array(M), bp = new Float64Array(M);
      for (let i = 0; i < n; i++) {
        for (let k = 0; k < M; k++) {
          const q = A[k], p = q.p, u = R(); G[k] = As[k] = GC[k] = 0;
          if (u < p.ps) { on[k] = 0; off[k] = R() < p.p60s ? (R() < q.full ? 90 : 60 + 29 * R()) : 20 + 39 * R(); }
          else if (u < p.ps + p.sub) { on[k] = 90 - Math.min(60, 3 + D.submin * 1.55 * R()); off[k] = 90; } else on[k] = off[k] = 99;
        }
        for (let s = 0; s < 2; s++) for (let g = pois(lam[s], R); g > 0; g--) {
          const m = 90 * R(); let w = 0, wa = 0; for (let k = 0; k < M; k++) if (on[k] <= m && off[k] >= m) { if (A[k].s === s) { w += A[k].g; wa += A[k].a; } else GC[k]++; }
          let r = R() * Math.max(w, lam[s]), sc = -1; for (let k = 0; k < M; k++) if (A[k].s === s && on[k] <= m && off[k] >= m) { r -= A[k].g; if (r < 0) { sc = k; G[k]++; break; } }
          r = R() * Math.max(wa, lam[s]); for (let k = 0; k < M; k++) if (A[k].s === s && on[k] <= m && off[k] >= m) { r -= A[k].a; if (r < 0) { if (k !== sc) As[k]++; break; } }
        }
        let b1 = -1, b2 = -1, b3 = -1;
        for (let k = 0; k < M; k++) {
          const q = A[k], p = q.p, mn = off[k] - on[k]; bp[k] = -99; pt[k] = 0; if (mn <= 0) continue; const o = p.p, l = mn >= 60; let x = l ? 2 : 1, dc = 0, sv = 0; const cs = l && GC[k] === 0;
          x += G[k] * GOAL[o] + As[k] * 3 + (cs ? CS[o] : 0); if (o < 3) x -= GC[k] >> 1;
          if (o > 1) { const T = l ? q.t1 : q.t2, u = R(); while (dc < 33 && T[dc] < u) dc++; if (dc >= DCT[o]) x += 2; } else { sv = pois(p.sv * mn / Math.max(p.xm, 1), R); x += Math.floor(sv / 3); }
          if (R() < p.yr * mn / 90) x -= 1; if (R() < .003 * mn / 90) x -= 3;
          pt[k] = x; const b = q.b; bp[k] = b[0] * mn / 90 + (l ? b[1] : 0) + b[2] * G[k] + b[3] * As[k] + (cs ? b[4] : 0) + b[5] * GC[k] + b[6] * dc + b[7] * sv + p.bb * mn / 90 + b[8] * .85 * gauss();
          if (b1 < 0 || bp[k] > bp[b1]) { b3 = b2; b2 = b1; b1 = k; } else if (b2 < 0 || bp[k] > bp[b2]) { b3 = b2; b2 = k; } else if (b3 < 0 || bp[k] > bp[b3]) b3 = k;
        }
        if (tally) for (let k = 0; k < M; k++) if (off[k] > on[k]) { const t = tally[A[k].p.id] ||= [0, 0, 0, 0, 0, 0]; t[0] += G[k]; t[1] += As[k]; t[2] += off[k] - on[k] >= 60 && GC[k] === 0 ? 1 : 0; t[3] += k === b1 ? 3 : k === b2 ? 2 : k === b3 ? 1 : 0; t[4] += off[k] - on[k]; t[5] += off[k] - on[k] >= 60 ? 1 : 0; }
        if (b1 >= 0) pt[b1] += 3; if (b2 >= 0) pt[b2] += 2; if (b3 >= 0) pt[b3] += 1;
        for (let k = 0; k < M; k++) if (A[k].o && off[k] > on[k]) { A[k].o[i] = pt[k]; A[k].m[i] = Math.max(1, off[k] - on[k]); }
      }
    }
    return { n, pts: out, mins };
  }
  /* official scoring of a picked team: captain, vice, automatic substitutions in bench order */
  function scoreTeam(L, S, chip) {
    const o = new Int16Array(S.n), xi = L.xi, bench = L.bench;
    for (let i = 0; i < S.n; i++) {
      const c = [0, 0, 0, 0, 0]; let s = 0; const miss = [];
      for (const id of xi) { c[P[id].p]++; if (S.mins[id][i]) s += S.pts[id][i]; else miss.push(id); }
      if (chip === 'bboost') for (const id of bench) s += S.pts[id][i];
      else for (const b of bench) { if (!miss.length) break; if (!S.mins[b][i]) continue; const pb = P[b].p; for (let k = 0; k < miss.length; k++) { const pm = P[miss[k]].p; if ((pb === 1) !== (pm === 1)) continue; if (pb !== 1) { c[pm]--; c[pb]++; if (c[2] < 3 || c[3] < 2 || c[4] < 1) { c[pm]++; c[pb]--; continue; } } s += S.pts[b][i]; miss.splice(k, 1); break; } }
      const x = chip === '3xc' ? 2 : 1; s += x * (S.mins[L.cap][i] ? S.pts[L.cap][i] : S.mins[L.vc][i] ? S.pts[L.vc][i] : 0); o[i] = s;
    }
    return o;
  }
  function dist(a) { const s = Array.from(a).sort((x, y) => x - y), n = s.length, q = p => s[Math.min(n - 1, Math.floor(p * n))], ge = v => { let k = 0; for (const x of s) if (x >= v) k++; return k / n; }, c = {}; let mode = 0, best = -1; for (const x of s) { c[x] = (c[x] || 0) + 1; if (c[x] > best) { best = c[x]; mode = x; } } return { mean: sum(s, x => x) / n, p10: q(.1), p25: q(.25), med: q(.5), p75: q(.75), p90: q(.9), mode, ge, counts: c, n }; }

  /* ---------- transfers ---------- */
  const STYLE = {
    points: p => p.x, safe: p => p.x.map((x, h) => x * (.55 + .5 * p.s[h] * p.p60s)), upside: p => p.x.map(x => x + 6 * (p.q ? p.q[2] : 0) - .3),
    differential: p => p.x.map(x => x * (p.own < 5 ? 1.22 : p.own < 10 ? 1.15 : p.own < 20 ? 1 : .9))
  };
  STYLE.pure = STYLE.points; const CARE = { points: 1, safe: 1.5, template: 1.5, upside: 0, differential: 0, pure: 0 }; /* how much safety counts in each style */
  STYLE.template = p => p.x.map(x => x * (1 + Math.min(p.own, 50) * .006));
  /* what each player is worth to the search, in flat tables because it reads them millions of times. Every search fills them afresh. */
  const values = s => { const k = CARE[s]; if (_tp.length !== D.players.length) { const n = D.players.length; _tp = new Uint8Array(n); _tv = new Float64Array(n * 10); _tc = new Float64Array(n * 10); _ta = new Float64Array(n * 10); } for (const p of D.players) { const v = STYLE[s](p); _tp[p.ix] = p.p; p.v = k ? v.map((x, h) => x + k * p.sh[h]) : v; for (let h = 0; h < v.length && h < 10; h++) { const i = p.ix * 10 + h; _tv[i] = p.v[h]; _tc[i] = v[h] + k * p.cs[h]; _ta[i] = 1 - p.any[h]; } } return s; };
  /* what it would cost in safety, over n gameweeks from h, to be without him: the value of owning him and of captaining him where that applies */
  const guard = (id, h = 0, n = 5) => { let t = 0; for (let k = h; k < Math.min(h + n, D.hz); k++) t += P[id].sh[k] + P[id].cs[k]; return t; };
  const FTV = 1.2; /* what one saved transfer is assumed to be worth, in points */
  function plan(o) {
    const H = Math.min(o.H || 5, D.hz), V = values(o.style || 'points'), lock = new Set(o.lock || []), ban = new Set(o.ban || []), want = o.want || {}, minBank = o.minBank || 0, K = o.K || 9, B = o.beam || 32, L0 = o.first || 30, maxHit = o.maxHit ?? 8, maxT = o.maxT ?? 3, CASH = o.cashRate ?? .03, CN = o.cashN ?? 20;
    const xs = (p, h) => { let s = 0; const v = V ? p.v : p.x; for (let k = h; k < H; k++) s += v[k]; return s; };
    /* each squad gets a number that is the same whatever order its players are in, so repeats are spotted quickly */
    const rk = rng(77), hk = {}; for (const i in P) hk[i] = Math.floor(rk() * 2 ** 44); const sig = pl => { let t = 0; for (const p of pl) t += hk[p.id]; return t; };
    const clubs = o.clubs && o.clubs.length ? new Set(o.clubs) : null, wantIds = new Set(Object.keys(want).map(Number)), sell = new Set(o.sell || []), buy = { ...(o.buy || {}) }; for (const i of sell) { lock.delete(i); ban.add(i); }
    let F = [{ pl: o.ids.map(i => P[i]), bank: o.bank, ft: o.ft, score: 0, wk: [], buy, bought: {} }]; const lists = [];
    for (let h = 0; h < H; h++) lists.push([0, 1, 2, 3, 4].map(p => byPos[p].filter(x => !ban.has(x.id) && (x.x[h] > .8 || wantIds.has(x.id)) && (!clubs || clubs.has(x.t) || wantIds.has(x.id))).map(x => [xs(x, h), x]).sort((a, b) => b[0] - a[0]).map(x => x[1])));
    const due = (s, h) => [...wantIds].filter(i => want[i] <= h && !s.pl.some(p => p.id === i));
    const short = (s, h) => { let z = 0; for (const i of wantIds) { if (want[i] < h || s.pl.some(p => p.id === i)) continue; const q = P[i]; let m = 0; for (const p of s.pl) if (p.p === q.p && !lock.has(p.id) && !wantIds.has(p.id)) m = Math.max(m, sellPrice((s.buy || s.from.buy)[p.id], p.cost)); z += Math.max(0, q.cost - s.bank - m) * 1.5; } return z; };
    function swaps(s, h, need) {
      const cl = {}, r = [], base = s.pl, k0 = s.key ?? (s.key = sig(base)); for (const p of base) cl[p.t] = (cl[p.t] || 0) + 1; const inSq = new Set(base.map(p => p.id));
      for (let k = 0; k < 15; k++) {
        const out = base[k]; if (h === 0 && !need.length && sell.size && !sell.has(out.id) && base.some(p => sell.has(p.id))) continue; /* must-sells go first */ if (lock.has(out.id) || wantIds.has(out.id) || s.bought[out.id] === h) continue; const cash = s.bank + sellPrice(s.buy[out.id], out.cost) - minBank; let c = 0;
        /* players who must come in now; if money is short, also cheaper swaps elsewhere that free it */
        const must = need.map(i => P[i]).filter(p => p.p === out.p), L = need.length ? [...must, ...lists[h][out.p].filter(q => q.cost < out.cost)] : lists[h][out.p];
        for (const q of L) { if (c >= K) break; if (inSq.has(q.id) || q.cost > cash || (q.t !== out.t && (cl[q.t] || 0) >= CLUB)) continue; if (s.sold && s.sold[q.id] === h) continue; if (wantIds.has(q.id) && want[q.id] > h && !need.length) continue; c++; const key = k0 - hk[out.id] + hk[q.id], pl = base.slice(); pl[k] = q; let f = val.get(key); if (f === undefined) val.set(key, f = horizon(pl, h, H, V)); r.push({ pl, key, from: s, out: out.id, in: q.id, inCost: q.cost, h, bank: cash - q.cost + minBank, f }); }
      }
      return r;
    }
    /* fill in the history only for the squads worth keeping */
    const full = c => { const s = c.from; if (!s) return c; c.ft = s.ft; c.score = s.score; c.wk = s.wk; c.buy = { ...s.buy, [c.in]: c.inCost }; c.bought = { ...s.bought, [c.in]: c.h }; c.sold = { ...(s.sold || {}), [c.out]: c.h }; c.mv = [...(s.mv || []), [c.out, c.in]]; c.from = null; return c; };
    let val = new Map();
    for (let h = 0; h < H; h++) {
      const N = [], seen = new Set(); val = new Map();
      /* fewest swaps still needed: one swap can bring in a must-buy and send out a must-sell of the same position */
      const left = (x, h) => { const a = [0, 0, 0, 0, 0], b = [0, 0, 0, 0, 0]; for (const i of due(x, h)) a[P[i.id ?? i].p]++; if (h === 0 && sell.size) for (const p of x.pl) if (sell.has(p.id)) b[p.p]++; return a.reduce((t, v, k) => t + Math.max(v, b[k]), 0); };
      const close = (s, n) => { if (o.n0 != null && h === 0 && n !== o.n0) return; if (due(s, h).length || h === 0 && sell.size && s.pl.some(p => sell.has(p.id))) return; const hit = 4 * Math.max(0, n - s.ft); if (h > 0 && hit > 0 && !o.futureHits) return; if (hit > maxHit) return; const e = fast(s.pl, h, V), t = { pl: s.pl, key: s.key, bank: s.bank, ft: Math.min(FTCAP, Math.max(0, s.ft - n) + 1), buy: s.buy, bought: s.bought, score: s.score + e - hit, wk: [...s.wk, { h, mv: s.mv || [], hit, ev: null, bank: s.bank, ids: s.pl.map(p => p.id), ft: s.ft, n }] }; const kk = (t.key ?? (t.key = sig(t.pl))) + '|' + t.ft + '|' + t.bank; if (seen.has(kk)) return; seen.add(kk); t.rank = t.score + horizon(t.pl, h + 1, H, V) + FTV * t.ft - short(t, h + 1); N.push(t); };
      for (const s of F) {
        s.mv = []; s.sold = null; close(s, 0); let L = [s]; const cap = Math.min(maxT, o.n0 != null && h === 0 ? o.n0 : 9, s.ft + (h === 0 || o.futureHits ? Math.floor(maxHit / 4) : 0));
        for (let n = 1; n <= cap; n++) { const C = []; for (const c of L) { const need = due(c, h); for (const x of swaps(c, h, need)) { /* enough moves must be left for everyone still to come in or go out */ if ((need.length || sell.size && h === 0) && left(x, h) > cap - n) continue; C.push(x); } } const u = new Set(); L = []; const take = (rate, m) => { for (const c of C) c.v = c.f - (wantIds.size ? short(c, h) : 0) + rate * c.bank; C.sort((a, b) => b.v - a.v); let t = 0; for (const c of C) { if (t >= m) break; if (u.has(c.key)) continue; u.add(c.key); L.push(full(c)); t++; } };
          take(0, h === 0 ? L0 : 6); /* the best as they stand, then the best once the money left over is spent well */ if (h === 0 && CN) { take(CASH * H, CN); take(CASH * 2 * H, CN >> 1); } for (const c of L) close(c, n); if (!L.length) break; }
      }
      N.sort((a, b) => b.rank - a.rank); F = N.slice(0, h === 0 ? B * 2 : B); if (!F.length) return null;
    }
    /* real forecast points, worked out only for the plans that are returned */
    const real = x => sum(x.wk, w => (w.ev ??= fast(w.ids.map(i => P[i]), w.h)) - w.hit);
    F.sort((a, b) => b.rank - a.rank); const b = F[0], net = real(b); return { weeks: b.wk, net, hits: sum(b.wk, w => w.hit), gross: net + sum(b.wk, w => w.hit), ft: b.ft, H, rank: b.rank, alt: F.slice(1, 6).map(x => ({ weeks: x.wk, net: real(x) })),
      /* the best plan for each different set of moves this week, so near-ties can be shown */ firsts: (() => { const m = new Map(); for (const x of F) { const k = [0, 1].map(k => x.wk[0].mv.map(m => m[k]).sort((a, b) => a - b).join()).join('>'); if (!m.has(k) && m.size < 6) m.set(k, { weeks: x.wk, net: real(x), rank: x.rank, ft: x.ft, hits: sum(x.wk, w => w.hit), gross: real(x) + sum(x.wk, w => w.hit), H }); } return [...m.values()].slice(0, 6); })() };
  }

  /* ---------- best 15 from scratch (Wildcard and Free Hit) ---------- */
  function build(o) {
    const a = o.from || 0, b = Math.min(D.hz, a + (o.H || 5)), lock = (o.lock || []).map(i => P[i]), ban = new Set(o.ban || []), V = values(o.style || 'points'), budget = o.budget;
    const tot = p => { let s = 0; const v = V ? p.v : p.x; for (let h = a; h < b; h++) s += v[h]; return s; }, T = {}; for (const p of D.players) T[p.id] = tot(p);
    const bw = o.bench ?? 0, obj = pl => { let s = horizon(pl, a, b, V); if (bw) s += bw * sum(pl, p => T[p.id]); return s; };
    const pool = [0, 1, 2, 3, 4].map(k => { const c = byPos[k].filter(p => !ban.has(p.id) && (o.maxOwn == null || p.own <= o.maxOwn || lock.includes(p)) && (T[p.id] > .8 * (b - a) || p.cost <= 45)).sort((x, y) => T[y.id] - T[x.id]), r = []; for (const p of c) { if (r.filter(q => q.cost <= p.cost).length < NEED[k] + 3) r.push(p); } return r; });
    const cost = pl => sum(pl, p => p.cost), okClub = pl => { const c = {}; for (const p of pl) if ((c[p.t] = (c[p.t] || 0) + 1) > CLUB) return false; return true; };
    const minBy = [0, 1, 2, 3, 4].map(k => k ? Math.min(...byPos[k].filter(p => !ban.has(p.id)).map(p => p.cost)) : 0);
    function seedSquad(l, bf) {
      const pl = lock.slice(), c = [0, 0, 0, 0, 0], cl = {}; for (const p of pl) { c[p.p]++; cl[p.t] = (cl[p.t] || 0) + 1; }
      const starters = [0, 1, 4, 4, 2], all = pool.flat().map(p => [T[p.id] - l * p.cost, p]).sort((x, y) => y[0] - x[0]);
      for (const [, p] of all) if (!pl.includes(p) && c[p.p] < Math.max(starters[p.p]) && (cl[p.t] || 0) < CLUB) { pl.push(p); c[p.p]++; cl[p.t] = (cl[p.t] || 0) + 1; }
      const cheap = pool.flat().concat(D.players.filter(p => p.cost <= 45 && !ban.has(p.id) && p.st !== 'u')).map(p => [T[p.id] * bf - p.cost, p]).sort((x, y) => y[0] - x[0]);
      for (const [, p] of cheap) if (!pl.includes(p) && c[p.p] < NEED[p.p] && (cl[p.t] || 0) < CLUB) { pl.push(p); c[p.p]++; cl[p.t] = (cl[p.t] || 0) + 1; }
      return pl;
    }
    let best = null, bs = -1e9; const tried = new Set(), locked = new Set(lock.map(p => p.id));
    const starts = []; for (const l of [0, .02, .05, .09, .14, .2, .28, .4, .6]) for (const bf of [.2, .8, 2]) { const s = seedSquad(l * (b - a) / 5, bf); if (s.length === 15 && cost(s) <= budget && okClub(s)) { const k = s.map(p => p.id).sort((x, y) => x - y).join(); if (!tried.has(k)) { tried.add(k); starts.push([obj(s), s]); } } }
    starts.sort((x, y) => y[0] - x[0]);
    for (const [, s0] of starts.slice(0, o.starts || 4)) {
      let s = s0, v = obj(s), go = true;
      while (go) {
        go = false; let bv = v + 1e-6, bn = null, c0 = cost(s), S = new Set(s.map(p => p.id));
        for (let i = 0; i < 15; i++) { if (locked.has(s[i].id)) continue; for (const q of pool[s[i].p]) { if (S.has(q.id) || c0 - s[i].cost + q.cost > budget) continue; const t = s.slice(); t[i] = q; if (!okClub(t)) continue; const w = obj(t); if (w > bv) { bv = w; bn = t; } } }
        if (!bn) for (let i = 0; i < 14; i++) { if (locked.has(s[i].id)) continue; for (let j = i + 1; j < 15; j++) { if (locked.has(s[j].id)) continue; const cash = budget - c0 + s[i].cost + s[j].cost, base = T[s[i].id] + T[s[j].id]; for (const q of pool[s[i].p]) { if (S.has(q.id) || q.cost > cash) continue; for (const r of pool[s[j].p]) { if (r === q || S.has(r.id) || q.cost + r.cost > cash || T[q.id] + T[r.id] < base - 3) continue; const t = s.slice(); t[i] = q; t[j] = r; if (!okClub(t)) continue; const w = obj(t); if (w > bv) { bv = w; bn = t; } } } } }
        if (bn) { s = bn; v = bv; go = true; }
      }
      if (v > bs) { bs = v; best = s; }
    }
    if (!best) return null; const ids = best.map(p => p.id); let ev = 0; for (let h = a; h < b; h++) ev += fast(best, h); return { ids, cost: cost(best), left: budget - cost(best), ev, H: b - a };
  }

  /* ---------- chips ---------- */
  function chips(o, H = 5) {
    const ids = o.ids, r = { weeks: [] }, budget = o.bank + sum(ids, i => sellOf(i, o.buy)); const base = plan({ ...o, H, maxHit: 0, beam: 8 }), sq = h => base ? base.weeks[h].ids : ids; r.budget = budget; r.base = base;
    for (let h = 0; h < Math.min(H, D.hz); h++) { const L = lineup(sq(h), h), e = evLineup(L, h), c = P[L.cap], fh = build({ budget, from: h, H: 1, starts: 2, ban: o.ban }); r.weeks.push({ h, ev: e, tc: c.x[h] + (1 - c.any[h]) * P[L.vc].x[h], cap: L.cap, bb: evLineup(L, h, 2, true) - e, bench: L.bench, fh: fh ? fh.ev - e : 0, fhIds: fh && fh.ids }); }
    const wc = build({ budget, H, starts: 3, bench: .04, ban: o.ban, lock: o.wcLock }); if (wc) { const p2 = plan({ ...o, ids: wc.ids, bank: budget - wc.cost, buy: {}, H, n0: 0, maxHit: 0, beam: 6 }); r.wc = { ids: wc.ids, left: wc.left, gain: (p2 ? p2.net : wc.ev) - base.net, week1: p2 ? p2.weeks[0].ev - base.weeks[0].ev : 0 }; }
    /* Wildcard now against waiting: keep the current squad (free transfers only) until week k, then rebuild. A later wildcard uses the second set. */
    r.wait = [0, 1, 2, 3].filter(k => k < H).map(k => { if (!k) return { k, total: r.wc ? base.net + r.wc.gain : 0 }; const b = build({ budget, from: k, H: H - k, starts: 2, bench: .04, ban: o.ban }); return { k, total: sum(base.weeks.slice(0, k), w => w.ev - w.hit) + (b ? b.ev : 0) }; }); r.stay = base.net;
    return r;
  }
  const api = { init, safety, guard, lineup, evLineup, fast, horizon, simulate, scoreTeam, dist, plan, build, chips, sellPrice, sellOf, validSquad, validXI, values, rng, POS, NEED, get P() { return P; }, get D() { return D; }, get byPos() { return byPos; }, get byTeam() { return byTeam; } };
  return api;
});
