// WHAT: AI race recap page (Phase 20). Shows the recap a local LLM wrote from computed facts, with every number
//       highlighted, and the facts themselves beside it so a reader can check each number.
import { useEffect, useState } from 'react' // State and loading.
import { Link, useParams } from 'react-router-dom' // Race key from the URL; link back.
import { recap as loadRecap } from '../lib/data' // Data loader.
import { splitNumbers, type Recap as RecapData } from '../lib/recap' // Shape and number splitter.

export default function Recap() { // The page.
  const key = Number(useParams().key) // Race session key from /recap/:key.
  const [data, setData] = useState<RecapData | null>(null) // The recap file.
  const [error, setError] = useState('') // Load error.

  useEffect(() => { loadRecap(key).then(setData).catch((e) => setError(String(e))) }, [key]) // Load once per race.

  if (error) return <p className="text-zinc-400">No recap for race {key} yet (run <code>hammer recaps</code>).</p>
  if (!data) return <p className="text-zinc-400">Loading recap…</p>

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3 text-sm">
        <span className="font-semibold">Race recap</span>
        <span className="rounded bg-zinc-800 px-2 text-xs text-zinc-400"> {/* Who wrote it. */}
          {data.source === 'llm' ? `written by a local AI model · passed the number check (draft ${data.tries})` : 'facts only · every AI draft failed the number check'}
        </span>
        <Link to={`/replay/${key}`} className="ml-auto text-zinc-400 hover:text-white">← Replay</Link>
      </div>
      <section className="rounded-xl bg-pit p-4 text-lg leading-relaxed"> {/* The recap, numbers highlighted. */}
        {splitNumbers(data.text).map((p, i) => (p.num ? <span key={i} className="font-mono text-amber-300">{p.text}</span> : p.text))}
      </section>
      <section className="rounded-xl bg-pit p-4">
        <h2 className="mb-2 text-sm font-semibold text-zinc-300">Facts the AI was given (computed from the data)</h2>
        <ul className="list-disc space-y-1 pl-5 text-sm text-zinc-400">
          {data.facts.map((f, i) => <li key={i}>{f}</li>)}
        </ul>
      </section>
      <p className="text-xs text-zinc-500">
        How it works: SQL computes the facts; a small AI model running on our own laptop (Ollama) turns them into sentences;
        a checker then rejects any draft holding a number (in digits or words up to "twenty") that is not in the facts, and
        asks again, up to 3 times. If every draft fails, the facts are shown instead. Limits: the checker only asks "is this
        number in the facts?", so a real number used for the wrong thing, or a wrong claim with no number, can slip through.
        Check the highlighted numbers against the facts.
      </p>
    </div>
  )
}
