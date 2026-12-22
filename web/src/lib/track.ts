// WHAT: turns a car's lap progress (0-1) into an x/y point on the circuit outline.
// WHY: we have no real car positions, so a car at progress 0.5 is drawn half way along the outline (an ESTIMATE).
import type { Track } from './types' // Data shape.

type Pt = [number, number] // One x/y point.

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

const PAD = 30 // Empty border inside the map, so dots, labels and corner numbers at the edge are not cut off.

export function fit(points: Pt[], w: number, maxHeight?: number) { // Fits an outline into a map w pixels wide: gives its height and the x/y converters.
  const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]) // All x and all y.
  const minX = Math.min(...xs), minY = Math.min(...ys) // Bottom-left of the outline.
  const bw = Math.max(...xs) - minX, bh = Math.max(...ys) - minY // Outline width and height.
  const byWidth = (w - 2 * PAD) / bw // Scale that fills the width...
  const scale = maxHeight ? Math.min(byWidth, (maxHeight - 2 * PAD) / bh) : byWidth // ...unless that would be too tall.
  const h = maxHeight ?? bh * scale + 2 * PAD // Map height.
  const ox = (w - bw * scale) / 2, oy = (h - bh * scale) / 2 // Centre the outline.
  return { h, X: (x: number) => ox + (x - minX) * scale, Y: (y: number) => h - oy - (y - minY) * scale } // Canvas y grows downwards.
}

const EDGE = 20, CLEAR = 22 // Pixels from the map's edge to the button, and from the button to the track (room for car dots).

export function freeCorner(line: Pt[], w: number, h: number, bw: number, bh: number): Pt | null { // Top-left point for a bw x bh button in an empty corner of the map.
  const right = w - bw - EDGE, low = h - bh - EDGE // Where the button sits at the right and at the bottom.
  const spots: Pt[] = [[right, low], [EDGE, low], [right, EDGE], [EDGE, EDGE]] // Bottom corners first, then the top ones.
  const clear = ([x, y]: Pt) => !line.some(([a, b]) => a > x - CLEAR && a < x + bw + CLEAR && b > y - CLEAR && b < y + bh + CLEAR) // The track stays out of it.
  if (right < EDGE || low < EDGE) return null // The map is too small for the button.
  return spots.find(clear) ?? null // null = this circuit fills every corner, so the button goes below the map.
}
