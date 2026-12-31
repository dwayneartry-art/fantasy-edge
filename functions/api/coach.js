// Passes the Coach's messages to the Claude API with your key. The browser runs the lookups, so the server never sees your squad except inside the chat.
// A passcode stops strangers from spending your credit.
const say = (status, error, message) => Response.json({ error, message }, { status, headers: { 'cache-control': 'no-store' } });
const same = (a, b) => { let d = a.length ^ b.length; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i % (b.length || 1)); return d === 0; };
export async function onRequestPost({ request, env }) {
  if (!env.ANTHROPIC_API_KEY || !env.COACH_PASSCODE) return say(503, 'not_configured', 'The Coach is not set up on this server');
  if (!same(request.headers.get('x-coach-passcode') || '', env.COACH_PASSCODE)) return say(401, 'passcode', 'Enter your Coach passcode');
  const text = await request.text(); if (text.length > 6e6) return say(413, 'too_big', 'That is too much to send');
  let b; try { b = JSON.parse(text); } catch { return say(400, 'bad_request', 'Could not read that'); }
  if (!Array.isArray(b.messages) || !b.messages.length || b.messages.length > 40 || (b.tools && (!Array.isArray(b.tools) || b.tools.length > 30))) return say(400, 'bad_request', 'Could not read that');
  let r; try { r = await fetch('https://api.anthropic.com/v1/messages', { method: 'POST', headers: { 'content-type': 'application/json', 'x-api-key': env.ANTHROPIC_API_KEY, 'anthropic-version': '2023-06-01' }, body: JSON.stringify({ model: env.CLAUDE_MODEL || 'claude-sonnet-5-6', max_tokens: Math.min(+env.COACH_MAX_TOKENS || 1200, 4000), messages: b.messages, ...(b.tools?.length ? { tools: b.tools } : {}) }), signal: AbortSignal.timeout(60000) }); } catch { return say(504, 'timeout', 'Claude took too long to answer'); }
  if (!r.ok) return say(r.status === 429 ? 429 : 502, r.status === 429 ? 'rate_limited' : 'upstream', r.status === 429 ? 'Too many requests. Try again shortly' : 'Claude is unavailable');
  const j = await r.json(); return Response.json({ content: j.content, stop_reason: j.stop_reason }, { headers: { 'cache-control': 'no-store' } });
}
