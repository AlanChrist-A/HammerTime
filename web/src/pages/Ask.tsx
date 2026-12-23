// WHAT: Ask the data page. Type a question in plain English; Google Gemini writes one SQL query, this browser runs it on our
//       own race data, and the page shows the rows, a short note and the SQL itself.
import { useState } from 'react' // Remembers what is typed and shown.
import { askData, EXAMPLES, type AskResult } from '../lib/ask' // Question -> answer.
import { Page } from '../components/ui' // The page frame.

export default function Ask() { // The page.
  const [question, setQuestion] = useState('') // The text box.
  const [busy, setBusy] = useState(false) // Waiting for the answer.
  const [result, setResult] = useState<AskResult | null>(null) // The last answer.
  const [error, setError] = useState('') // The last problem.

  async function submit(q: string) { // Send a question.
    if (busy || !q.trim()) return // One at a time, and not an empty one.
    setQuestion(q); setBusy(true); setError(''); setResult(null) // Clear the last answer.
    try { setResult(await askData(q)) } catch (e) { setError(e instanceof Error ? e.message : String(e)) } finally { setBusy(false) } // Show the answer or the reason.
  }

  const rows = result?.rows ?? [], cols = Object.keys(rows[0] ?? {}) // The table and its column names.
  const isNumber = (c: string) => rows.every((r) => r[c] == null || typeof r[c] === 'number') // A column of numbers lines up on the right.

  return ( // The page:
    <Page title="Ask the data">{/* The same frame as every other page. */}
      <form onSubmit={(e) => { e.preventDefault(); submit(question) }} className="flex gap-2">{/* Question box. */}
        <input value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={300} placeholder="Ask about any race since 2000" aria-label="Your question"
          className="min-w-0 flex-1 border border-neutral-700 bg-black px-3 py-2 placeholder:text-neutral-500 focus:border-ink focus:outline-none" />{/* The text box. */}
        <button disabled={busy || question.trim().length < 3} className="btn btn-red px-4 disabled:opacity-50">{busy ? 'Working…' : 'Ask'}</button>{/* The button, off while busy or empty. */}
      </form>
      <div className="flex flex-wrap gap-2 text-xs">{/* Example questions: a click asks them. */}
        {EXAMPLES.map((q) => <button key={q} disabled={busy} onClick={() => submit(q)} className="btn text-left disabled:opacity-50">{q}</button>)}{/* One button each. */}
      </div>
      <div aria-live="polite" className="contents">{/* Screen readers read the answer out when it arrives. */}
        {busy && <p className="text-sm text-neutral-400">Writing the query and searching the race data. The first question also downloads the data (about 9 MB).</p>}{/* While waiting. */}
        {error && <p className="text-sm text-hammer-ink">{error}</p>}{/* Any problem. */}
        {result && ( // An answer:
          <section className="overflow-x-auto border-t border-ink/60 pt-4">{/* It scrolls sideways if it is wide. */}
            <p className="mb-4 text-sm text-neutral-300">{result.note}</p>{/* What the table shows, or why there is none. */}
            {rows.length > 0 && ( // The rows.
              <table className="w-full text-left text-sm">{/* One table. */}
                <thead className="text-xs text-neutral-400"><tr>{cols.map((c) => <th key={c} className={`pr-4 pb-1 ${isNumber(c) ? 'text-right' : ''}`}>{c.replaceAll('_', ' ')}</th>)}</tr></thead>{/* Column names. */}
                <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-line">{cols.map((c) => <td key={c} className={`py-1 pr-4 ${isNumber(c) ? 'text-right tabular-nums' : ''}`}>{r[c] ?? '–'}</td>)}</tr>)}</tbody>{/* One line per row. */}
              </table>
            )}
            {result.sql && rows.length === 0 && <p className="text-sm">Nothing in the data matches this question.</p>}{/* The query ran but found nothing. */}
            {result.sql && ( // The SQL, so anyone can check it.
              <details className="mt-4 text-xs text-neutral-400">{/* Closed at first. */}
                <summary className="cursor-pointer">Show the SQL behind this answer</summary>{/* Click to open. */}
                <pre className="mt-2 overflow-x-auto whitespace-pre-wrap border border-line bg-neutral-950 p-4 font-mono text-neutral-300">{result.sql}</pre>{/* The query. */}
              </details>
            )}
          </section>
        )}
      </div>
      <p className="mt-4 text-xs text-neutral-500">{/* How it works, and its limits. */}
        Your question goes to Google Gemini, which only writes the search. The search runs in your browser on this site's own data, with
        official results from Jolpica, so the numbers are never made up. The AI can still misread a question: the note above each answer and its SQL show what was
        searched. Do not type anything private. No qualifying, sprint results or car telemetry here yet.
      </p>
    </Page>
  )
}
