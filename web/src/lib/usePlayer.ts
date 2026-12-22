// WHAT: a React "hook" that runs a replay and gives the page the current frame plus play/pause/speed/seek buttons.
//       mode "browser": replays the timeline right here, every screen refresh (smooth, works on the public site).
//       mode "live": the local API's WebSocket sends 4 frames a second (only when `hammer serve` runs).
// WHY: the page draws the same way whichever mode is on.
import { useEffect, useRef, useState } from 'react' // React tools: run code on changes, keep values, keep state.
import { ReplayClock, ReplaySource } from './replay' // The browser replay.
import type { Frame } from './types' // Data shape.

export type Mode = 'browser' | 'live' // The two sources.

export function usePlayer(source: ReplaySource | null, sessionKey: number, mode: Mode) { // Called by the Replay page.
  const [frame, setFrame] = useState<Frame | null>(null) // What to draw now.
  const [playing, setPlaying] = useState(false) // For the play/pause button.
  const [speed, setSpeedState] = useState(8) // Current speed; 8x by default so a race takes ~12 minutes (the home page sets 1x).
  const clock = useRef<ReplayClock | null>(null) // Browser mode's stopwatch (a ref: changing it does not redraw).
  const ws = useRef<WebSocket | null>(null) // Live mode's connection.

  useEffect(() => { // Start (and later stop) the chosen mode whenever the race or mode changes.
    if (!source) return // Data not loaded yet.
    if (mode === 'browser') { // Browser replay.
      const c = new ReplayClock(source.duration) // New stopwatch at t = 0.
      c.setSpeed(speed) // Use the chosen speed.
      clock.current = c // Keep it for the buttons.
      setFrame(source.frame(0)) // Show the grid.
      let last = performance.now() // Time of the previous screen refresh, in ms.
      let id = 0 // The id of the next refresh request, so we can cancel it.
      const loop = (now: number) => { // Runs on every screen refresh (about 60 times a second).
        const t = c.tick((now - last) / 1000) // Real seconds since last refresh -> new race time.
        last = now // Remember for the next refresh.
        if (c.playing) setFrame(source.frame(t)) // Only redraw while playing.
        setPlaying(c.playing) // The clock stops itself at the end.
        id = requestAnimationFrame(loop) // Ask for the next refresh.
      }
      id = requestAnimationFrame(loop) // Start the loop.
      return () => cancelAnimationFrame(id) // Clean-up when leaving the page or switching mode.
    }
    const proto = location.protocol === 'https:' ? 'wss' : 'ws' // Secure page -> secure WebSocket.
    const sock = new WebSocket(`${proto}://${location.host}/api/sessions/${sessionKey}/replay`) // Through Vite's proxy.
    ws.current = sock // Keep it for the buttons.
    sock.onopen = () => sock.send(JSON.stringify({ cmd: 'speed', value: speed })) // Tell the server our speed.
    sock.onmessage = (e) => { // Each message from the server.
      const msg = JSON.parse(e.data) // Text -> data.
      if (msg.type === 'frame') setFrame(msg as Frame) // A new frame: draw it.
    }
    setPlaying(false) // The server starts paused.
    return () => sock.close() // Clean-up: hang up.
    // eslint-disable-next-line react-hooks/exhaustive-deps -- speed is applied by setSpeed below, not by restarting.
  }, [source, sessionKey, mode]) // Restart when the race or the mode changes.

  const send = (msg: object) => ws.current?.send(JSON.stringify(msg)) // Live mode: send one command.
  return { // What the page uses.
    frame, playing, speed, // State to show.
    duration: source?.duration ?? 0, // Race length, for the time slider.
    toggle() { // Play/pause button.
      const next = !playing // The new state.
      if (mode === 'browser' && clock.current) clock.current.playing = next // Browser: flip the clock.
      else send({ cmd: next ? 'play' : 'pause' }) // Live: tell the server.
      setPlaying(next) // Update the button.
    },
    setSpeed(s: number) { // Speed buttons.
      if (mode === 'browser') clock.current?.setSpeed(s) // Browser clock.
      else send({ cmd: 'speed', value: s }) // Server clock.
      setSpeedState(s) // Highlight the chosen button.
    },
    seek(t: number) { // Time slider.
      if (mode === 'browser' && clock.current && source) { clock.current.seek(t); setFrame(source.frame(clock.current.t)) } // Jump and redraw.
      else send({ cmd: 'seek', t }) // Live: the server sends the new frame.
    },
  }
}
