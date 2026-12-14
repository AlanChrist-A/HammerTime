// WHAT: the row shape of the lap anomaly finder (Phase 18) and two small helpers for the page.
//       The model itself (an Isolation Forest) runs in Python at export time: src/hammer/api/anomaly.py.

export interface AnomalyRow { // One unusual lap.
  driver_number: number // Car number.
  driver: string // Three-letter code.
  lap_number: number // Which lap.
  lap_time: number | null // Lap time in seconds.
  lap_delta: number // Seconds slower (+) or quicker (−) than the driver's median lap.
  t: number // When the lap started, in seconds since the race start (the replay clock).
  score: number // How unusual (higher = more); about 0.4 is normal, above 0.6 is very unusual.
  reason: string // The feature furthest from normal, e.g. "sector 2".
  reason_delta: number // How far off, e.g. +4.43.
  reason_unit: string // "s" or "km/h".
  compound: string | null // Tyre.
  tyre_age: number | null // Tyre age in laps.
  yellow: boolean // A yellow flag was out during the lap (a common, harmless reason for a slow lap).
}

export const LEAD_IN = 5 // CHANGE ME: start the replay this many seconds before the lap begins.

export function reasonText(r: AnomalyRow): string { // "sector 2 +4.43 s" / "top-speed trap −19 km/h".
  const sign = r.reason_delta > 0 ? '+' : r.reason_delta < 0 ? '−' : '' // Real minus sign for display.
  const digits = r.reason_unit === 's' ? 2 : 0 // Seconds to 0.01; speeds to whole km/h.
  return `${r.reason} ${sign}${Math.abs(r.reason_delta).toFixed(digits)} ${r.reason_unit}` // e.g. "sector 2 +4.43 s".
}

export function replayLink(key: number, r: AnomalyRow): string { // Link that opens the replay just before this lap.
  return `/replay/${key}?t=${Math.max(0, Math.round(r.t - LEAD_IN))}` // Never before the start.
}
