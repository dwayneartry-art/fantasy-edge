/* Reads an FPL team screenshot on the phone itself. The picture never leaves the device.
   Pitch views: find the name labels by shape, read each one, then use its row to know the position.
   List views and anything else: read all the text and look for players in it.
   Text recognition is Tesseract (Apache 2.0), kept in app/ocr and only fetched when first used. */
const READER = (() => {
  let W = null, prog = () => { };
  const js = u => new Promise((ok, no) => { const s = document.createElement('script'); s.src = u; s.onload = ok; s.onerror = () => { s.remove(); no(new Error('The screenshot reader could not be downloaded. Check your connection')); }; document.head.append(s); });
  async function engine() {
    if (W) return W; const base = new URL('ocr/', document.baseURI).href; if (!self.Tesseract) await js(base + 'tesseract.min.js');
    let bad; const failed = new Promise((_, no) => bad = no); failed.catch(() => { });
    W = await Promise.race([Tesseract.createWorker('eng', 1, { workerPath: base + 'worker.min.js', corePath: base.replace(/\/$/, ''), langPath: base.replace(/\/$/, ''), workerBlobURL: false, cacheMethod: 'none', logger: m => /load/.test(m.status) && prog('load', m.progress), errorHandler: e => bad(new Error('The screenshot reader could not start')) }), failed]); return W;
  }
  async function stop() { const w = W; W = null; if (w) await w.terminate(); }
  const canvas = (w, h) => { const c = document.createElement('canvas'); c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h)); return c; };
  async function open(f) {
    if (!/^image\//.test(f.type || 'image/') || f.size > 25e6) throw new Error('That file is not an image under 25 MB'); const u = URL.createObjectURL(f), i = new Image();
    try { i.src = u; await i.decode(); } catch { throw new Error('That image could not be opened'); } finally { URL.revokeObjectURL(u); }
    const s = Math.min(1, 1400 / i.naturalWidth, Math.sqrt(12e6 / (i.naturalWidth * i.naturalHeight))), c = canvas(i.naturalWidth * s, i.naturalHeight * s), x = c.getContext('2d', { willReadFrequently: true }); x.imageSmoothingQuality = 'high'; x.drawImage(i, 0, 0, c.width, c.height); return c;
  }
  /* ---------- finding the labels ---------- */
  function cards(c) { const d = ctxOf(c).getImageData(0, 0, c.width, c.height).data; let best = [], n = 0; for (const cut of [222, 236, 206]) { const r = find(c, d, cut), k = Math.min(15, r.reduce((s, x) => s + x.length, 0)); if (k > n) { best = r; n = k; } if (n >= 15) break; } return best; }
  function find(c, d, cut) {
    const w = c.width, h = c.height, tol = Math.max(2, Math.round(w / 380)), lo = w * .07, hi = w * .34;
    const light = (x, y) => { const i = (y * w + x) * 4; return d[i] > cut && d[i + 1] > cut && d[i + 2] > cut; };
    const open = [], done = [];
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w;) { if (!light(x, y)) { x++; continue; } let e = x; while (e < w && light(e, y)) e++; const n = e - x; if (n >= lo && n <= hi) { const t = open.find(t => Math.abs(t.x0 - x) <= tol && Math.abs(t.x1 - e) <= tol); if (t) { t.y1 = y; t.n++; t.bad = 0; t.x0 = Math.min(t.x0, x); t.x1 = Math.max(t.x1, e); } else open.push({ x0: x, x1: e, y0: y, y1: y, n: 1 }); } x = e; }
      for (let i = open.length - 1; i >= 0; i--) { const t = open[i], g = Math.max(1, Math.round((t.x1 - t.x0) * .017)); if (t.y1 < y && !(light(t.x0 + g, y) && light(t.x1 - g, y)) && (t.bad = (t.bad || 0) + 1) > (t.n > 3 ? 2 : 0)) { open.splice(i, 1); done.push(t); } }
    }
    done.push(...open);
    const lum = (x, y) => { const i = (y * w + x) * 4; return d[i] * .3 + d[i + 1] * .59 + d[i + 2] * .11; };
    const ink = (t, bg) => { let k = 0, n = 0; for (let y = t.y0; y <= t.y1; y += 2) for (let x = t.x0 + tol; x < t.x1 - tol; x += 2) { n++; if (Math.abs(lum(x, y) - bg) > 90) k++; } return n ? k / n : 0; };
    let k = done.filter(t => { const b = t.x1 - t.x0, a = (t.y1 - t.y0 + 1) / b; return t.n >= 2 && a > .1 && a < .85 && ink(t, 255) > .015 && ink(t, 255) < .5; });
    /* the player labels are the biggest family of equal widths */
    let best = []; for (const t of k) { const b = t.x1 - t.x0, f = k.filter(q => Math.abs(q.x1 - q.x0 - b) <= Math.max(4, b * .065)); if (f.length > best.length) best = f; }
    k = best; if (k.length < 4) return [];
    const med = (a, q = .5) => a.slice().sort((p, q) => p - q)[Math.floor((a.length - 1) * q)], bw = med(k.map(t => t.x1 - t.x0)), bh = med(k.map(t => t.y1 - t.y0 + 1), .6); 
    const rows = []; for (const t of k.sort((a, b) => a.y0 - b.y0)) { const r = rows.find(r => Math.abs(r.y - t.y0) < bh * .6); r ? r.t.push(t) : rows.push({ y: t.y0, t: [t] }); }
    for (const r of rows) { r.y = med(r.t.map(t => t.y0), .4); r.t = r.t.sort((a, b) => Math.abs(a.x1 - a.x0 - bw) - Math.abs(b.x1 - b.x0 - bw) || b.n - a.n).filter((t, i, a) => !a.slice(0, i).some(q => q.x0 < t.x1 && q.x1 > t.x0)); r.t.forEach(t => { t.y0 = r.y; t.y1 = Math.min(h - 1, r.y + bh - 1); }); }
    /* injured or doubtful players have a yellow, orange or red label at the same height */
    for (const r of rows) for (const off of [2, 3, 4, 1]) { const y = Math.min(h - 1, r.y + Math.round(off * w / 975)), px = x => { const i = (y * w + x) * 4; return [d[i], d[i + 1], d[i + 2]]; };
      for (let x = 0; x < w - 4;) { const a = px(x + 1); let e = x + 1; while (e < w) { const q = px(e); if (Math.abs(q[0] - a[0]) > 14 || Math.abs(q[1] - a[1]) > 14 || Math.abs(q[2] - a[2]) > 14) break; e++; } const n = e - x; if (Math.abs(n - bw) <= bw * .09 && !r.t.some(t => t.x0 < e && t.x1 > x) && a[0] > a[1] - 20 && !(a[0] > 222 && a[2] > 222)) { const t = { x0: x, x1: e, y0: r.y, y1: r.y + bh - 1, tint: 1 }; const bg = a[0] * .3 + a[1] * .59 + a[2] * .11; if (ink(t, bg) > .015) r.t.push(t); } x = Math.max(e, x + 1); } }
    /* the same labels found by their warning colour, which also catches a goalkeeper alone in his row */
    const warm = (x, y) => { const i = (y * w + x) * 4; return d[i] > 150 && d[i + 2] < 140 && d[i] - d[i + 2] > 75 && d[i] >= d[i + 1] - 12; }, wt = [];
    for (let y = 0; y < h; y++) for (let x = 0; x < w;) { if (!warm(x, y)) { x++; continue; } let e = x, gap = 0, last = x; while (e < w && gap < 3) { if (warm(e, y)) { last = e; gap = 0; } else gap++; e++; } const n = last - x + 1; if (Math.abs(n - bw) <= bw * .08) { const t = wt.find(t => Math.abs(t.x0 - x) <= tol + 1 && y - t.y1 < bh * .8); t ? (t.y1 = y, t.n++) : wt.push({ x0: x, x1: last + 1, y0: y, y1: y, n: 1, tint: 1 }); } x = last + 1; }
    for (const t of wt) { if (t.n < 2) continue; const r = rows.find(r => Math.abs(r.y - t.y0) < bh * .6); t.y1 = Math.min(h - 1, t.y0 + bh - 1); if (r) { if (!r.t.some(q => q.x0 < t.x1 && q.x1 > t.x0)) { t.y0 = r.y; t.y1 = Math.min(h - 1, r.y + bh - 1); r.t.push(t); } else if (r.t.length === 1 && r.y - t.y0 > bh * .2) { r.y = t.y0; r.t = [t]; } /* only the white price under a coloured name had been seen */ } else if (!rows.some(r => t.y0 < r.y + bh && t.y1 > r.y)) rows.push({ y: t.y0, t: [t] }); }
    rows.forEach(r => r.t.sort((a, b) => a.x0 - b.x0)); return rows.sort((a, b) => a.y - b.y).map(r => r.t);
  }
  const ctxOf = c => c.getContext('2d', { willReadFrequently: true });
  function crop(c, t) { /* one label, enlarged, always dark text on white */
    const q = Math.max(1, Math.round((t.x1 - t.x0) * .016)), X = t.x0 + q, b = t.x1 - t.x0 - 2 * q, hh = t.y1 - t.y0, s = Math.min(400, b * 4) / b, m = 24, o = canvas(b * s + m * 2, hh * s + m * 2), x = ctxOf(o); x.imageSmoothingQuality = 'high'; x.fillStyle = '#fff'; x.fillRect(0, 0, o.width, o.height); x.drawImage(c, X, t.y0 + 1, b, hh, m, m, b * s, hh * s);
    /* contrast is worked out line by line, so a coloured name above a white price both come out dark on white */
    const im = x.getImageData(m, m, Math.round(b * s), Math.round(hh * s)), d = im.data, iw = im.width, ih = im.height, g = new Uint8Array(iw * ih), bg = new Float32Array(ih), sp = new Float32Array(ih); for (let i = 0; i < g.length; i++) g[i] = d[i * 4] * .3 + d[i * 4 + 1] * .59 + d[i * 4 + 2] * .11;
    /* the background colour is read from the empty margin at each end of the label, never from under the name */
    const ed = Math.max(3, Math.round(iw * .03)), raw = []; for (let y = 0; y < ih; y++) { const e = []; for (let x = 1; x <= ed; x++) e.push(g[y * iw + x], g[y * iw + iw - 1 - x]); raw.push(e.sort((p, q) => p - q)[e.length >> 1]); }
    for (let y = 0; y < ih; y++) { const v = []; for (let q = -3; q <= 3; q++) v.push(raw[Math.max(0, Math.min(ih - 1, y + q))]); bg[y] = v.sort((p, q) => p - q)[3]; let far = 0; for (let x = 0; x < iw; x++) far = Math.max(far, Math.abs(g[y * iw + x] - bg[y])); sp[y] = far; }
    const B = Math.max(3, Math.round(ih / 9)); for (let y = 0; y < ih; y++) { let k = 60; for (let q = Math.max(0, y - B); q <= Math.min(ih - 1, y + B); q++) if (Math.abs(bg[q] - bg[y]) < 30) k = Math.max(k, sp[q]); for (let x = 0; x < iw; x++) { const i = y * iw + x; d[i * 4] = d[i * 4 + 1] = d[i * 4 + 2] = Math.max(0, Math.min(255, 255 - Math.abs(g[i] - bg[y]) / k * 290 + 20)); } }
    x.putImageData(im, m, m); return o;
  }
  /* ---------- captain and vice badges: a dark disc at the top left of the card with a white C or V ---------- */
  const glyph = {}; function shape(ch) { if (glyph[ch]) return glyph[ch]; const c = canvas(20, 20), x = ctxOf(c); x.fillStyle = '#000'; x.fillRect(0, 0, 20, 20); x.fillStyle = '#fff'; x.font = '800 18px Archivo,Arial,sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(ch, 10, 11); return glyph[ch] = box(x.getImageData(0, 0, 20, 20).data, 20, 20); }
  function box(d, w, h) { const on = []; let a = w, b = -1, t = h, e = -1; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = (y * w + x) * 4, v = d[i] * .3 + d[i + 1] * .59 + d[i + 2] * .11 > 150; on.push(v); if (v) { a = Math.min(a, x); b = Math.max(b, x); t = Math.min(t, y); e = Math.max(e, y); } } if (b < 0) return null; const m = []; for (let y = 0; y < 12; y++) for (let x = 0; x < 12; x++) m.push(on[Math.min(h - 1, t + Math.floor((y + .5) * (e - t + 1) / 12)) * w + Math.min(w - 1, a + Math.floor((x + .5) * (b - a + 1) / 12))] ? 1 : 0); return { m, r: (b - a + 1) / (e - t + 1), f: on.filter(Boolean).length / on.length }; }
  function badge(c, t) { const b = t.x1 - t.x0, r = b * .058; let best = { C: 0, V: 0 }; for (let dy = -.62; dy > -.94; dy -= .03) for (const dx of [.115, .09, .14]) { const x = t.x0 + b * dx - r, y = t.y0 + b * dy - r; if (x < 0 || y < 0) continue; const o = canvas(24, 24), q = ctxOf(o); q.imageSmoothingQuality = 'high'; q.drawImage(c, x, y, r * 2, r * 2, 0, 0, 24, 24); const d = q.getImageData(0, 0, 24, 24).data; let dark = 0; for (let i = 0; i < d.length; i += 4) if (d[i] * .3 + d[i + 1] * .59 + d[i + 2] * .11 < 75) dark++; if (dark / 576 < .3) continue; const s = box(d, 24, 24); if (!s || s.f < .08 || s.f > .55 || s.r < .55 || s.r > 1.6) continue; for (const ch of ['C', 'V']) { const g = shape(ch); let same = 0; for (let i = 0; i < 144; i++) if (g.m[i] === s.m[i]) same++; best[ch] = Math.max(best[ch], same / 144); } } return best; }
  /* ---------- matching text to players ---------- */
  const can = s => norm(s).replace(/0/g, 'o').replace(/[1|]/g, 'l').replace(/5/g, 's').replace(/8/g, 'b').replace(/ /g, '').replace(/rn/g, 'm');
  const lev = (a, b) => { let p = Array.from({ length: b.length + 1 }, (_, i) => i); for (let i = 1; i <= a.length; i++) { const q = [i]; for (let j = 1; j <= b.length; j++) q[j] = Math.min(p[j] + 1, q[j - 1] + 1, p[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)); p = q; } return p[b.length]; };
  const names = new Map(), forms = p => { let f = names.get(p.id); if (!f) { f = new Set([can(p.n)]); if (/ß/.test(p.n)) for (const k of ['', 'b', 'f3', 'l', 'fb', 'ff', 'fs', 'lss', '3', 'l3']) f.add(can(p.n.replace(/ß/g, k))); const n = p.n.replace(/^[A-Z]\./, ''); f.short = n !== p.n ? can(n) : null; f.last = can(p.f.split(' ').pop()); names.set(p.id, f); } return f; };
  function sim(t, p) { /* 0 to 1. A name cut short with dots only has to match as far as it goes */
    const F = forms(p); let s = 0; for (const f of F) { if (t.cut && f.length > t.k.length) for (const n of [t.k.length, t.k.length - 1, t.k.length + 1]) { const g = f.slice(0, n), l = Math.max(g.length, t.k.length); s = Math.max(s, 1 - lev(t.k, g) / l - (n === t.k.length ? 0 : .02)); } s = Math.max(s, 1 - lev(t.k, f) / Math.max(f.length, t.k.length) - (t.cut && f.length <= t.k.length ? .1 : 0)); /* a name shown cut short must be longer than what is visible */ }
    if (F.short) s = Math.max(s, .93 * (1 - lev(t.k, F.short) / Math.max(F.short.length, t.k.length))); if (F.last.length > 3) s = Math.max(s, .8 * (1 - lev(t.k, F.last) / Math.max(F.last.length, t.k.length))); return s; }
  const text = raw => { const s = String(raw || '').replace(/[“”"'‘’`_=~|\\{}\[\]<>©®@«»•*]/g, ' ').trim().replace(/^(?:[^A-Za-zÀ-ž]+|[a-z] )+(?=[A-ZÀ-Ž])/, ''), cut = /(\.\s?\.|…)\W*$/.test(s) || /[a-z]\.$/i.test(s) || /[a-z] ?[-–—]+$/i.test(s); return { raw: s, cut, k: can(s.replace(/[.…\s–—-]+$/, '')) }; };
  function rank(t, pos, price) { if (t.k.length < 2) return []; return FE.D.players.filter(p => pos.includes(p.p)).map(p => [sim(t, p) + (price ? (Math.abs(p.cost - price) <= 1 ? .06 : Math.abs(p.cost - price) > 6 ? -.12 : 0) : 0) + Math.min(p.own, 30) * .0004 - (p.st === 'u' ? .03 : 0), p.id]).sort((a, b) => b[0] - a[0]).slice(0, 5); }
  function club(c, t, k) { /* only used when two players share a name */
    if (k.length < 2 || k[0][0] - k[1][0] > .08) return k; const nx = p => { const f = FE.D.fx.find(f => f[0] === FE.D.next && (f[1] === p.t || f[2] === p.t)); return f ? T(f[1] === p.t ? f[2] : f[1]).s + (f[1] === p.t ? 'H' : 'A') : ''; };
    const b = t.x1 - t.x0, im = ctxOf(c).getImageData(Math.round(t.x0 + b * .4), Math.max(0, Math.round(t.y0 - b * .5)), Math.max(1, Math.round(b * .2)), Math.max(1, Math.round(b * .4))).data; let R = 0, G = 0, B = 0; const n = im.length / 4; for (let i = 0; i < im.length; i += 4) { R += im[i]; G += im[i + 1]; B += im[i + 2]; }
    const hex = s => (s.length === 4 ? [...s.slice(1)].map(x => parseInt(x + x, 16)) : [1, 3, 5].map(i => parseInt(s.slice(i, i + 2), 16))), far = p => { const a = hex((KIT[T(p.t).s] || ['#888888'])[0]); return Math.hypot(a[0] - R / n, a[1] - G / n, a[2] - B / n); }, close = k.filter(x => k[0][0] - x[0] <= .08), ds = close.map(x => far(P(x[1]))), mn = Math.min(...ds);
    return k.map((x, i) => i < close.length ? [x[0] + (t.opp && nx(P(x[1])) === t.opp ? .2 : 0) + (ds[i] === mn && ds.every((v, j) => j === i || v - mn > 45) ? .06 : 0), x[1]] : x).sort((a, b) => b[0] - a[0]);
  }
  /* ---------- pitch view ---------- */
  async function pitch(c, rows, tick) {
    const w = await engine(); let n = 0; const total = rows.reduce((s, r) => s + r.length, 0);
    for (const r of rows) for (const t of r) { const two = (t.y1 - t.y0 + 1) / (t.x1 - t.x0) > .34; await w.setParameters({ tessedit_pageseg_mode: two ? '6' : '7' }); const o = crop(c, t); let L = (await w.recognize(o)).data.text.split('\n').map(s => s.trim()).filter(Boolean); if (!L.some(s => /[A-Za-zÀ-ž]{2}/.test(s))) { await w.setParameters({ tessedit_pageseg_mode: two ? '4' : '13' }); L = (await w.recognize(o)).data.text.split('\n').map(s => s.trim()).filter(Boolean); }
      t.t = text(L.find(s => /[A-Za-zÀ-ž]{2}/.test(s)) || ''); const pr = L.join(' ').match(/£\s?(\d{1,2})[.,](\d)\s?m?/); t.price = pr ? +pr[1] * 10 + +pr[2] : null; const f = L.join(' ').match(/\b([A-Z]{3})\s?\(?([HA])\)?/); t.opp = f ? f[1] + f[2] : null; tick(++n, total); }
    /* which rows are which? Goalkeeper, defenders, midfielders, forwards, then the bench, in that order */
    const K = ['G', 'D', 'M', 'F', 'B'], cost = (r, k) => { const n = r.length; if (k === 'G' ? n > 2 : k === 'F' ? n > 3 : k === 'B' ? n > 4 : n > 5) return -9; return r.reduce((s, t, i) => { const x = rank(t.t, k === 'G' ? [1] : k === 'D' ? [2] : k === 'M' ? [3] : k === 'F' ? [4] : i === 0 && n === 4 ? [1] : [2, 3, 4], t.price)[0]; return s + (x ? x[0] : 0); }, k === 'B' && n !== 4 ? -.6 : 0); };
    const M = rows.map(r => K.map(k => cost(r, k))); let best = [-1e9, null]; (function go(i, from, s, pick) { if (i === rows.length) { if (s > best[0]) best = [s, pick]; return; } go(i + 1, from, s + .3 * rows[i].length, [...pick, -1]); for (let k = from; k < 5; k++) go(i + 1, k + 1, s + M[i][k], [...pick, k]); })(0, 0, 0, []);
    if (!best[1]) return []; const out = [], full = best[1].includes(4), nr = best[1].filter(k => k >= 0).length; rows.forEach((r, i) => { const k = K[best[1][i]]; if (!k) return; r.forEach((t, j) => { const pos = k === 'G' ? [1] : k === 'D' ? [2] : k === 'M' ? [3] : k === 'F' ? [4] : j === 0 && r.length === 4 ? [1] : [2, 3, 4]; out.push({ t: t.t, c: club(c, t, rank(t.t, pos, t.price)), start: k === 'B' ? false : full || nr < 4 || r.length === 1 && k === 'G' ? true : null, order: k === 'B' ? j + 1 : null, b: k === 'B' ? null : badge(c, t) }); }); });
    if (nr === 4 && !full) out.forEach(o => o.start = null); /* the Transfers screen shows all 15 with no bench */
    for (const ch of ['C', 'V']) { const o = out.filter(o => o.b && o.b[ch] > .78 && o.b[ch] > o.b[ch === 'C' ? 'V' : 'C']).sort((a, b) => b.b[ch] - a.b[ch])[0]; if (o) o[ch === 'C' ? 'cap' : 'vc'] = true; } return out;
  }
  /* ---------- list view, or any other picture with names in it ---------- */
  async function page(c, tick) {
    const w = await engine(), s = Math.max(1, Math.min(2.2, 1100 / c.width)); let o = c; if (s > 1.05) { o = canvas(c.width * s, c.height * s); const x = ctxOf(o); x.imageSmoothingQuality = 'high'; x.drawImage(c, 0, 0, o.width, o.height); }
    await w.setParameters({ tessedit_pageseg_mode: '11' }); tick(0, 1); const r = await w.recognize(o, {}, { blocks: true }), wd = r.data.blocks.flatMap(b => b.paragraphs.flatMap(p => p.lines.flatMap(l => l.words))).map(q => ({ s: q.text, x0: q.bbox.x0, x1: q.bbox.x1, y0: q.bbox.y0, y1: q.bbox.y1, m: (q.bbox.y0 + q.bbox.y1) / 2, h: q.bbox.y1 - q.bbox.y0 })); tick(1, 1);
    const POS = { GKP: 1, GK: 1, DEF: 2, MID: 3, FWD: 4 }, out = [], sub = wd.find(q => /^substitutes?$/i.test(q.s));
    for (const q of wd.filter(q => POS[q.s.toUpperCase()] && /^[A-Z]+$/.test(q.s))) {
      const club = wd.filter(v => v !== q && Math.abs(v.m - q.m) < q.h * .9 && v.x1 <= q.x0 + 4 && v.x0 > q.x0 - q.h * 16 && /[A-Za-z]{3}/.test(v.s)).sort((a, b) => a.x0 - b.x0); if (!club.length) continue;
      const left = club[0].x0, up = wd.filter(v => v.m < q.m - q.h * .9 && v.m > q.m - q.h * 5.2 && v.x0 > left - q.h * 1.6 && v.x0 < q.x1 + q.h * 5 && /[A-Za-zÀ-ž]/.test(v.s) && !/^£/.test(v.s)); if (!up.length) continue; const near = Math.max(...up.map(v => v.m)), nm = up.filter(v => near - v.m < q.h * 1.1).sort((a, b) => a.x0 - b.x0), line = nm.filter((v, i) => !i || v.x0 - nm[i - 1].x1 < v.h * 2.2);
      const t = text(line.map(v => v.s).join(' ')), tm = typeof findTeam === 'function' && findTeam(club.map(v => v.s).join(' ')), pos = POS[q.s.toUpperCase()]; const pr = wd.filter(v => /^£\d{1,2}[.,]\d/.test(v.s) && v.m > near - q.h * 2 && v.m < q.m + q.h).sort((a, b) => a.x0 - b.x0).map(v => Math.round(parseFloat(v.s.slice(1).replace(',', '.')) * 10));
      let k = rank(t, [pos], pr[0]); if (tm) k = k.map(([s, id]) => [s + (P(id).t === tm.id ? .1 : -.3), id]).sort((a, b) => b[0] - a[0]); if (!k.length || k[0][0] < .5) continue; const p = P(k[0][1]); let buy = null; if (pr.length >= 3 && Math.abs(pr[0] - p.cost) <= 3) { const [cp, pp, sp] = pr; if (sp === (cp > pp ? pp + Math.floor((cp - pp) / 2) : cp)) buy = pp; }
      out.push({ t, c: k, start: sub ? q.m < sub.m : null, order: sub && q.m > sub.m ? q.y0 : null, buy });
    }
    if (out.length >= 3) { out.filter(o => o.order).sort((a, b) => a.order - b.order).forEach((o, i) => o.order = i + 1); return out; }
    /* last resort: any word or pair of words that is clearly a player's name */
    const seen = new Set(), any = []; const L = wd.filter(q => /[A-Za-zÀ-ž]{3}/.test(q.s)); for (const q of L) { const nx = L.find(v => v !== q && Math.abs(v.m - q.m) < q.h * .5 && v.x0 >= q.x1 && v.x0 - q.x1 < q.h), T = [nx && text(q.s + ' ' + nx.s), text(q.s)].filter(Boolean); for (const t of T) { if (t.k.length < 4) continue; const k = rank(t, [1, 2, 3, 4]); if (k[0] && k[0][0] >= .9 && P(k[0][1]).own > .05 && !seen.has(k[0][1])) { seen.add(k[0][1]); any.push({ t, c: k, start: null }); break; } } } return any.length >= 5 ? any : out;
  }
  /* bank and free transfers, when the Transfers screen shows them */
  async function money(c, top) { const w = await engine(), h = Math.max(1, Math.round(top)), s = Math.max(1, 1000 / c.width), o = canvas(c.width * s, h * s), x = ctxOf(o); x.imageSmoothingQuality = 'high'; x.drawImage(c, 0, 0, c.width, h, 0, 0, o.width, o.height); await w.setParameters({ tessedit_pageseg_mode: '11' }); const r = await w.recognize(o, {}, { blocks: true }), L = r.data.blocks.flatMap(b => b.paragraphs.flatMap(p => p.lines)).map(l => ({ s: l.text.trim(), x: (l.bbox.x0 + l.bbox.x1) / 2, y: (l.bbox.y0 + l.bbox.y1) / 2, h: l.bbox.y1 - l.bbox.y0 }));
    const near = (re, val) => { const a = L.find(l => re.test(l.s)); if (!a) return null; const own = a.s.replace(re, ' ').match(val); if (own) return own; const b = L.filter(l => l !== a && val.test(l.s) && Math.abs(l.x - a.x) < o.width * .16 && Math.abs(l.y - a.y) < Math.max(a.h, l.h) * 3.2).sort((p, q) => Math.abs(p.y - a.y) - Math.abs(q.y - a.y))[0]; return b ? b.s.match(val) : null; };
    const b = near(/budget|in the bank|\bbank\b|\bitb\b|money remaining|remaining/i, /£\s?(-?\d{1,3})[.,](\d)/), f = near(/free transfers?/i, /(?:^|\s)([0-5])(?:\s|\/|$)/); return { bank: b ? +b[1] * 10 + +b[2] : null, ft: f ? +f[1] : null }; }
  /* ---------- everything together ---------- */
  async function read(files, on = () => { }) {
    prog = on; const all = [], extra = { bank: null, ft: null }; files = [...files].slice(0, 3);
    for (let i = 0; i < files.length; i++) { const c = await open(files[i]); on('open', 0, i, files.length); const rows = cards(c), n = rows.reduce((s, r) => s + r.length, 0), tick = (a, b) => on('read', a / b, i, files.length); await engine(); let r = n >= 4 ? await pitch(c, rows, tick) : []; if (r.filter(o => o.c[0] && o.c[0][0] > .7).length < Math.max(3, n * .5)) { const q = await page(c, tick); if (q.length > r.filter(o => o.c[0] && o.c[0][0] > .7).length) r = q; }
      if (n >= 4 && rows[0][0].y0 > c.height * .12) { const m = await money(c, rows[0][0].y0 - (rows[0][0].x1 - rows[0][0].x0)); extra.bank ??= m.bank; extra.ft ??= m.ft; } all.push(...r); }
    /* one player per label, squad limits 2-5-5-3, most certain labels first */
    const used = new Map(), left = { 1: 2, 2: 5, 3: 5, 4: 3 }, found = [], miss = []; const conf = o => o.c[0] ? o.c[0][0] + Math.min(.15, o.c[0][0] - (o.c[1]?.[0] ?? 0)) : 0;
    for (const o of all.sort((a, b) => conf(b) - conf(a))) { if (!o.c[0] || o.c[0][0] < .55) { if (o.t.k.length > 2 && o.c[0]?.[0] > .35) miss.push(o.t.raw); continue; } const dup = used.get(o.c[0][1]); if (dup && o.c[0][0] > .8) { for (const k of ['cap', 'vc', 'buy', 'order']) dup[k] ??= o[k]; dup.start ??= o.start; continue; } const h = o.c.find(([s, id]) => s >= .55 && !used.has(id) && left[P(id).p] > 0); if (!h) { miss.push(o.t.raw); continue; } const p = P(h[1]); left[p.p]--; const e = { id: h[1], name: o.t.raw, h, o, start: o.start, order: o.order, cap: o.cap, vc: o.vc, buy: o.buy }; used.set(h[1], e); found.push(e); }
    for (const e of found) { const nx = e.o.c.find(x => x[1] !== e.id && !used.has(x[1]) && (left[P(x[1]).p] > 0 || P(x[1]).p === P(e.id).p))?.[0] ?? 0; e.sure = e.h === e.o.c[0] && e.h[0] >= .84 && e.h[0] - nx >= .08; delete e.o; delete e.h; }
    /* the bench in one picture and the starters in another: whoever is not on the bench starts */
    if (found.length === 15 && found.filter(o => o.start === false).length === 4) found.forEach(o => o.start ??= true);
    return { players: found, miss: [...new Set(miss)], ...extra };
  }
  return { read, stop, cards, open };
})();
