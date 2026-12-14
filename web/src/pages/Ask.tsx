// WHAT: Ask the data page (Phase 21). Type a question; an LLM writes one SQL query, a guard checks it is a safe
//       read-only SELECT on the gold tables, DuckDB runs it with a row limit, and the page shows the SQL and the rows.
import { useEffect, useState } from 'react' // State and the API check.
import { askData, columns, EXAMPLES, type AskResult } from '../lib/ask' // API call and helpers.
import { hasApi } from '../lib/data' // Is `hammer serve` running?

export default function Ask() { // The page.
  const [api, setApi] = useState<boolean | null>(null) // null = still checking.
  const [question, setQuestion] = useState(EXAMPLES[0]) // The text box.
  const [busy, setBusy] = useState(false) // Waiting for the LLM.
  const [result, setResult] = useState<AskResult | null>(null) // The last answer.
  const [error, setError] = useState('') // The last error (e.g. the guard's reason).

  useEffect(() => { hasApi().then(setApi) }, []) // Check once.

  async function submit() { // Send the question.
    setBusy(true); setError(''); setResult(null) // Reset.
    try { setResult(await askData(question)) } catch (e) { setError(String(e)) } finally { setBusy(false) } // Ask; show the answer or the error; then stop the spinner.
  }

  const cols = result ? columns(result.rows) : [] // Table header.

  return ( // The page:
    <div className="space-y-4">{/* Space between the blocks. */}
      <h1 className="display text-3xl">Ask the data</h1>{/* The title. */}
      {api === false && ( // The public site: explain how to run it locally.
        <section className="rounded-xl bg-pit p-4 text-sm text-neutral-300">{/* Shown on the public site (no API there): */}
          This page runs only on your own computer, because it needs the database and an AI model. Clone the repo, then run
          <code className="mx-1 rounded bg-neutral-800 px-1">uv run hammer serve</code> and
          <code className="mx-1 rounded bg-neutral-800 px-1">npm run dev</code> (in <code>web/</code>) with Ollama running.
        </section>
      )}
      {api && ( // Local API running: the question box.
        <>{/* A group with no box of its own. */}
          <form onSubmit={(e) => { e.preventDefault(); submit() }} className="flex gap-2"> {/* Question box. */}
            <input value={question} onChange={(e) => setQuestion(e.target.value)} className="flex-1 rounded-md border border-line bg-pit px-3 py-2 focus:border-neutral-500 focus:outline-none" aria-label="Your question" />{/* The question text box. */}
            <button disabled={busy || !question.trim()} className="btn btn-red px-4 disabled:opacity-50">{/* The Ask button, off while busy or empty. */}
              {busy ? 'Thinking…' : 'Ask'}{/* Its text. */}
            </button>
          </form>
          <div className="flex flex-wrap gap-2 text-xs"> {/* Example questions. */}
            {EXAMPLES.map((q) => <button key={q} onClick={() => setQuestion(q)} className="btn">{q}</button>)}{/* One button per example question. */}
          </div>
        </>
      )}
      {error && <p className="text-sm text-hammer">{error}</p>}{/* Any error. */}
      {result && ( // An answer:
        <>{/* A group with no box of its own. */}
          <pre className="overflow-x-auto rounded-xl border border-line bg-pit p-4 font-mono text-xs text-neutral-300">{result.sql}</pre> {/* Always show the SQL. */}
          <section className="overflow-x-auto rounded-xl border border-line bg-pit p-4">{/* The rows box, scrolls sideways. */}
            <table className="w-full text-left text-sm">{/* The rows table. */}
              <thead className="text-xs text-neutral-400"><tr>{cols.map((c) => <th key={c} className="pr-4">{c}</th>)}</tr></thead>{/* One title per column. */}
              <tbody className="font-mono">{/* Monospace so values line up. */}
                {result.rows.map((r, i) => ( // One row per result row:
                  <tr key={i} className="border-t border-line">{cols.map((c) => <td key={c} className="pr-4">{String(r[c] ?? '')}</td>)}</tr> // one cell per column.
                ))}
              </tbody>
            </table>
            <p className="mt-2 text-xs text-neutral-500">{result.rows.length} rows (at most 500).</p>{/* How many rows. */}
          </section>
        </>
      )}
      <p className="text-xs text-neutral-500">{/* Safety and limits: */}
        Safety: the database is opened read-only; only one SELECT on the gold tables is allowed; words that change data or read
        files are blocked; a 500-row limit is always added; the SQL is always shown. If the SQL fails, the model sees the error and
        tries once more. Limits: the default model is a small 2B one that runs on a laptop; it handles one- or two-table
        questions but often writes SQL that runs yet answers a different question (wrong join, wrong filter). Read the SQL
        before trusting the rows. A bigger model (OLLAMA_MODEL in .env) or an OpenRouter key gives much better SQL.
      </p>
    </div>
  )
}
