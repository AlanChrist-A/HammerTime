// WHAT: the one small piece of server code of the site. POST /ask sends the visitor's question to Google Gemini and returns
//       the SQL it wrote, or, for a "what if", first the race it is about and then a verdict on the numbers our own code worked out. Everything else is a plain file and never reaches this code (see run_worker_first in wrangler.jsonc).
// WHY: the Gemini key must stay secret. It is stored in Cloudflare as a secret and used only here; the browser never sees it.
// SETUP: online `npx wrangler secret put GEMINI_API_KEY`; on your own computer a git-ignored file web/.dev.vars with GEMINI_API_KEY=...
import { PROMPT, VERDICT } from './prompt' // The instructions for Gemini.

interface Limiter { limit(o: { key: string }): Promise<{ success: boolean }> } // Cloudflare's request counter.
export interface Env { // What Cloudflare hands to this code.
  GEMINI_API_KEY?: string // The secret key.
  GEMINI_MODELS: string[] // Which models to use, best first (set in wrangler.jsonc).
  PAID_KEY: boolean // true once the Gemini key has billing turned on (set in wrangler.jsonc).
  PER_VISITOR: Limiter // Counts each visitor's questions.
  EVERYONE: Limiter // Counts all questions together.
}

const PAID_ONLY = new Set('AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE IS LI NO CH GB'.split(' ')) // EU, Iceland, Liechtenstein, Norway, Switzerland, UK: Google's terms allow only paid keys for visitors there.

const words = { type: 'string' }, whole = { type: 'integer' } // Two building blocks.
const SCHEMA = { // The exact shape Gemini must answer in.
  type: 'object', required: ['kind', 'sql', 'note'], // These three must always be there.
  properties: { kind: { type: 'string', enum: ['answer', 'what_if', 'no_data', 'off_topic'] }, sql: words, note: words, season: whole, race: words, drivers: { type: 'array', items: words }, lap: whole, // What kind of question it is, the search, and for a "what if": the race, drivers and lap.
    searches: { type: 'array', items: { type: 'object', required: ['title', 'sql'], properties: { title: words, sql: words } } } }, // Extra searches, each with a title.
}
const VERDICT_SCHEMA = { // The shape of a verdict.
  type: 'object', required: ['on_topic', 'headline', 'answer', 'certainty', 'key'], // All five must be there.
  properties: { on_topic: { type: 'boolean' }, headline: words, answer: words, certainty: { type: 'string', enum: ['almost certain', 'likely', 'too close to call', 'unlikely'] }, key: { type: 'array', items: whole } }, // The call, the explanation, how sure it is, and the facts it used most.
}

const reply = (status: number, body: object) => Response.json(body, { status, headers: { 'Cache-Control': 'no-store' } }) // Every answer is JSON and is never cached.
const text = (v: unknown, max: number) => (typeof v === 'string' ? v.trim().slice(0, max) : '') // Text from outside: must be text, and never too long.

const REFUSE = { // Our own words when there is no answer, so nobody can make the AI write something here.
  no_data: 'That is not in our data. You can ask about race results, championships, lap times, tyres, weather and safety cars since 2000.', // For a question our data cannot answer.
  off_topic: 'This page only answers questions about Formula 1 races. Try one of the examples above.', // For anything else.
}
const TABLES = /\b(?:from|join)\s+(?:races|results|driver_standings|team_standings|laps|stints|weather|track_status|overtake_odds)\b/i // A real answer reads at least one of our tables.

const UNSAFE = /[<>`{}]|https?:|www\./i // Code or a link.
const safeText = (v: unknown, max: number) => { const t = text(v, max); return UNSAFE.test(t) ? '' : t } // Text we are willing to show.
const isName = (v: unknown): v is string => typeof v === 'string' && /^[\p{L}\p{N} .'-]{2,60}$/u.test(v) // A driver or race name, nothing longer.

function cleanSql(v: unknown): string { // One read-only query on our data, or ''.
  const sql = text(v, 5000).replace(/;\s*$/, '') // The query.
  const quoted = sql.match(/'(?:[^']|'')*'/g) ?? [] // Every text in quotes, such as '%Hamilton%'.
  const ownText = /(?:\bselect|,)\s*'(?:[^']|'')*'\s+as\b/i.test(sql) || quoted.some((q) => UNSAFE.test(q) || /\w\.[a-z]{2,}/i.test(q)) // A column of made-up text (select 'visit my site' as x), code or a web address.
  return !ownText && /^(select|with)\b/i.test(sql) && TABLES.test(sql) && !sql.includes(';') && quoted.every((q) => q.length <= 62) ? sql : '' // No second command, and no long text hidden inside it.
}

export interface Scenario { season: number; race: string; drivers: string[]; lap: number; searches: { title: string; sql: string }[] } // What a "what if" is about.

export function check(answer: Record<string, unknown>): { sql: string; note: string; scenario?: Scenario } { // Never trust the AI's answer: a trick question may have changed it.
  if (answer.kind === 'no_data') return { sql: '', note: REFUSE.no_data } // We do not have it.
  if (answer.kind === 'what_if') { // A "what if": only names and numbers go on to the browser.
    const season = Number(answer.season) || 0, lap = Number(answer.lap) || 0 // 0 = not said.
    const list = (v: unknown) => (Array.isArray(v) ? v : []) // A list, or nothing.
    const searches = list(answer.searches).slice(0, 3).map((x) => ({ title: safeText(x?.title, 100), sql: cleanSql(x?.sql) })).filter((x) => x.sql && x.title) // At most three extra searches, checked like any other.
    if ((season >= 2000 && season <= 2100) || searches.length) // It needs at least one of them.
      return { sql: '', note: '', scenario: { season, race: isName(answer.race) ? answer.race : '', drivers: list(answer.drivers).filter(isName).slice(0, 2), lap: lap > 0 && lap < 200 ? Math.trunc(lap) : 0, searches } } // Only names, numbers and checked searches.
    return { sql: '', note: REFUSE.no_data } // Nothing we can look up.
  }
  const sql = answer.kind === 'answer' ? cleanSql(answer.sql) : '' // A normal question.
  return sql ? { sql, note: safeText(answer.note, 200) } : { sql: '', note: REFUSE.off_topic } // Anything else is refused.
}

const numbers = (s: string) => (s.match(/\d+(?:[.,]\d+)*/g) ?? []).map((x) => String(Number(x.replace(',', '')))) // Every number in a text: "11.90 s" -> "11.9".

export function checkVerdict(v: Record<string, unknown>, question: string, facts: string[], tables: string) { // The verdict may only use numbers we gave.
  if (v.on_topic !== true) return null // Not about Formula 1 after all.
  const known = new Set(numbers([question, ...facts, tables].join(' '))) // Numbers it may use.
  const honest = (s: string) => numbers(s).every((x) => known.has(x)) && !/\bpoint (?:zero|one|two|three|four|five|six|seven|eight|nine)\b/i.test(s) // No invented ones, and none spelled out ("sixteen point six"), because we cannot check those.
  const answer = safeText(v.answer, 1500).split(/(?<=[.!?])\s+/).filter(honest).join(' ') // Sentences with an unknown number are thrown out.
  const headline = safeText(v.headline, 160) // The call itself.
  if (!answer || !headline || !honest(headline)) return null // Nothing trustworthy left.
  const key = (Array.isArray(v.key) ? v.key : []).map((k) => Number(k) - 1).filter((k, i, all) => facts[k] && all.indexOf(k) === i).slice(0, 6) // Which facts matter most, counted from 0.
  return { headline, answer, certainty: safeText(v.certainty, 20), key } // The checked verdict.
}

export default { // What Cloudflare runs for every request to this address.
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
    const facts = (Array.isArray(body?.facts) ? body.facts : []).slice(0, 50).map((x) => text(x, 600)).filter(Boolean), tables = text(body?.tables, 5000) // Second step of a "what if": the numbers the browser worked out.
    const judge = facts.length > 0 || tables !== '' // Write a verdict this time?
    const contents = judge ? `Question: ${question}\n\nFacts:\n${facts.map((x, i) => `${i + 1}. ${x}`).join('\n')}\n\nExtra tables:\n${tables || 'none'}` : failed ? `${question}\n\nYour last query was:\n${failed}\nIt failed with: ${text(body?.problem, 300)}\nWrite a corrected query.` : question // ...and why.
    const ask = JSON.stringify({ // What Gemini gets.
      systemInstruction: { parts: [{ text: judge ? VERDICT : PROMPT }] }, // Our rules.
      contents: [{ role: 'user', parts: [{ text: contents }] }], // The question.
      generationConfig: { responseMimeType: 'application/json', responseJsonSchema: judge ? VERDICT_SCHEMA : SCHEMA, maxOutputTokens: 4096 }, // JSON only, and not endless.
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
      if (!judge) return reply(200, check(answer)) // Checked first; only the fields we expect.
      const verdict = checkVerdict(answer, question, facts, tables) // Also checked.
      return verdict ? reply(200, verdict) : reply(502, { error: 'The AI could not give a verdict it can back up with our numbers. Try asking in another way.' }) // Better no answer than an invented one.
    } catch { // Not the shape we asked for.
      return reply(502, { error: 'The AI gave an answer we could not read. Try asking in another way.' }) // Say so.
    }
  },
}
