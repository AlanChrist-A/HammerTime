// WHAT: AI race recap page (Phase 20). Shows the recap an AI model wrote from computed facts, with every number
//       highlighted, and the facts themselves beside it so a reader can check each number.
import { Page, Status } from '../components/ui' // Shared page frame and loading line.
import { useData } from '../lib/useData' // Shared loader hook.
import { useParams } from 'react-router-dom' // Race key from the URL; link back.
import { recap as loadRecap } from '../lib/data' // Data loader.
import { splitNumbers } from '../lib/recap' // Shape and number splitter.

export default function Recap() { // The page.
  const key = Number(useParams().key) // Race session key from /recap/:key.
  const { data, error } = useData(() => loadRecap(key), [key]) // The recap file.
  if (!data) return <Status error={error && 'none written yet (run `hammer recaps`)'} what="recap" /> // Not loaded yet: show loading or "none yet".

  return ( // The page:
    <Page title="Race recap" back={key} tools={<><span className="label"> {/* Who wrote it. */}
          {data.source === 'llm' ? `written by AI · passed the number and name check (draft ${data.tries})` : 'facts only · every AI draft failed the check'}{/* Who wrote it. */}
        </span></>}>{/* End of the frame's controls. */}
      <section className="max-w-[70ch] text-xl leading-relaxed text-neutral-200"> {/* The recap, numbers highlighted. */}
        {splitNumbers(data.text).map((p, i) => (p.num ? <span key={i} className="font-semibold text-white underline decoration-hammer decoration-2">{p.text}</span> : p.text))}{/* Numbers underlined in red. */}
      </section>{/* End: the recap, numbers highlighted. */}
      <section className="border-t border-ink/60 pt-4">{/* Facts box. */}
        <h2 className="mb-2 text-sm font-semibold text-neutral-300">Facts the AI was given (computed from the data)</h2>{/* Its title. */}
        <ul className="list-disc space-y-1 pl-5 text-sm text-neutral-400">{/* The list. */}
          {data.facts.map((f, i) => <li key={i}>{f}</li>)}{/* One item per fact. */}
        </ul>{/* End: the list. */}
      </section>{/* End: facts box. */}
      <p className="text-xs text-neutral-500">{/* How it works, and its limits: */}
        How it works: SQL computes the facts; Google Gemini turns them into sentences;
        a checker then rejects any draft holding a number (in digits or words up to "twenty") or a name that is not in the facts, and
        asks again, up to 3 times. If every draft fails, the facts are shown instead. Limits: the checker only asks "is this
        number in the facts?", so a real number used for the wrong thing, or a wrong claim without a number, can slip through.
        Check the highlighted numbers against the facts.
      </p>{/* End: how it works, and its limits. */}
    </Page> // End: who wrote it.
  )
}
