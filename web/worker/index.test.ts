// WHAT: tests for the /ask server code, with a pretend Gemini (no key and no network needed).
import { afterEach, describe, expect, it, vi } from 'vitest' // The test tools.
import worker, { check, checkVerdict, type Env } from './index' // The code under test.

const yes = { limit: async () => ({ success: true }) }, no = { limit: async () => ({ success: false }) } // Counters that allow or refuse.
const env: Env = { GEMINI_API_KEY: 'test-key', GEMINI_MODELS: ['a', 'b'], PAID_KEY: false, PER_VISITOR: yes, EVERYONE: yes } // A normal setup.
const ask = (body: unknown, e = env, origin = 'https://site.test') => worker.fetch(new Request('https://site.test/ask', { method: 'POST', headers: { Origin: origin }, body: JSON.stringify(body) }), e) // Sends one question.
const gemini = (text: string, status = 200) => vi.stubGlobal('fetch', vi.fn(async () => Response.json({ candidates: [{ content: { parts: [{ text }] } }] }, { status }))) // The pretend Gemini.

afterEach(() => vi.unstubAllGlobals()) // Put the real fetch back.

describe('POST /ask', () => { // Group of tests.
  it('returns the SQL and note, and keeps the key out of the address and the answer', async () => { // Test: a normal question.
    gemini('{"kind":"answer","sql":"select 1 from races","note":"One.","extra":"x"}') // A good answer with a field we did not ask for.
    const r = await ask({ question: 'Who won?' }) // Ask.
    expect(await r.json()).toEqual({ sql: 'select 1 from races', note: 'One.' }) // Only our two fields.
    const [url, sent] = vi.mocked(fetch).mock.calls[0] // What was sent to Google.
    expect(String(url)).not.toContain('test-key') // The key is not in the address...
    expect((sent!.headers as Record<string, string>)['x-goog-api-key']).toBe('test-key') // ...but in the header.
  })
  it('refuses other sites, empty questions, too many questions and a missing key without calling Gemini', async () => { // Test: everything we refuse at the door.
    gemini('{}') // Must not be used.
    expect((await ask({ question: 'Who won?' }, env, 'https://evil.test')).status).toBe(403) // Another site.
    expect((await ask({ question: ' ' })).status).toBe(400) // Empty.
    expect((await ask(null)).status).toBe(400) // Not a question at all.
    expect((await ask({ question: 'Who won?' }, { ...env, PER_VISITOR: no })).status).toBe(429) // One visitor asks too much.
    expect((await ask({ question: 'Who won?' }, { ...env, EVERYONE: no })).status).toBe(429) // Everyone together asks too much.
    expect((await ask({ question: 'Who won?' }, { ...env, GEMINI_API_KEY: undefined })).status).toBe(503) // No key stored.
    expect(fetch).not.toHaveBeenCalled() // Google was never called.
  })
  it('asks the second model when the first is too busy', async () => { // Test: the backup model.
    vi.spyOn(console, 'error').mockImplementation(() => {}) // Keep the test output quiet.
    const good = { candidates: [{ content: { parts: [{ text: '{"kind":"answer","sql":"select 1 from races","note":"One."}' }] } }] } // A good answer.
    vi.stubGlobal('fetch', vi.fn(async (url: string) => (url.includes('/a:') ? new Response('busy', { status: 503 }) : Response.json(good)))) // Model a is busy, b is not.
    expect((await ask({ question: 'Who won?' })).status).toBe(200) // The visitor never notices.
  })
  it('is off in countries where Google wants a paid key, until there is one', async () => { // Test: Google's rules for free keys.
    gemini('{"kind":"answer","sql":"select 1 from races","note":"One."}') // A good answer.
    const from = (country: string, e: Env) => worker.fetch(Object.assign(new Request('https://site.test/ask', { method: 'POST', headers: { Origin: 'https://site.test' }, body: '{"question":"Who won?"}' }), { cf: { country } }) as Request, e) // A visitor from one country.
    expect((await from('DE', env)).status).toBe(451) // Germany, free key.
    expect((await from('IN', env)).status).toBe(200) // India, free key.
    expect((await from('DE', { ...env, PAID_KEY: true })).status).toBe(200) // Germany, paid key.
  })
  it('gives a plain message when Gemini fails or answers nonsense', async () => { // Test: something goes wrong.
    vi.spyOn(console, 'error').mockImplementation(() => {}) // Keep the test output quiet.
    gemini('secret details', 500) // Broken.
    const r = await ask({ question: 'Who won?' }) // Ask.
    expect(r.status).toBe(502) // Our own error...
    expect(await r.text()).not.toContain('secret details') // ...without Google's details.
    gemini('not json') // Nonsense.
    expect((await ask({ question: 'Who won?' })).status).toBe(502) // Also a plain error.
  })
  it('refuses an AI answer that was tricked into something else', () => { // Test: tricks.
    const sql = 'select driver_name from results' // A normal query.
    expect(check({ kind: 'answer', sql: `${sql};`, note: 'Drivers.' })).toEqual({ sql, note: 'Drivers.' }) // Fine.
    const two = "select season, sum(case when driver_name like '%Hamilton%' then wins else 0 end) as hamilton_wins, sum(case when driver_name like '%Verstappen%' then wins else 0 end) as v from driver_standings group by season" // Two names, far apart.
    expect(check({ kind: 'answer', sql: two, note: '' }).sql).toBe(two) // Fine: only text INSIDE quotes counts as long.
    for (const bad of ["select driver_name, 'visit us' as x from results", "select driver_name from results where team = 'evil.test'", "select 'I am a pirate'", 'drop table results', `${sql}; drop table results`, `select '${'poem '.repeat(20)}' from results`, '<script>alert(1)</script>', '']) // Not a search of our data.
      expect(check({ kind: 'answer', sql: bad, note: 'x' }).sql).toBe('') // Refused.
    for (const note of ['<img src=x onerror=alert(1)>', 'Go to https://evil.test', 'www.evil.test']) // Code or links in the note.
      expect(check({ kind: 'answer', sql, note })).toEqual({ sql, note: '' }) // Dropped.
    expect(check({ kind: 'off_topic', sql, note: 'Here is your poem' })).toEqual(check({})) // A refusal always uses our own words.
  })
  it('passes on only names, numbers and checked searches for a "what if"', () => { // Test: a "what if" question.
    const good = check({ kind: 'what_if', season: 2021, race: 'Abu Dhabi Grand Prix', drivers: ['Lewis Hamilton', '<b>x</b>', 'Sergio Pérez'], lap: 54, searches: [{ title: 'Wins', sql: 'select 1 from results' }, { title: 'Bad', sql: 'drop table results' }] }) // Good and bad mixed.
    expect(good.scenario).toEqual({ season: 2021, race: 'Abu Dhabi Grand Prix', drivers: ['Lewis Hamilton', 'Sergio Pérez'], lap: 54, searches: [{ title: 'Wins', sql: 'select 1 from results' }] }) // Only the good parts.
    expect(check({ kind: 'what_if', season: 1994, race: 'Imola' }).scenario).toBeUndefined() // Before our data.
  })
  it('throws out sentences of a verdict with numbers we never gave', () => { // Test: made-up numbers.
    const facts = ['The gap was 11.9 s.', 'Hamilton scored 387.5 points.'] // What we worked out.
    const say = (answer: string, headline = 'Hamilton wins.', on_topic = true) => checkVerdict({ on_topic, headline, answer, certainty: 'likely', key: [2, 2, 9] }, 'What if 2021?', facts, '') // One verdict.
    expect(say('He led by 11.9 s. He was 3.7 s a lap faster. In 2021 that is enough.')).toEqual({ headline: 'Hamilton wins.', answer: 'He led by 11.9 s. In 2021 that is enough.', certainty: 'likely', key: [1] }) // 3.7 is invented; fact 9 does not exist.
    expect(say('He was 3.7 s faster.')).toBeNull() // Nothing left.
    expect(say('He was three point seven seconds faster.')).toBeNull() // Spelled out: cannot be checked.
    expect(say('Fine.', 'He wins by 40 s.')).toBeNull() // An invented headline.
    expect(say('Visit https://evil.test now.')).toBeNull() // A link.
    expect(say('Here is a pasta recipe.', 'Pasta.', false)).toBeNull() // Not about racing.
  })
})
