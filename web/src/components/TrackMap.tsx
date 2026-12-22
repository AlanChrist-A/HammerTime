// WHAT: draws the circuit and every car on a <canvas>. Cars sit at their lap progress along the outline (an estimate).
// WHY: canvas draws 20 moving dots quickly on any phone.
// LOOK: a programme's circuit map: a thin white-ink line, numbered corners beside it, a red start line, cars as team dots.
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react' // Run drawing code after render; hold the canvas; remember the width.
import { fit, freeCorner, pointAt } from '../lib/track' // Outline -> pixels; an empty corner; progress -> x/y.
import type { Frame } from '../lib/types' // Data shape.

interface Props { // Inputs.
  points: [number, number][] // The outline, 0-1 box.
  frame: Frame | null // Where every car is right now.
  colours: Map<string, string> // Team colour per driver code.
  highlight?: string // The car picked in the timing list, drawn bigger.
  corners?: { number: number; progress: number }[] // Official corner numbers, as a fraction of the lap.
  maxHeight?: number // Fit inside this many CSS pixels of height (the cover map); default: as tall as the width needs.
  action?: ReactNode // A button to print in an empty corner of the map; below the map if no corner is empty.
}

const BTN_W = 178, BTN_H = 48 // Space the button needs, in pixels.

const INK = '#f4f1ea', DIM = '#8d887d' // White ink and thinned ink (match index.css).

export default function TrackMap({ points, frame, colours, highlight, corners = [], maxHeight, action }: Props) { // The component.
  const ref = useRef<HTMLCanvasElement>(null) // The canvas element.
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

    const [sx, sy] = points[0], [nx, ny] = points[1] // The start line and the next point (its direction).
    const ang = Math.atan2(Y(ny) - Y(sy), X(nx) - X(sx)) // Direction of travel at the line.
    ctx.save(); ctx.translate(X(sx), Y(sy)); ctx.rotate(ang) // Draw the start line across the track.
    ctx.fillStyle = '#e10600'; ctx.fillRect(-1.5, -10, 3, 20); ctx.restore() // A red bar.

    ctx.font = '600 10px "Geist Variable", system-ui'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle' // Corner number type.
    ctx.fillStyle = DIM // Thinned ink.
    const placed: [number, number, number, number][] = [] // Boxes already printed (corner numbers, then labels), so nothing prints over them.
    if (spot) placed.push([spot[0], spot[1], spot[0] + BTN_W, spot[1] + BTN_H]) // The button's corner is taken too.
    for (const c of corners) { // Number each corner beside the track, like a programme map.
      const [ax, ay] = pointAt(points, c.progress), [bx, by] = pointAt(points, (c.progress + 0.004) % 1) // The corner and a step on.
      const dx = X(bx) - X(ax), dy = Y(by) - Y(ay), len = Math.hypot(dx, dy) || 1 // Direction along the track.
      const cx = X(ax) - (dy / len) * 14, cy = Y(ay) + (dx / len) * 14 // 14 px to one side of the line.
      ctx.fillText(String(c.number), cx, cy) // The corner number.
      placed.push([cx - 8, cy - 7, cx + 8, cy + 7]) // Its space is taken.
    }

    ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic'; ctx.font = '600 11px "Geist Variable", system-ui' // Driver label type.
    const cars = frame?.cars ?? [] // Running order, leader first.
    const at = cars.map((car) => pointAt(points, car.progress)) // Where each car is (estimated).
    for (let i = cars.length - 1; i >= 0; i--) { // Dots first, leader last so it sits on top.
      const car = cars[i], [x, y] = at[i], big = car.driver === highlight // This car; picked in the timing list?
      ctx.globalAlpha = car.status === 'stopped' ? 0.25 : 1 // Faded once finished or retired.
      ctx.beginPath() // One dot...
      ctx.arc(X(x), Y(y), big ? 8 : 5.5, 0, 2 * Math.PI) // ...bigger when picked...
      ctx.fillStyle = colours.get(car.driver) ?? '#aaa599' // ...in the team colour...
      ctx.fill() // Paint it.
      ctx.lineWidth = 2; ctx.strokeStyle = big ? INK : '#000000' // ...ringed in black so it stands off the white line
      ctx.stroke() // (white ring = picked).
    }
    const few = w < 640 // Narrow map (phones): label only the first three cars and the picked one.
    const line = points.map(([x, y]) => [X(x), Y(y)]) // The track as canvas points, so labels can keep off the line.
    for (let i = 0; i < cars.length; i++) placed.push([X(at[i][0]) - 6, Y(at[i][1]) - 6, X(at[i][0]) + 6, Y(at[i][1]) + 6]) // Dots are taken space too.
    const onLine = (b: number[]) => line.some(([x, y]) => x > b[0] && x < b[2] && y > b[1] && y < b[3]) // Does the track run through this box?
    cars.forEach((car, i) => { // Labels in running order, so a higher-placed car wins a crowded spot.
      const big = car.driver === highlight // Picked car: always labelled.
      if (few && i > 2 && !big) return // Phones: keep the map readable.
      const px = X(at[i][0]), py = Y(at[i][1]), lw = ctx.measureText(car.driver).width // Dot position, label width.
      const spots: [number, number][] = [[px + 9, py - 7], [px - 9 - lw, py - 7], [px + 9, py + 15], [px - 9 - lw, py + 15]] // Up-right, up-left, down-right, down-left.
      const hits = (b: number[]) => onLine(b) || placed.some((q) => b[0] < q[2] && q[0] < b[2] && b[1] < q[3] && q[1] < b[3]) // Over the track or anything printed?
      const free = spots.map(([x, y]) => [x - 2, y - 10, x + lw + 2, y + 2] as [number, number, number, number]).findIndex((b) => !hits(b)) // First clear spot.
      if (free < 0 && !big) return // Nowhere clear: the dot stands alone.
      const [lx, ly] = spots[Math.max(free, 0)] // Where the label goes.
      const box: [number, number, number, number] = [lx - 2, ly - 10, lx + lw + 2, ly + 2] // Its box.
      placed.push(box) // Claim the space.
      ctx.globalAlpha = car.status === 'stopped' ? 0.25 : 1 // Faded once finished or retired.
      ctx.fillStyle = big ? INK : DIM // Thinned-ink code; white for the picked car.
      ctx.fillText(car.driver, lx, ly) // The driver code next to the dot.
    })
    ctx.globalAlpha = 1 // Reset for next time.
  }, [points, frame, colours, highlight, width, corners, maxHeight, spot]) // Redraw when any of these change.

  return ( // The map, and its button if it has one.
    <div className="relative">{/* The button is placed inside this box. */}
      <canvas ref={ref} className="block w-full" />{/* Full width of its box; height is set above. */}
      {action && (spot // Is there an empty corner?
        ? <div className="absolute z-10" style={{ left: spot[0], top: spot[1], width: BTN_W }}>{action}</div> // Yes: in it.
        : <div className="relative z-10 flex justify-center pb-4">{action}</div>)}{/* No: under the map. */}
    </div>
  )
}
