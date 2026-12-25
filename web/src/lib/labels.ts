// WHAT: decides where each driver's name sits beside their dot on the map.
// WHY: choosing a fresh spot on every frame made names jump and vanish. Here each name remembers its side of the track,
//      moves only to make way for another name, and glides there instead of jumping. In a tight pack a name may use a
//      second row further out. Names may cross the track line: they are printed with a black edge, so they stay readable.
export type Box = [number, number, number, number] // Left, top, right, bottom, in pixels.
export interface Car { id: string; x: number; y: number; nx: number; ny: number; w: number; want: boolean } // Dot place, direction pointing away from the track (length 1), name width, should it have a name?
export interface Memo { spot: number; angle: number; out: number; alpha: number; shown: boolean; changed: number; now: number; x: number; y: number } // What one name remembers between frames.

const GAP = 9, TALL = 13 // Pixels from the dot's centre to the name; height of a name.
const SPOTS = [1, -1, 2, -2] // Where a name can go: the sign is the side of the track, 2 = the second row.
const HOLD = 1200, BACK = 400 // A name stays in the second row at least HOLD ms, and stays hidden at least BACK ms.
const SPIN = 0.006 // Fastest turn round the dot, in radians per ms (half a circle takes about half a second).

const meet = (a: Box, b: Box) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3] // Do two boxes overlap?

function centre(c: Car, angle: number, out: number, width: number): [number, number] { // Middle of the name at this angle from the dot; out: 0 = beside the dot, 1 = second row.
  const cos = Math.cos(angle), sin = Math.sin(angle) // The direction as x and y.
  const far = GAP + Math.abs(cos) * c.w * (0.5 + out) + Math.abs(sin) * TALL * (0.5 + out) // Far enough that the name's edge clears the dot at any angle.
  return [Math.min(width - c.w / 2 - 1, Math.max(c.w / 2 + 1, c.x + cos * far)), Math.max(TALL / 2 + 1, c.y + sin * far)] // Kept inside the map's left, right and top edges.
}

export function placeLabels(memo: Map<string, Memo>, cars: Car[], width: number, button: Box | null, now: number) { // One frame; cars in order of importance. Gives each name's middle, its opacity and how far out it is.
  const held = new Map<string, Box>() // The space each visible name holds, so nobody moves onto it.
  if (button) held.set('button', button) // The button on the map holds its corner.
  const placed = new Set(['button']) // Names already settled in this frame (the more important ones).
  const angleOf = (c: Car, spot: number) => Math.atan2(c.ny * spot, c.nx * spot) // Straight away from the track, on one side or the other.
  const boxOf = (c: Car, spot: number, grow = 0): Box => { // The space a name takes there.
    const [x, y] = centre(c, angleOf(c, spot), Math.abs(spot) - 1, width) // Its middle.
    return [x - c.w / 2 - 2 - grow, y - TALL / 2 - grow, x + c.w / 2 + 2 + grow, y + TALL / 2 + grow] // Its edges.
  }
  const isFresh = (c: Car, old?: Memo) => !old || now - old.now > 600 || Math.hypot(c.x - old.x, c.y - old.y) > 60 // New car, long pause, or the visitor jumped in time: place it at once, no gliding.
  for (const c of cars) { const old = memo.get(c.id); if (c.want && old?.shown && !isFresh(c, old)) held.set(c.id, boxOf(c, old.spot)) } // Everyone starts by holding their old place.
  return cars.map((c) => { // Each car, most important first.
    const old = memo.get(c.id), fresh = !old || isFresh(c, old) // What this name did last frame.
    const clear = (spot: number, stay = false, grow = 0) => { // Is that place free of other names?
      const b = boxOf(c, spot, grow) // The space.
      return ![...held].some(([id, q]) => id !== c.id && (!stay || placed.has(id)) && meet(b, q)) // When staying put, only more important names count: the other one moves.
    }
    const ready = fresh || now - old.changed > HOLD // Has it kept its place long enough to change by choice?
    let spot = fresh ? 1 : old.spot // Start from where it is.
    if (!clear(spot, true)) { // Another name needs this place.
      const free = SPOTS.filter((q) => clear(q)) // The places nobody holds.
      spot = free.find((q) => { const b = boxOf(c, q); return !cars.some((o) => o !== c && meet(b, [o.x - 6, o.y - 6, o.x + 6, o.y + 6])) }) ?? free[0] ?? spot // Best one without a car on it, else the first.
    } else if (ready && Math.abs(spot) > 1) spot = SPOTS.slice(0, 2).find((q) => clear(q, false, 4)) ?? spot // Come back from the second row once there is room to spare.
    const shown = c.want && (fresh || old.shown ? clear(spot, true) : now - old.changed > BACK && clear(spot, false, 4)) // Hide if every place is full; come back only with some room to spare.
    if (shown) held.set(c.id, boxOf(c, spot)); else held.delete(c.id) // Hold the new space, or give it up.
    placed.add(c.id) // Settled for this frame.
    const dt = fresh ? Infinity : now - old.now // Time since the last frame, in ms.
    const ease = 1 - Math.exp(-dt / 110) // How much of the remaining way to go in this frame (1 = all of it).
    const turn = fresh ? 0 : Math.atan2(Math.sin(angleOf(c, spot) - old.angle), Math.cos(angleOf(c, spot) - old.angle)) // How far to turn round the dot, the short way.
    const angle = fresh ? angleOf(c, spot) : old.angle + Math.sign(turn) * Math.min(Math.abs(turn) * ease, SPIN * dt) // Glide there smoothly.
    const row = Math.abs(spot) - 1, out = fresh ? row : old.out + (row - old.out) * ease // Slide to the second row or back.
    const alpha = fresh ? Number(shown) : old.alpha + (Number(shown) - old.alpha) * ease // Fade in or out just as gently.
    const changed = fresh ? -Infinity : spot !== old.spot || shown !== old.shown ? now : old.changed // When it last changed its mind.
    memo.set(c.id, { spot, angle, out, alpha, shown, changed, now, x: c.x, y: c.y }) // Remember for the next frame.
    const [x, y] = centre(c, angle, out, width) // Where to print it now.
    return { id: c.id, x, y, alpha, out } // Done.
  })
}
