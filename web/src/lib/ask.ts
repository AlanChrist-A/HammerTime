// WHAT: talks to POST /ask (Phase 21, "Ask the data"): a question in English -> SQL written by an LLM -> rows.
// It only works on your own computer with `hammer serve` running; the public site has no backend.

export interface AskResult { question: string; sql: string; rows: Record<string, unknown>[] } // What /ask returns.

export async function askData(question: string): Promise<AskResult> { // Sends the question; throws with the reason on failure.
  const r = await fetch('/api/ask', { // The dev server forwards /api to `hammer serve`.
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question }), // Send the question as JSON.
  })
  const body = await r.json().catch(() => ({})) // The answer (or an error message).
  if (!r.ok) throw new Error(body.detail ?? `HTTP ${r.status}`) // e.g. the SQL guard's reason.
  return body as AskResult // The SQL and its rows.
}

export function columns(rows: Record<string, unknown>[]): string[] { // Every column name, in first-seen order.
  return [...new Set(rows.flatMap((r) => Object.keys(r)))] // Every column name, each once, in first-seen order.
}

export const EXAMPLES = [ // Ready-made questions to try.
  'Average clean lap time per driver at Monza in 2025', // Simple questions suit the small default model best.
  'Who won each 2025 race?', // Example question 1.
  'Which team did each 2026 driver drive for?', // Example question 2.
]
