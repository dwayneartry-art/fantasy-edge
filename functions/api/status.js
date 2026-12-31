// Tells the app which live features this deployment has. No secrets are returned.
export const onRequestGet = ({ env }) => Response.json({ fpl: true, ai: !!(env.ANTHROPIC_API_KEY && env.COACH_PASSCODE) }, { headers: { 'cache-control': 'no-store' } });
