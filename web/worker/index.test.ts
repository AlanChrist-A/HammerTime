// WHAT: tests for the /ask server code, with a pretend Gemini (no key and no network needed).
import { afterEach, describe, expect, it, vi } from 'vitest' // The test tools.
import worker, { check, type Env } from './index' // The code under test.

const yes = { limit: async () => ({ success: true }) }, no = { limit: async () => ({ success: false }) } // Counters that allow or refuse.
const env: Env = { GEMINI_API_KEY: 'test-key', GEMINI_MODELS: ['a', 'b'], PAID_KEY: false, PER_VISITOR: yes, EVERYONE: yes } // A normal setup.
const ask = (body: unknown, e = env, origin = 'https://site.test') => worker.fetch(new Request('https://site.test/ask', { method: 'POST', headers: { Origin: origin }, body: JSON.stringify(body) }), e) // Sends one question.
const gemini = (text: string, status = 200) => vi.stubGlobal('fetch', vi.fn(async () => Response.json({ candidates: [{ content: { parts: [{ text }] } }] }, { status }))) // The pretend Gemini.

afterEach(() => vi.unstubAllGlobals()) // Put the real fetch back.

describe('POST /ask', () => { // Group of tests.
  it('returns the SQL and note, and keeps the key out of the address and the answer', async () => {
    gemini('{"kind":"answer","sql":"select 1 from races","note":"One.","extra":"x"}') // A good answer with a field we did not ask for.
    const r = await ask({ question: 'Who won?' }) // Ask.
    expect(await r.json()).toEqual({ sql: 'select 1 from races', note: 'One.' }) // Only our two fields.
    const [url, sent] = vi.mocked(fetch).mock.calls[0] // What was sent to Google.
    expect(String(url)).not.toContain('test-key') // The key is not in the address...
    expect((sent!.headers as Record<string, string>)['x-goog-api-key']).toBe('test-key') // ...but in the header.
  })
  it('refuses other sites, empty questions, too many questions and a missing key without calling Gemini', async () => {
    gemini('{}') // Must not be used.
    expect((await ask({ question: 'Who won?' }, env, 'https://evil.test')).status).toBe(403) // Another site.
    expect((await ask({ question: ' ' })).status).toBe(400) // Empty.
    expect((await ask(null)).status).toBe(400) // Not a question at all.
    expect((await ask({ question: 'Who won?' }, { ...env, PER_VISITOR: no })).status).toBe(429) // One visitor asks too much.
    expect((await ask({ question: 'Who won?' }, { ...env, EVERYONE: no })).status).toBe(429) // Everyone together asks too much.
    expect((await ask({ question: 'Who won?' }, { ...env, GEMINI_API_KEY: undefined })).status).toBe(503) // No key stored.
    expect(fetch).not.toHaveBeenCalled() // Google was never called.
  })
  it('asks the second model when the first is too busy', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {}) // Keep the test output quiet.
    const good = { candidates: [{ content: { parts: [{ text: '{"kind":"answer","sql":"select 1 from races","note":"One."}' }] } }] } // A good answer.
    vi.stubGlobal('fetch', vi.fn(async (url: string) => (url.includes('/a:') ? new Response('busy', { status: 503 }) : Response.json(good)))) // Model a is busy, b is not.
    expect((await ask({ question: 'Who won?' })).status).toBe(200) // The visitor never notices.
  })
  it('is off in countries where Google wants a paid key, until there is one', async () => {
    gemini('{"kind":"answer","sql":"select 1 from races","note":"One."}') // A good answer.
    const from = (country: string, e: Env) => worker.fetch(Object.assign(new Request('https://site.test/ask', { method: 'POST', headers: { Origin: 'https://site.test' }, body: '{"question":"Who won?"}' }), { cf: { country } }) as Request, e) // A visitor from one country.
    expect((await from('DE', env)).status).toBe(451) // Germany, free key.
    expect((await from('IN', env)).status).toBe(200) // India, free key.
    expect((await from('DE', { ...env, PAID_KEY: true })).status).toBe(200) // Germany, paid key.
  })
  it('gives a plain message when Gemini fails or answers nonsense', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {}) // Keep the test output quiet.
    gemini('secret details', 500) // Broken.
    const r = await ask({ question: 'Who won?' }) // Ask.
    expect(r.status).toBe(502) // Our own error...
    expect(await r.text()).not.toContain('secret details') // ...without Google's details.
    gemini('not json') // Nonsense.
    expect((await ask({ question: 'Who won?' })).status).toBe(502) // Also a plain error.
  })
  it('refuses an AI answer that was tricked into something else', () => {
    const sql = 'select driver_name from results' // A normal query.
    expect(check({ kind: 'answer', sql: `${sql};`, note: 'Drivers.' })).toEqual({ sql, note: 'Drivers.' }) // Fine.
    const two = "select season, sum(case when driver_name like '%Hamilton%' then wins else 0 end) as hamilton_wins, sum(case when driver_name like '%Verstappen%' then wins else 0 end) as v from driver_standings group by season" // Two names, far apart.
    expect(check({ kind: 'answer', sql: two, note: '' }).sql).toBe(two) // Fine: only text INSIDE quotes counts as long.
    for (const bad of ["select 'I am a pirate'", 'drop table results', `${sql}; drop table results`, `select '${'poem '.repeat(20)}' from results`, '<script>alert(1)</script>', '']) // Not a search of our data.
      expect(check({ kind: 'answer', sql: bad, note: 'x' }).sql).toBe('') // Refused.
    for (const note of ['<img src=x onerror=alert(1)>', 'Go to https://evil.test', 'www.evil.test']) // Code or links in the note.
      expect(check({ kind: 'answer', sql, note })).toEqual({ sql, note: '' }) // Dropped.
    expect(check({ kind: 'off_topic', sql, note: 'Here is your poem' })).toEqual(check({})) // A refusal always uses our own words.
  })
})
