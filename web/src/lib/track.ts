// WHAT: turns a car's lap progress (0-1) into an x/y point on the circuit outline.
// WHY: we have no real car positions, so a car at progress 0.5 is drawn half way along the outline (an ESTIMATE).
import type { Track } from './types' // Data shape.

export function ovalPoints(n = 200): [number, number][] { // A plain oval, used until the real outline is downloaded.
  return Array.from({ length: n }, (_, i) => { // n points round the oval.
    const a = (i / n) * 2 * Math.PI // Angle of point i.
    return [0.5 + 0.5 * Math.cos(a), 0.25 + 0.25 * Math.sin(a)] // Twice as wide as tall, inside the 0-1 box.
  })
}

export function outline(track: Track | null): { points: [number, number][]; real: boolean } { // The points to draw.
  return track?.points?.length ? { points: track.points, real: true } : { points: ovalPoints(), real: false } // Real or oval.
}

export function pointAt(points: [number, number][], progress: number): [number, number] { // Progress -> x/y.
  const n = points.length // Number of points (evenly spaced, so index ~ distance).
  const f = (((progress % 1) + 1) % 1) * n // Position along the list; % 1 wraps 1.0 back to the line.
  const i = Math.floor(f) // The point just before.
  const k = f - i // How far towards the next point (0-1).
  const [x1, y1] = points[i] // That point...
  const [x2, y2] = points[(i + 1) % n] // ...and the next one (the last point joins the first).
  return [x1 + (x2 - x1) * k, y1 + (y2 - y1) * k] // Straight line between them.
}
