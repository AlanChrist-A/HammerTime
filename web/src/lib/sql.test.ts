// WHAT: tests for sql.ts: the Ask page's queries can read, but never change anything.
import initSqlJs from 'sql.js' // SQLite.
import { expect, it } from 'vitest' // Test tools.
import { runSql } from './sql' // The code under test.

it('reads rows, knows median, stops at 500 rows and refuses every change', async () => { // Test: the checked way to run a search.
  const db = new (await initSqlJs()).Database() // An empty database.
  db.run('create table t(x); insert into t values (1), (9), (2), (null)') // Four values.
  expect(runSql(db, 'select median(x) as m from t')).toEqual([{ m: 2 }]) // The middle of 1, 2, 9.
  expect(runSql(db, 'select median(x) as m from t where x > 1')).toEqual([{ m: 5.5 }]) // Two values: halfway.
  expect(runSql(db, 'with recursive n(i) as (select 1 union all select i + 1 from n) select i from n')).toHaveLength(500) // An endless query stops.
  expect(() => runSql(db, 'drop table t')).toThrow() // Not a SELECT.
  expect(() => runSql(db, 'with a as (select 1) delete from t')).toThrow() // Hidden behind WITH: SQLite itself refuses.
  expect(runSql(db, 'select count(*) as n from t; drop table t')).toEqual([{ n: 4 }]) // A second statement is never run...
  expect(runSql(db, 'select count(*) as n from t')).toEqual([{ n: 4 }]) // ...so the table is still there.
})
