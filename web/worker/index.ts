// WHAT: the one small piece of server code of the site. POST /ask sends the visitor's question to Google Gemini and returns
//       the SQL it wrote. Everything else is a plain file and never reaches this code (see run_worker_first in wrangler.jsonc).
// WHY: the Gemini key must stay secret. It is stored in Cloudflare as a secret and used only here; the browser never sees it.
// SETUP: online `npx wrangler secret put GEMINI_API_KEY`; on your own computer a git-ignored file web/.dev.vars with GEMINI_API_KEY=...
import { PROMPT } from './prompt' // The instructions for Gemini.

interface Limiter { limit(o: { key: string }): Promise<{ success: boolean }> } // Cloudflare's request counter.
export interface Env { // What Cloudflare hands to this code.
  GEMINI_API_KEY?: string // The secret key.
  GEMINI_MODEL: string // Which model to use (set in wrangler.jsonc).
  PER_VISITOR: Limiter // Counts each visitor's questions.
  EVERYONE: Limiter // Counts all questions together.
}

const SCHEMA = { // The exact shape Gemini must answer in.
  type: 'object', properties: { sql: { type: 'string' }, note: { type: 'string' } }, required: ['sql', 'note'],
}

const reply = (status: number, body: object) => Response.json(body, { status, headers: { 'Cache-Control': 'no-store' } }) // Every answer is JSON and is never cached.
const text = (v: unknown, max: number) => (typeof v === 'string' ? v.trim().slice(0, max) : '') // Text from outside: must be text, and never too long.

export default {
  async fetch(request: Request, env: Env): Promise<Response> { // One request to /ask.
    if (request.method !== 'POST') return reply(405, { error: 'Send the question with POST.' }) // Only questions.
    if (request.headers.get('Origin') !== new URL(request.url).origin) return reply(403, { error: 'Questions are only taken from this website.' }) // Another site's page may not spend our quota.
    const body = await request.json().catch(() => null) as Record<string, unknown> | null // The question; null if it is not JSON.
    const question = text(body?.question, 300) // At most 300 letters.
    if (question.length < 3) return reply(400, { error: 'Type a question first.' }) // Nothing to answer.
    if (!env.GEMINI_API_KEY) return reply(503, { error: 'Ask is not set up yet: the Gemini key is missing.' }) // The secret was never stored.

    const visitor = request.headers.get('CF-Connecting-IP') ?? 'local' // Who is asking (only used as a counter name, never stored).
    if (!(await env.PER_VISITOR.limit({ key: visitor })).success || !(await env.EVERYONE.limit({ key: 'all' })).success) // Too many in the last minute.
      return reply(429, { error: 'Too many questions right now. Wait a minute and try again.' }) // Protects the free quota.

    const failed = text(body?.sql, 3000) // Second try: the SQL that did not run...
    const contents = failed ? `${question}\n\nYour last query was:\n${failed}\nIt failed with: ${text(body?.problem, 300)}\nWrite a corrected query.` : question // ...and why.
    const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${env.GEMINI_MODEL}:generateContent`, { // Ask Gemini.
      method: 'POST', signal: AbortSignal.timeout(30_000), // Give up after 30 seconds.
      headers: { 'Content-Type': 'application/json', 'x-goog-api-key': env.GEMINI_API_KEY }, // The key goes in a header, never in the address.
      body: JSON.stringify({
        systemInstruction: { parts: [{ text: PROMPT }] }, // Our rules.
        contents: [{ role: 'user', parts: [{ text: contents }] }], // The question.
        generationConfig: { responseMimeType: 'application/json', responseJsonSchema: SCHEMA, maxOutputTokens: 4096 }, // JSON only, and not endless.
      }),
    }).catch(() => null) // No connection, or too slow.
    if (!r?.ok) { // Gemini said no.
      console.error('gemini', r?.status, (await r?.text())?.slice(0, 300)) // The reason goes to our private log only.
      return r?.status === 429 ? reply(429, { error: "Today's free AI quota may be used up. Try again later." }) : reply(502, { error: 'The AI did not answer. Try again in a moment.' }) // A plain message for the visitor.
    }
    try { // Read the answer.
      const data = await r.json() as { candidates: { content: { parts: { text?: string }[] } }[] } // Gemini's wrapper.
      const answer = JSON.parse(data.candidates[0].content.parts.map((p) => p.text ?? '').join('')) // Our JSON inside it.
      return reply(200, { sql: text(answer.sql, 5000), note: text(answer.note, 500) }) // Only the two fields we expect.
    } catch { // Not the shape we asked for.
      return reply(502, { error: 'The AI gave an answer we could not read. Try asking in another way.' }) // Say so.
    }
  },
}
