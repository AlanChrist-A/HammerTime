// WHAT: draws the circuit and every car on a <canvas>. Cars sit at their lap progress along the outline (an estimate).
// WHY: canvas draws 20 moving dots quickly on any phone.
// LOOK: a programme's circuit map: a thin white-ink line, numbered corners beside it, a red start line, cars as team dots.
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react' // Run drawing code after render; hold the canvas; remember the width.
import { placeLabels, type Box, type Memo } from '../lib/labels' // Steady places for the driver names.
import { sectorSpan } from '../lib/flags' // Where a yellow flag is.
import { fit, freeCorner, pointAt } from '../lib/track' // Outline -> pixels; an empty corner; progress -> x/y.
import type { Frame } from '../lib/types' // Data shape.

interface Props { // Inputs.
  points: [number, number][] // The outline, 0-1 box.
  frame: Frame | null // Where every car is right now.
  colours: Map<string, string> // Team colour per driver code.
  highlight?: string // The car picked in the timing list, drawn bigger.
  sectors?: number[] // Where each marshal sector starts, for yellow flags.
  corners?: { number: number; progress: number }[] // Official corner numbers, as a fraction of the lap.
  maxHeight?: number // Fit inside this many CSS pixels of height (the cover map); default: as tall as the width needs.
  action?: ReactNode // A button to print in an empty corner of the map; below the map if no corner is empty.
}

const BTN_W = 178, BTN_H = 48 // Space the button needs, in pixels.

const INK = '#f4f1ea', DIM = '#8d887d', FAINT = '#6b675e' // White ink, thinned ink and faint ink (match index.css).
const AMBER = '#fdc700', BLUE = '#3b82f6' // Yellow flags and the safety car's lights, as in the message; blue flags.

export default function TrackMap({ points, frame, colours, highlight, corners = [], sectors, maxHeight, action }: Props) { // The component.
  const ref = useRef<HTMLCanvasElement>(null) // The canvas element.
  const memo = useRef(new Map<string, Memo>()) // Where each driver name was last frame, so names glide instead of jumping.
  const [width, setWidth] = useState(0) // On-screen width; a change (phone turned, window resized) means redraw.

  useEffect(() => { // Watch the canvas width.
    const obs = new ResizeObserver(([e]) => setWidth(e.contentRect.width)) // Called whenever the size changes.
    if (ref.current) obs.observe(ref.current) // Start watching.
    return () => obs.disconnect() // Stop when the map leaves the page.
  }, []) // Run once, when the map appears.

  const button = !!action // Is there a button to place?
  const spot = useMemo(() => { // The empty corner for the button.
    if (!button || !width) return null // No button, or the size is not known yet.
    const { h, X, Y } = fit(points, width, maxHeight) // Where the track is on screen.
    return freeCorner(points.map(([x, y]) => [X(x), Y(y)]), width, h, BTN_W, BTN_H) // The first corner it does not touch.
  }, [button, points, width, maxHeight]) // Only when the map changes, not on every frame.

  useEffect(() => { // Redraw whenever the frame or outline changes.
    const canvas = ref.current // The element.
    if (!canvas) return // Not on screen yet.
    const dpr = window.devicePixelRatio || 1 // Phone screens have 2-3 pixels per CSS pixel; draw sharp.
    const w = width || canvas.clientWidth // Width on screen (set by CSS).
    const { h, X, Y } = fit(points, w, maxHeight) // Canvas height, and map x/y -> canvas x/y.
    canvas.width = w * dpr // Real pixel width.
    canvas.height = h * dpr // Real pixel height.
    canvas.style.height = `${h}px` // On-screen height.
    const ctx = canvas.getContext('2d')! // The drawing tool.
    ctx.scale(dpr, dpr) // Draw in CSS pixels from now on.

    ctx.beginPath() // Trace the outline.
    points.forEach(([x, y], i) => (i ? ctx.lineTo(X(x), Y(y)) : ctx.moveTo(X(x), Y(y)))) // Join every point.
    ctx.closePath() // Back to the start.
    ctx.lineJoin = 'round' // Smooth corners.
    ctx.lineWidth = 2.25; ctx.strokeStyle = INK; ctx.stroke() // The track: one thin white-ink line on black.

    for (const y of frame?.yellow ?? []) { // Colour the stretch of track under each yellow flag.
      const span = sectorSpan(sectors ?? [], y.sector) // Where it is.
      if (!span) continue // Not known: the message gives the sector number.
      ctx.beginPath() // Trace that stretch.
      for (let k = 0; k <= 40; k++) { const [a, b] = pointAt(points, span[0] + ((span[1] - span[0]) * k) / 40); ctx.lineTo(X(a), Y(b)) } // In 40 small steps.
      ctx.lineWidth = y.double ? 8 : 5; ctx.strokeStyle = AMBER; ctx.stroke() // Thicker for a double yellow.
    }

    const [sx, sy] = points[0], [nx, ny] = points[1] // The start line and the next point (its direction).
    const ang = Math.atan2(Y(ny) - Y(sy), X(nx) - X(sx)) // Direction of travel at the line.
    ctx.save(); ctx.translate(X(sx), Y(sy)); ctx.rotate(ang) // Draw the start line across the track.
    ctx.fillStyle = '#e10600'; ctx.fillRect(-1.5, -10, 3, 20); ctx.restore() // A red bar.

    ctx.font = '600 11px "Geist Variable", system-ui' // Driver label type.
    const cars = frame?.cars ?? [] // Running order, leader first.
    const at = cars.map((car) => pointAt(points, car.progress)) // Where each car is (estimated).
    const few = w < 640 // Narrow map (phones): name only the first three cars and the picked one.
    const names = cars.map((car, i) => { // What the name placer needs to know about each car.
      const [ax, ay] = pointAt(points, car.progress - 0.006), [bx, by] = pointAt(points, car.progress + 0.006) // Just behind and just ahead on the track.
      const dx = X(bx) - X(ax), dy = Y(by) - Y(ay), len = Math.hypot(dx, dy) || 1 // Direction of the track here.
      const big = car.driver === highlight // Picked in the timing list?
      const want = big || (car.status !== 'stopped' && (!few || i < 3)) // Cars out of the race keep a faded dot but no name, unless picked.
      return { id: car.driver, x: X(at[i][0]), y: Y(at[i][1]), nx: dy / len, ny: -dx / len, w: ctx.measureText(car.driver).width, want } // Names prefer the side without corner numbers (14 px on the other side).
    })
    const sc = frame?.safety_car ?? null // Where the safety car is, or null when it is not on track.
    const place = (progress: number) => { const [x, y] = pointAt(points, progress); return [X(x), Y(y)] } // Lap fraction -> pixels.
    if (sc !== null) { // Name the safety car too, on phones as well.
      const [ax, ay] = place(sc - 0.006), [bx, by] = place(sc + 0.006), len = Math.hypot(bx - ax, by - ay) || 1 // Direction of the track here.
      names.push({ id: 'SC', x: place(sc)[0], y: place(sc)[1], nx: (by - ay) / len, ny: (ax - bx) / len, w: ctx.measureText('SC').width, want: true }) // Same side as the drivers' names.
    }
    const first = (id: string) => Number(id === 'SC') * 2 + Number(id === highlight) // Who chooses a place first.
    names.sort((a, b) => first(b.id) - first(a.id)) // The safety car, then the picked car, then running order.
    const taken: Box | null = spot && [spot[0], spot[1], spot[0] + BTN_W, spot[1] + BTN_H] // The button's space.
    const labels = placeLabels(memo.current, names, w, taken, performance.now()) // Where every name goes.

    ctx.font = '600 10px "Geist Variable", system-ui'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle' // Corner number type.
    ctx.fillStyle = DIM // Thinned ink.
    for (const c of corners) { // Number each corner beside the track, like a programme map.
      const [ax, ay] = pointAt(points, c.progress), [bx, by] = pointAt(points, (c.progress + 0.004) % 1) // The corner and a step on.
      const dx = X(bx) - X(ax), dy = Y(by) - Y(ay), len = Math.hypot(dx, dy) || 1 // Direction along the track.
      const cx = X(ax) - (dy / len) * 14, cy = Y(ay) + (dx / len) * 14 // 14 px to one side of the line.
      const room = labels.map((l) => 1 - l.alpha * (1 - Math.min(1, Math.max(0, Math.max(Math.abs(l.x - cx) - 22, Math.abs(l.y - cy) - 11) / 8)))) // Per name: 0 = on top of this number, 1 = well clear of it.
      ctx.globalAlpha = Math.min(1, ...room) // The number fades out as a name passes over it, and back in after.
      ctx.fillText(String(c.number), cx, cy) // The corner number.
    }

    ctx.font = '600 11px "Geist Variable", system-ui' // Back to name type, printed round its middle.
    for (const l of labels) { // Each name in its place.
      if (l.alpha < 0.02) continue // Hidden.
      ctx.globalAlpha = l.alpha // Fading in or out.
      const car = names.find((n) => n.id === l.id)! // Its dot.
      if (l.out > 0.3) { // In the second row: a thin line ties the name to its dot.
        const far = Math.hypot(l.x - car.x, l.y - car.y) // Distance to the name.
        ctx.beginPath(); ctx.moveTo(car.x + ((l.x - car.x) / far) * 7, car.y + ((l.y - car.y) / far) * 7); ctx.lineTo(l.x, l.y) // From the dot's edge to the name.
        ctx.lineWidth = 1; ctx.strokeStyle = FAINT; ctx.stroke() // Faint.
      }
      ctx.lineWidth = 4; ctx.strokeStyle = '#000000' // Pen for the black edge.
      ctx.strokeText(l.id, l.x, l.y) // The black edge keeps it readable over the track line.
      ctx.fillStyle = l.id === 'SC' ? AMBER : l.id === highlight ? INK : DIM; ctx.fillText(l.id, l.x, l.y) // Yellow for the safety car, white for the picked car, thinned ink for the rest.
    }
    for (let i = cars.length - 1; i >= 0; i--) { // Dots after the names, so a name never hides a car; leader last so it sits on top.
      const car = cars[i], [x, y] = at[i], big = car.driver === highlight // This car; picked in the timing list?
      ctx.globalAlpha = car.status === 'stopped' ? 0.25 : 1 // Faded once finished or retired.
      ctx.beginPath() // One dot...
      ctx.arc(X(x), Y(y), big ? 8 : 5.5, 0, 2 * Math.PI) // ...bigger when picked...
      ctx.fillStyle = colours.get(car.driver) ?? '#aaa599' // ...in the team colour...
      ctx.fill() // Paint it.
      ctx.lineWidth = 2; ctx.strokeStyle = frame?.car_flags?.[car.number]?.kind === 'BLUE' ? BLUE : big ? INK : '#000000' // ...ringed in black so it stands off the white line
      ctx.stroke() // (white ring = picked, blue ring = shown a blue flag).
    }
    ctx.globalAlpha = 1 // Reset for next time.
    if (sc !== null) { // The safety car, on top of everything.
      const [x, y] = place(sc) // Its place (estimated).
      ctx.beginPath(); ctx.arc(x, y, 9, 0, 2 * Math.PI); ctx.fillStyle = '#000000'; ctx.fill() // Black disc, so it stands off the line and the other dots.
      if (frame!.flag === 'SC') { ctx.lineWidth = 2; ctx.strokeStyle = AMBER; ctx.stroke() } // A ring = lights on. They go out when it is called in, as on the real car.
      ctx.beginPath(); ctx.arc(x, y, 5.5, 0, 2 * Math.PI); ctx.fillStyle = AMBER; ctx.fill() // The car itself.
    }
  }, [points, frame, colours, highlight, width, corners, sectors, maxHeight, spot]) // Redraw when any of these change.

  return ( // The map, and its button if it has one.
    <div className="relative">{/* The button is placed inside this box. */}
      <canvas ref={ref} className="block w-full" />{/* Full width of its box; height is set above. */}
      {action && (spot // Is there an empty corner?
        ? <div className="absolute z-10" style={{ left: spot[0], top: spot[1], width: BTN_W }}>{action}</div> // Yes: in it.
        : <div className="relative z-10 flex justify-center pb-4">{action}</div>)}{/* No: under the map. */}
    </div> // End: the map and its button.
  )
}
