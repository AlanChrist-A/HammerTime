// WHAT: the one small piece of server code of the site. POST /ask sends the visitor's question to Google Gemini and returns
//       the SQL it wrote. Everything else is a plain file and never reaches this code (see run_worker_first in wrangler.jsonc).
// WHY: the Gemini key must stay secret. It is stored in Cloudflare as a secret and used only here; the browser never sees it.
// SETUP: online `npx wrangler secret put GEMINI_API_KEY`; on your own computer a git-ignored file web/.dev.vars with GEMINI_API_KEY=...
import { PROMPT } from './prompt' // The instructions for Gemini.

interface Limiter { limit(o: { key: string }): Promise<{ success: boolean }> } // Cloudflare's request counter.
export interface Env { // What Cloudflare hands to this code.
  GEMINI_API_KEY?: string // The secret key.
  GEMINI_MODELS: string[] // Which models to use, best first (set in wrangler.jsonc).
  PAID_KEY: boolean // true once the Gemini key has billing turned on (set in wrangler.jsonc).
  PER_VISITOR: Limiter // Counts each visitor's questions.
  EVERYONE: Limiter // Counts all questions together.
}

const PAID_ONLY = new Set('AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE IS LI NO CH GB'.split(' ')) // EU, Iceland, Liechtenstein, Norway, Switzerland, UK: Google's terms allow only paid keys for visitors there.

const SCHEMA = { // The exact shape Gemini must answer in.
  type: 'object', required: ['kind', 'sql', 'note'],
  properties: { kind: { type: 'string', enum: ['answer', 'no_data', 'off_topic'] }, sql: { type: 'string' }, note: { type: 'string' } },
}

const reply = (status: number, body: object) => Response.json(body, { status, headers: { 'Cache-Control': 'no-store' } }) // Every answer is JSON and is never cached.
const text = (v: unknown, max: number) => (typeof v === 'string' ? v.trim().slice(0, max) : '') // Text from outside: must be text, and never too long.

const REFUSE = { // Our own words when there is no answer, so nobody can make the AI write something here.
  no_data: 'That is not in our data. You can ask about race results, championships, lap times, tyres, weather and safety cars since 2000.',
  off_topic: 'This page only answers questions about Formula 1 races. Try one of the examples above.',
}
const TABLES = /\b(?:from|join)\s+(?:races|results|driver_standings|team_standings|laps|stints|weather|track_status)\b/i // A real answer reads at least one of our tables.

export function check(answer: { kind?: unknown; sql?: unknown; note?: unknown }): { sql: string; note: string } { // Never trust the AI's answer: a trick question may have changed it.
  if (answer.kind === 'no_data') return { sql: '', note: REFUSE.no_data } // We do not have it.
  const sql = text(answer.sql, 5000).replace(/;\s*$/, ''), note = text(answer.note, 200) // The query and its note.
  const quoted = sql.match(/'(?:[^']|'')*'/g) ?? [] // Every text in quotes, such as '%Hamilton%'.
  const clean = answer.kind === 'answer' && /^(select|with)\b/i.test(sql) && TABLES.test(sql) // One read-only query on our data...
    && !sql.includes(';') && quoted.every((q) => q.length <= 62) // ...with no second command and no long text hidden inside it.
  if (!clean) return { sql: '', note: REFUSE.off_topic } // Anything else is refused.
  return { sql, note: /[<>`{}]|https?:|www\./i.test(note) ? '' : note } // A note with code or a link is dropped.
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> { // One request to /ask.
    if (request.method !== 'POST') return reply(405, { error: 'Send the question with POST.' }) // Only questions.
    if (request.headers.get('Origin') !== new URL(request.url).origin) return reply(403, { error: 'Questions are only taken from this website.' }) // Another site's page may not spend our quota.
    if (Number(request.headers.get('Content-Length') ?? 0) > 20_000) return reply(413, { error: 'That question is too long.' }) // No huge uploads.
    const body = await request.json().catch(() => null) as Record<string, unknown> | null // The question; null if it is not JSON.
    const question = text(body?.question, 300) // At most 300 letters.
    if (question.length < 3) return reply(400, { error: 'Type a question first.' }) // Nothing to answer.
    if (!env.GEMINI_API_KEY) return reply(503, { error: 'Ask is not set up yet: the Gemini key is missing.' }) // The secret was never stored.

    const country = (request as Request & { cf?: { country?: string } }).cf?.country ?? '' // Cloudflare tells us the visitor's country.
    if (!env.PAID_KEY && PAID_ONLY.has(country)) return reply(451, { error: 'Ask is not available in your country yet. Everything else on this site works.' }) // Keep to Google's terms.
    const visitor = request.headers.get('CF-Connecting-IP') ?? 'local' // Who is asking (only used as a counter name, never stored).
    if (!(await env.PER_VISITOR.limit({ key: visitor })).success || !(await env.EVERYONE.limit({ key: 'all' })).success) // Too many in the last minute.
      return reply(429, { error: 'Too many questions right now. Wait a minute and try again.' }) // Protects the free quota.

    const failed = text(body?.sql, 3000) // Second try: the SQL that did not run...
    const contents = failed ? `${question}\n\nYour last query was:\n${failed}\nIt failed with: ${text(body?.problem, 300)}\nWrite a corrected query.` : question // ...and why.
    const ask = JSON.stringify({ // What Gemini gets.
      systemInstruction: { parts: [{ text: PROMPT }] }, // Our rules.
      contents: [{ role: 'user', parts: [{ text: contents }] }], // The question.
      generationConfig: { responseMimeType: 'application/json', responseJsonSchema: SCHEMA, maxOutputTokens: 4096 }, // JSON only, and not endless.
    })
    let r: Response | null = null // Gemini's answer.
    for (const model of env.GEMINI_MODELS) { // The first model is sometimes too busy ("503 high demand"): then ask the next one.
      r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`, { // Ask.
        method: 'POST', signal: AbortSignal.timeout(15_000), body: ask, // Give up after 15 seconds.
        headers: { 'Content-Type': 'application/json', 'x-goog-api-key': env.GEMINI_API_KEY }, // The key goes in a header, never in the address.
      }).catch(() => null) // No connection, or too slow.
      if (r?.ok) break // Answered.
      console.error('gemini', model, r?.status, (await r?.text())?.slice(0, 300)) // The reason goes to our private log only.
    }
    if (!r?.ok) // Every model said no.
      return r?.status === 429 ? reply(429, { error: "Today's free AI quota may be used up. Try again later." }) : reply(502, { error: 'The AI did not answer. Try again in a moment.' }) // A plain message for the visitor.
    try { // Read the answer.
      const data = await r.json() as { candidates: { content: { parts: { text?: string }[] } }[] } // Gemini's wrapper.
      const answer = JSON.parse(data.candidates[0].content.parts.map((p) => p.text ?? '').join('')) // Our JSON inside it.
      return reply(200, check(answer)) // Checked first; only the two fields we expect.
    } catch { // Not the shape we asked for.
      return reply(502, { error: 'The AI gave an answer we could not read. Try asking in another way.' }) // Say so.
    }
  },
}
