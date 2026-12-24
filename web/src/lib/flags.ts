// WHAT: turns marshal sectors into turns: which part of the lap a yellow flag covers, and the words for it.
// WHY: race control says "yellow in track sector 7". Nobody knows where that is, but "Turns 6-7" everyone does.
// LIMITS: a flag covers a whole stretch of track, so it names every turn in it, not the exact spot of the incident.
import type { Flag, Frame, Track } from './types' // Data shapes.

const MESSAGES: Record<Flag, string> = { // What race control would show for each flag.
  GREEN: '', SC: 'Safety car deployed', SC_IN: 'Safety car in this lap', // Normal racing: nothing. The real safety car.
  VSC: 'Virtual safety car deployed', VSC_END: 'Virtual safety car ending', RED: 'Red flag: race stopped', // No car on track: everyone slows down. Race stopped.
  STANDING: 'Race restart: standing start', ROLLING: 'Race restart: rolling start', RESTART: 'Race restart', CHEQUERED: 'Chequered flag', // After a red flag; the end.
}

export function sectorSpan(sectors: number[], n: number): [number, number] | null { // Where marshal sector n starts and ends, as fractions of the lap; null if not known.
  if (n < 1 || n > sectors.length) return null // We do not know this sector.
  const from = sectors[n - 1], to = sectors[n % sectors.length] // It runs to the start of the next one; the last runs to the first.
  return [from, to < from ? to + 1 : to] // Past the finish line: count on above 1.
}

export function ranges(numbers: number[]): string { // [3, 4, 5, 9] -> "3-5, 9".
  const out: number[][] = [] // Runs of neighbours.
  for (const n of [...new Set(numbers)].sort((a, b) => a - b)) { // In order, once each.
    if (out.length && n === out[out.length - 1][1] + 1) out[out.length - 1][1] = n // Next in line: make the run longer.
    else out.push([n, n]) // Start a new run.
  }
  return out.map(([a, b]) => (a === b ? `${a}` : `${a}-${b}`)).join(', ') // As text.
}

export function placeOf(yellow: Frame['yellow'], track: Track | null): string { // Where the yellow flags are: "Turn 4", "Turns 6-7", "after Turn 11" or "sector 7".
  const corners = track?.corners ?? [], spans = yellow.map((y) => sectorSpan(track?.sectors ?? [], y.sector)) // The stretches of track.
  if (!corners.length || spans.some((s) => !s)) return `sector${yellow.length > 1 ? 's' : ''} ${ranges(yellow.map((y) => y.sector))}` // Not on our map: race control's own number.
  const inside = corners.filter((c) => spans.some((s) => (c.progress >= s![0] && c.progress < s![1]) || c.progress + 1 < s![1])) // Turns inside them (+1: a stretch over the finish line).
  if (inside.length) return `Turn${inside.length > 1 ? 's' : ''} ${ranges(inside.map((c) => c.number))}` // Name them.
  const from = spans[0]![0], before = corners.filter((c) => c.progress <= from) // A straight: name the turn before it.
  return `after Turn ${(before.length ? before : corners).reduce((a, b) => (b.progress > a.progress ? b : a)).number}` // Before Turn 1: the last turn of the lap.
}

export function messageFor(frame: Frame | null, track: Track | null): { text: string; colour: 'red' | 'yellow' | 'white' } | null { // The one message to show now; null = nothing.
  if (!frame) return null // Not loaded yet.
  if (frame.flag !== 'GREEN') return { text: MESSAGES[frame.flag], colour: frame.flag === 'RED' ? 'red' : frame.flag.includes('SC') ? 'yellow' : 'white' } // Track-wide messages come first.
  if (!frame.yellow.length) return null // All clear.
  const worst = frame.yellow.filter((y) => y.double) // Double yellow = be ready to stop.
  return { text: `${worst.length ? 'Double yellow' : 'Yellow flag'}: ${placeOf(worst.length ? worst : frame.yellow, track)}`, colour: 'yellow' } // The most serious ones.
}
