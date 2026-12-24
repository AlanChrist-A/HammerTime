// WHAT: runs one read-only query on the Ask database and returns its rows. Used by askdb.worker.ts, its test and scripts/check-ask.ts.
import type { Database } from 'sql.js' // SQLite's type.

export type Row = Record<string, string | number | null> // One result row.
const MAX_ROWS = 500 // CHANGE ME: the most rows we ever show on the page.
const ready = new WeakSet<Database>() // Databases that are already prepared.

function prepare(db: Database): void { // Done once per database.
  if (ready.has(db)) return // Already done.
  const sqlite = db as Database & { create_aggregate(name: string, f: object): void } // The type package forgot this function.
  sqlite.create_aggregate('median', { // SQLite has no median of its own.
    init: () => [] as number[], // Start with an empty list.
    step: (all: number[], v: number | null) => { if (v != null) all.push(v); return all }, // Add each value.
    finalize: (all: number[]) => { const s = all.sort((a, b) => a - b), m = s.length >> 1; return s.length ? (s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2) : null }, // The middle one.
  })
  db.run('pragma query_only = 1') // From now on nothing can be changed.
  ready.add(db) // Remember.
}

export function runSql(db: Database, sql: string, max = MAX_ROWS): Row[] { // One SELECT -> its rows. Our own code (whatif.ts) may ask for more rows.
  if (!/^\s*(select|with)\b/i.test(sql)) throw new Error('only SELECT queries are allowed') // Reading only.
  prepare(db) // First time only.
  const q = db.prepare(sql) // SQLite reads the first statement and ignores anything after it.
  try { // Clean up afterwards, even if the search fails.
    const rows: Row[] = [] // The answer.
    while (rows.length < max && q.step()) rows.push(q.getAsObject() as Row) // Row by row, up to the limit.
    return rows // Done.
  } finally { q.free() } // Always tidy up.
}
