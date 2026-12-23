// WHAT: the Ask page's logic. A question goes to our small server code (web/worker/index.ts), where Gemini writes one SQL query;
//       the query then runs in this browser on our own race data (askdb.worker.ts). So every number comes from our tables.
import type { Row } from './sql' // One result row.

export interface AskResult { sql: string; note: string; rows: Row[] } // One answer.
const LIMIT_MS = 20_000 // CHANGE ME: stop a query that runs longer than this.

let worker: Worker | null = null // The second thread that holds the database.

function run(sql: string): Promise<Row[]> { // Runs SQL there and waits for the rows.
  worker ??= new Worker(new URL('./askdb.worker.ts', import.meta.url), { type: 'module' }) // Start it the first time.
  const w = worker // This one.
  return new Promise((done, fail) => {
    const timer = sql ? setTimeout(() => { w.terminate(); worker = null; fail(new Error('the query took too long')) }, LIMIT_MS) : undefined // Too slow: stop it. The download itself has no limit.
    w.onmessage = (e: MessageEvent<{ rows?: Row[]; problem?: string }>) => { clearTimeout(timer); if (e.data.rows) done(e.data.rows); else fail(new Error(e.data.problem)) } // Rows, or the reason why not.
    w.onerror = () => { clearTimeout(timer); worker = null; fail(new Error('The search could not start in this browser.')) } // The thread itself broke.
    w.postMessage(sql) // Go.
  })
}

async function write(body: { question: string; sql?: string; problem?: string }): Promise<{ sql: string; note: string }> { // Question -> SQL, through our server code.
  const r = await fetch('/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).catch(() => null) // Send it.
  const answer = await r?.json().catch(() => null) // Read the answer.
  if (!r?.ok || !answer) throw new Error(answer?.error ?? 'Could not reach the AI. Check your connection and try again.') // A plain reason.
  return answer // The SQL and its note.
}

export async function askData(question: string): Promise<AskResult> { // The whole trip.
  const [first] = await Promise.all([write({ question }), run('')]) // Ask Gemini, and get the data ready at the same time.
  if (!first.sql) return { ...first, rows: [] } // Our data cannot answer this: the note says why.
  try {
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
]
