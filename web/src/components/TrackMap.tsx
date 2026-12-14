// WHAT: draws the circuit and every car on a <canvas>. Cars sit at their lap progress along the outline (an estimate).
// WHY: canvas draws 20 moving dots quickly on any phone.
import { useEffect, useRef, useState } from 'react' // Run drawing code after render; hold the canvas; remember the width.
import { pointAt } from '../lib/track' // Progress -> x/y.
import type { Frame } from '../lib/types' // Data shape.

interface Props { points: [number, number][]; frame: Frame | null; colours: Map<string, string>; highlight?: string } // Inputs.

export default function TrackMap({ points, frame, colours, highlight }: Props) { // The component.
  const ref = useRef<HTMLCanvasElement>(null) // The canvas element.
  const [width, setWidth] = useState(0) // On-screen width; a change (phone turned, window resized) means redraw.

  useEffect(() => { // Watch the canvas width.
    const obs = new ResizeObserver(([e]) => setWidth(e.contentRect.width)) // Called whenever the size changes.
    if (ref.current) obs.observe(ref.current) // Start watching.
    return () => obs.disconnect() // Stop when the map leaves the page.
  }, []) // Run once, when the map appears.

  useEffect(() => { // Redraw whenever the frame or outline changes.
    const canvas = ref.current // The element.
    if (!canvas) return // Not on screen yet.
    const dpr = window.devicePixelRatio || 1 // Phone screens have 2-3 pixels per CSS pixel; draw sharp.
    const w = width || canvas.clientWidth // Width on screen (set by CSS).
    const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]) // All x and all y.
    const bw = Math.max(...xs) - Math.min(...xs), bh = Math.max(...ys) - Math.min(...ys) // Outline width and height.
    const pad = 24 // Empty border so dots at the edge are not cut off.
    const scale = (w - 2 * pad) / bw // Fit the outline's width to the canvas.
    const h = bh * scale + 2 * pad // Height that keeps the circuit's shape.
    canvas.width = w * dpr // Real pixel width.
    canvas.height = h * dpr // Real pixel height.
    canvas.style.height = `${h}px` // On-screen height.
    const ctx = canvas.getContext('2d')! // The drawing tool.
    ctx.scale(dpr, dpr) // Draw in CSS pixels from now on.
    const X = (x: number) => pad + (x - Math.min(...xs)) * scale // Map x -> canvas x.
    const Y = (y: number) => h - pad - (y - Math.min(...ys)) * scale // Map y -> canvas y (canvas y grows downwards).

    const path = () => { // Traces the outline once (used twice below).
      ctx.beginPath() // Start a new shape.
      points.forEach(([x, y], i) => (i ? ctx.lineTo(X(x), Y(y)) : ctx.moveTo(X(x), Y(y)))) // Join every point.
      ctx.closePath() // Back to the start.
    }
    ctx.lineJoin = 'round' // Smooth corners.
    path(); ctx.lineWidth = 9; ctx.strokeStyle = '#161616'; ctx.stroke() // Soft dark verge under the track.
    path(); ctx.lineWidth = 2.5; ctx.strokeStyle = '#f5f5f5'; ctx.stroke() // The track: a thin white line on black.
    const [sx, sy] = points[0] // The finish line.
    ctx.fillStyle = '#e10600' // Hammer red: the one accent on the map.
    ctx.fillRect(X(sx) - 1.5, Y(sy) - 9, 3, 18) // A small bar across the track.

    ctx.font = '600 11px "Archivo Variable", system-ui' // Label font, same as the site.
    for (const car of [...(frame?.cars ?? [])].reverse()) { // Draw the leader last, so it sits on top.
      const [x, y] = pointAt(points, car.progress) // Where this car is (estimated).
      const big = car.driver === highlight // The car picked in the tower.
      ctx.globalAlpha = car.status === 'stopped' ? 0.25 : 1 // Faded once finished or retired.
      ctx.beginPath() // One dot...
      ctx.arc(X(x), Y(y), big ? 8 : 5.5, 0, 2 * Math.PI) // A circle for this car: bigger when highlighted.
      ctx.fillStyle = colours.get(car.driver) ?? '#a3a3a3' // ...in the team colour...
      ctx.fill() // Paint it.
      ctx.lineWidth = big ? 2.5 : 2; ctx.strokeStyle = big ? '#ffffff' : '#000000' // ...with a black ring so it stands out
      ctx.stroke() // from the white track (white ring = picked).
      ctx.fillStyle = big ? '#ffffff' : '#a3a3a3' // Grey code; white for the picked car.
      ctx.fillText(car.driver, X(x) + 9, Y(y) - 7) // The driver code next to the dot.
    }
    ctx.globalAlpha = 1 // Reset for next time.
  }, [points, frame, colours, highlight, width]) // Redraw when any of these change.

  return <canvas ref={ref} className="w-full" /> // Full width of its box; height is set above.
}
