// WHAT: the maths for the Driver compare page (Phase 10): where along the lap one driver gains or loses time.
// HOW: every trace has a point every 10 m. Time to cover 10 m = 10 / speed (speed in m/s). Adding these up gives
//      "seconds since the line" at each point. The gap at a point = driver B's time there minus driver A's.
import type { TracePoint } from './types' // Data shape.

export function elapsed(points: TracePoint[]): Map<number, number> { // distance_m -> seconds since the line.
  const out = new Map<number, number>() // The answer.
  let t = 0 // Running time.
  points.forEach((p, i) => { // Walk along the lap.
    if (i > 0) { // The first point is the start, time 0.
      const prev = points[i - 1] // The point before.
      const ms = Math.max((prev.speed + p.speed) / 2, 1) / 3.6 // Average speed of this step in m/s (at least 1 km/h, so no divide by 0).
      t += (p.distance_m - prev.distance_m) / ms // Time for this step.
    }
    out.set(p.distance_m, t) // Save the time at this distance.
  })
  return out // The gap at every point.
}

export function timeDelta(a: TracePoint[], b: TracePoint[]): { distance_m: number; delta: number }[] { // B minus A along the lap.
  const ta = elapsed(a), tb = elapsed(b) // Times for both drivers.
  return [...ta.keys()].filter((d) => tb.has(d)) // Only distances both traces have.
    .map((d) => ({ distance_m: d, delta: Math.round((tb.get(d)! - ta.get(d)!) * 1000) / 1000 })) // Above 0 = B is behind A here.
}
