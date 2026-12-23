// WHAT: tests for the /ask server code, with a pretend Gemini (no key and no network needed).
import { afterEach, describe, expect, it, vi } from 'vitest' // The test tools.
import worker, { type Env } from './index' // The code under test.

const yes = { limit: async () => ({ success: true }) }, no = { limit: async () => ({ success: false }) } // Counters that allow or refuse.
const env: Env = { GEMINI_API_KEY: 'test-key', GEMINI_MODEL: 'm', PER_VISITOR: yes, EVERYONE: yes } // A normal setup.
const ask = (body: unknown, e = env, origin = 'https://site.test') => worker.fetch(new Request('https://site.test/ask', { method: 'POST', headers: { Origin: origin }, body: JSON.stringify(body) }), e) // Sends one question.
const gemini = (text: string, status = 200) => vi.stubGlobal('fetch', vi.fn(async () => Response.json({ candidates: [{ content: { parts: [{ text }] } }] }, { status }))) // The pretend Gemini.

afterEach(() => vi.unstubAllGlobals()) // Put the real fetch back.

describe('POST /ask', () => { // Group of tests.
  it('returns the SQL and note, and keeps the key out of the address and the answer', async () => {
    gemini('{"sql":"select 1","note":"One.","extra":"x"}') // A good answer with a field we did not ask for.
    const r = await ask({ question: 'Who won?' }) // Ask.
    expect(await r.json()).toEqual({ sql: 'select 1', note: 'One.' }) // Only our two fields.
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
  it('gives a plain message when Gemini fails or answers nonsense', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {}) // Keep the test output quiet.
    gemini('secret details', 500) // Broken.
    const r = await ask({ question: 'Who won?' }) // Ask.
    expect(r.status).toBe(502) // Our own error...
    expect(await r.text()).not.toContain('secret details') // ...without Google's details.
    gemini('not json') // Nonsense.
    expect((await ask({ question: 'Who won?' })).status).toBe(502) // Also a plain error.
  })
})
