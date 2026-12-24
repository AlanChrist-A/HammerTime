// WHAT: the Ask page's logic. A question goes to our small server code (web/worker/index.ts), where Gemini writes one SQL query;
//       the query then runs in this browser on our own race data (askdb.worker.ts). So every number comes from our tables.
//       A "what if" question goes: Gemini names the race, drivers and lap -> whatif.ts works out the numbers here -> Gemini writes a verdict from them.
import type { Row } from './sql' // One result row.
import type { Evidence, Scenario } from './whatif' // The numbers behind a "what if".

export interface Verdict { headline: string; answer: string; certainty: string; key: number[] } // Gemini's call; key = the facts it used most.
export interface AskResult { sql: string; note: string; rows: Row[]; whatIf?: Evidence & { verdict: Verdict } } // One answer.
interface Reply { sql: string; note: string; scenario?: Scenario } // What the server sends first.
const LIMIT_MS = 20_000 // CHANGE ME: stop a query that runs longer than this.

let worker: Worker | null = null // The second thread that holds the database.

function run<T = Row[]>(job: string | Scenario): Promise<T> { // Runs SQL (or a what-if) there and waits for the result.
  worker ??= new Worker(new URL('./askdb.worker.ts', import.meta.url), { type: 'module' }) // Start it the first time.
  const w = worker // This one.
  return new Promise((done, fail) => { // Wait for one answer.
    const timer = job ? setTimeout(() => { w.terminate(); worker = null; fail(new Error('the query took too long')) }, LIMIT_MS) : undefined // Too slow: stop it. The download itself has no limit.
    w.onmessage = (e: MessageEvent<{ done?: T; problem?: string }>) => { clearTimeout(timer); if (e.data.done) done(e.data.done); else fail(new Error(e.data.problem)) } // The result, or the reason why not.
    w.onerror = () => { clearTimeout(timer); worker = null; fail(new Error('The search could not start in this browser.')) } // The thread itself broke.
    w.postMessage(job) // Go.
  })
}

async function write<T = Reply>(body: { question: string; sql?: string; problem?: string; facts?: string[]; tables?: string }): Promise<T> { // Question -> SQL or a verdict, through our server code.
  const r = await fetch('/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).catch(() => null) // Send it.
  const answer = await r?.json().catch(() => null) // Read the answer.
  if (!r?.ok || !answer) throw new Error(answer?.error ?? 'Could not reach the AI. Check your connection and try again.') // A plain reason.
  return answer // The checked answer.
}

export async function askData(question: string): Promise<AskResult> { // The whole trip.
  const [first] = await Promise.all([write({ question }), run('')]) // Ask Gemini, and get the data ready at the same time.
  if (first.scenario) { // A "what if" question.
    const found = await run<Evidence>(first.scenario) // Work out the numbers in this browser.
    if (!found.facts.length && !found.tables.length) return { sql: '', note: 'We could not find that race or season in our data. Name the race and the year, from 2000 on.', rows: [] } // Nothing to go on.
    const verdict = await write<Verdict>({ question, facts: found.facts, tables: found.tables.map((t) => `${t.title}: ${JSON.stringify(t.rows)}`).join('\n').slice(0, 5000) }) // Gemini's call, from these numbers only.
    return { ...first, rows: [], whatIf: { ...found, verdict } } // Everything the page shows.
  }
  if (!first.sql) return { ...first, rows: [] } // Our data cannot answer this: the note says why.
  try { // This can fail, for example without internet.
    return { ...first, rows: await run(first.sql) } // Run it.
  } catch (e) { // The SQL had a mistake.
    const second = await write({ question, sql: first.sql, problem: String(e) }) // Show Gemini the error, once.
    return { ...second, rows: second.sql ? await run(second.sql) : [] } // Run the corrected one.
  }
}

export const EXAMPLES = [ // Ready-made questions to try.
  'Who won the most races in 2024?', // Example question 1.
  "Compare Hamilton and Verstappen's wins season by season", // Example question 2.
  'Which race had the most safety cars since 2018?', // Example question 3.
  'Average clean lap time per driver at Monza in 2025', // Example question 4.
  'What if the 2021 Abu Dhabi Grand Prix had ended under the safety car?', // A "what if".
  'What if Hamilton had not retired in Malaysia in 2016?', // Another one.
]
