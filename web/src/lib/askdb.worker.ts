// WHAT: runs the SQL for the Ask page, on a copy of our race data inside the visitor's own browser (SQLite).
// WHY HERE: a "web worker" is a second thread, so a slow query never freezes the page, and lib/ask.ts can simply stop it.
// SAFETY: this is the visitor's own copy, in memory only. Even a harmful query could not touch our data or their files.
import initSqlJs, { type Database } from 'sql.js' // SQLite, built for the browser.
import wasm from 'sql.js/dist/sql-wasm-browser.wasm?url' // Its program file.
import { unzip } from './data' // Unzips a .gz file.
import { runSql } from './sql' // Runs one safe query.
import { evidence, type Scenario } from './whatif' // Works out the numbers behind a "what if".

let db: Promise<Database> | null = null // Opened once, on the first question.

async function open(): Promise<Database> { // Downloads and opens the database.
  const [SQL, file] = await Promise.all([initSqlJs({ locateFile: () => wasm }), fetch(`${import.meta.env.BASE_URL}data/ask.db.gz`)]) // Both at the same time.
  if (!file.ok) throw new Error('The race data did not download.') // Missing file.
  return new SQL.Database(new Uint8Array(await unzip(await file.arrayBuffer()))) // Open it.
}

onmessage = async (e: MessageEvent<string | Scenario>) => { // The page sends the SQL ('' = only get ready) or a what-if.
  try { // The SQL may be wrong.
    db ??= open() // First time: download.
    const ready = await db // Wait until it is open.
    postMessage({ done: typeof e.data === 'object' ? evidence(ready, e.data) : e.data ? runSql(ready, e.data) : [] }) // Do the work and send the result back.
  } catch (err) { // It was: send the reason back.
    if (!e.data) db = null // The download failed: try again next time.
    postMessage({ problem: err instanceof Error ? err.message : String(err) }) // Send the reason back.
  }
}
