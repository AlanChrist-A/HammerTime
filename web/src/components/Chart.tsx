// WHAT: the frame around every SVG chart. Move the mouse (or a finger, or the arrow keys) over a chart and it shows the
//       exact values of the nearest point: a guide line, a dot on each line, and a small note with the numbers.
// WHY: one place for this, so each page only says what its points are. The guide is drawn in HTML on top of the SVG, so
//      dots stay round even on a stretched chart, and moving the mouse never redraws the chart itself.
import { useRef, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react' // State and event types.

export interface Mark { // One point the reader can point at.
  x: number // Where it is, in the chart's SVG units.
  title: string // The note's first line, e.g. "Lap 12".
  rows: { text: string; colour?: string; y?: number }[] // One line of the note each; y = also draw a dot at this height.
}

export function nearest(marks: Mark[], x: number, y: number, by: 'x' | 'point'): number { // Index of the closest mark (-1 = none).
  let best = -1, least = Infinity // Closest so far.
  marks.forEach((m, i) => { // Check each mark.
    const d = by === 'x' ? Math.abs(m.x - x) : Math.hypot(m.x - x, (m.rows[0]?.y ?? y) - y) // Sideways only, or the real distance to its dot.
    if (d < least) { best = i; least = d } // Closer than the best one: keep it.
  })
  return best // Its index.
}

interface Props { // Inputs.
  box: [number, number, number, number] // The SVG viewBox: left, top, width, height.
  label: string // What the chart shows, for screen readers.
  marks: Mark[] // The points that can be read.
  by?: 'x' | 'point' // 'x' = line charts (nearest lap or distance); 'point' = dot charts (nearest dot).
  className?: string // Size of the chart, if not simply full width.
  stretch?: boolean // Let the chart stretch to its box instead of keeping its shape.
  at?: number | null // Which mark is shown, when two charts share one guide...
  onAt?: (i: number | null) => void // ...and how to change it for both.
  onPick?: (i: number) => void // Called when a mark is clicked (or Enter is pressed).
  children: ReactNode // The drawing itself.
}

export default function Chart({ box: [left, top, w, h], label, marks, by = 'x', className = 'w-full', stretch, at, onAt, onPick, children }: Props) { // The component.
  const ref = useRef<HTMLDivElement>(null) // The chart's box on screen.
  const [own, setOwn] = useState<number | null>(null) // The mark shown, when the page does not control it.
  const i = at === undefined ? own : at, set = onAt ?? setOwn // The page's value, or our own.
  const mark = i == null ? undefined : marks[i] // The mark to show (undefined if the data changed under it).
  const px = (x: number) => ((x - left) / w) * 100, py = (y: number) => ((y - top) / h) * 100 // SVG units -> % of the box.

  const point = (e: PointerEvent) => { // Pointer position -> nearest mark.
    const r = ref.current!.getBoundingClientRect() // The box on screen.
    const n = nearest(marks, left + ((e.clientX - r.left) / r.width) * w, top + ((e.clientY - r.top) / r.height) * h, by) // In SVG units.
    set(n < 0 ? null : n) // Show it.
    return n // For clicks.
  }
  const keys = (e: KeyboardEvent) => { // Arrow keys step through the marks.
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key] // One forward or one back.
    if (step && marks.length) { e.preventDefault(); set(i == null ? 0 : Math.min(marks.length - 1, Math.max(0, i + step))) } // Stay inside the list.
    if (e.key === 'Enter' && e.target === ref.current && mark) onPick?.(i!) // Choose it.
    if (e.key === 'Escape') set(null) // Hide the note.
  }

  const wide = !stretch && w >= 700 // A big chart with printed labels, which would shrink too much on a phone.

  return ( // The chart with its guide on top:
    <div className={wide ? 'max-sm:overflow-x-auto' : ''}>{/* Phones: a wide chart scrolls sideways, so its labels stay readable. */}
    <div ref={ref} tabIndex={0} role="group" aria-label={`${label}. Use the left and right arrow keys to read values.`} // Reachable by keyboard.
      className={`relative ${wide ? 'max-sm:min-w-[40rem]' : 'touch-pan-y'} ${onPick ? 'cursor-pointer' : 'cursor-crosshair'}`} // Up/down swipes still scroll the page on phones.
      onPointerMove={point} onPointerDown={point} onClick={(e) => { if (onPick && e.detail) { const n = point(e as unknown as PointerEvent); if (n >= 0) onPick(n) } }} // Point and click.
      onPointerLeave={(e) => { if (e.pointerType === 'mouse') set(null) }} onBlur={() => set(null)} onKeyDown={keys}>{/* On touch the note stays after the finger lifts. */}
      <svg viewBox={`${left} ${top} ${w} ${h}`} className={`block ${className}`} preserveAspectRatio={stretch ? 'none' : undefined}>{children}</svg>{/* The drawing. */}
      {mark && ( // Something is pointed at:
        <div className="pointer-events-none absolute inset-0">{/* On top, but never in the way of the mouse. */}
          {by === 'x' && <span className="absolute inset-y-0 w-px bg-neutral-400" style={{ left: `${px(mark.x)}%` }} />}{/* The guide line. */}
          {mark.rows.map((r, k) => r.y != null && ( // A ringed dot on each line.
            <span key={k} className="absolute h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-ink" // White ring,
              style={{ left: `${px(mark.x)}%`, top: `${py(r.y)}%`, background: r.colour ?? '#000' }} /> // filled with the line's colour.
          ))}
          <div className="absolute z-10 w-max border border-ink bg-black px-2.5 py-1.5 text-xs leading-relaxed text-neutral-200" // The note.
            style={{ left: `${px(mark.x)}%`, maxWidth: `min(15rem, max(8rem, calc(${Math.max(px(mark.x), 100 - px(mark.x))}% - 4px)))`, top: by === 'x' ? 0 : `${py(mark.rows[0]?.y ?? top)}%`, // Beside the point, never wider than the room on that side,
              transform: `translate(${px(mark.x) > 50 ? 'calc(-100% - 12px)' : '12px'}, ${by === 'point' && py(mark.rows[0]?.y ?? top) > 60 ? '-100%' : '0'})` }}>{/* on the side with more room. */}
            <div className="font-semibold text-ink">{mark.title}</div>{/* What point this is. */}
            {mark.rows.map((r, k) => ( // One line per value.
              <div key={k} className="flex items-center gap-1.5">{/* Colour and value. */}
                {r.colour && <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: r.colour }} />}{r.text}{/* Which line, and its exact value. */}
              </div> // End: colour and value.
            ))}
          </div>{/* End: the note. */}
        </div> // End: the note layer.
      )}
      <span className="sr-only" aria-live="polite">{mark && [mark.title, ...mark.rows.map((r) => r.text)].join(', ')}</span>{/* Read aloud by screen readers. */}
    </div>{/* End: the chart. */}
    </div> // End: the outer box.
  )
}
