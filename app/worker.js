/* Runs the heavy searches off the main thread so the screen never freezes. */
importScripts('engine.js', 'analysis.js');
const FN = { analyse: (sq, p) => FA.analyse(sq, p), strategies: (sq, p) => FA.strategies(sq, p), chips: (sq, n) => FE.chips(sq, n), build: o => FE.build(o), rating: (sq, after) => FA.rating(sq, after), plan: o => FE.plan(o), meet: (sq, o) => FA.meet(sq, o) };
onmessage = e => { const m = e.data; if (m.init) { FE.init(m.init); FA.setHist(m.hist || { p: {}, h2h: [] }); return postMessage({ ready: 1 }); } if (m.hist) return FA.setHist(m.hist); try { postMessage({ id: m.id, r: JSON.parse(JSON.stringify(FN[m.fn](...m.a))) }); } catch (x) { postMessage({ id: m.id, err: String(x && x.message || x) }); } };
