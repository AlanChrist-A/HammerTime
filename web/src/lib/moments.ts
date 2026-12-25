// WHAT: picks the key moment to show on the replay right now, e.g. "Verstappen takes the lead from Hamilton".
// WHY: at 8x speed ten race seconds pass in a blink, so a line must stay for a fixed REAL time, whatever the speed.
import type { Moment } from './types' // Data shape.

const SHOW_S = 12 // CHANGE ME: real seconds a moment stays on screen.

export function momentAt(moments: Moment[], t: number, speed: number): Moment | null { // The moment to show at race time t; null = nothing just happened.
  const fresh = moments.filter((m) => m.t <= t && t < m.t + SHOW_S * speed * (m.source ? 2 : 1)) // Just happened. The famous stories are longer, so they stay twice as long.
  return fresh.findLast((m) => m.source && t < m.t + SHOW_S / 2 * speed) ?? fresh.at(-1) ?? null // The newest one, but a famous story is not pushed away in its first 6 seconds.
}
