"""
WHAT: "Ask the data". A question in plain English goes to an LLM (local Ollama, or OpenRouter), the LLM writes one SQL query,
      a guard checks that the query is safe, and DuckDB runs it on the gold tables with a row limit.
WHY: lets you explore the data without writing SQL. It runs locally only: with your OpenRouter key if set, otherwise local Ollama.
SAFETY: (1) the database connection is read-only and locked (no file or network access), (2) only ONE SELECT on gold
        tables is allowed, (3) a row limit is forced, and (4) the SQL is always returned so you can see what ran.
USED BY: api/app.py (POST /ask), tests/test_api.py.
SETUP: nothing if Ollama runs with OLLAMA_MODEL pulled; or put OPENROUTER_API_KEY=... and OPENROUTER_MODEL=... in .env.
SAFE TO CHANGE: MAX_ROWS, BLOCKED_WORDS. Never remove a guard check.
"""

import os  # Reads environment variables (the API key).
import re  # Regular expressions: finds whole words in the SQL.

import duckdb  # Parses SQL to list the tables it reads.
import httpx  # Sends the question to OpenRouter.

from hammer.config import PROJECT_ROOT  # The .env file sits at the repo root.

MAX_ROWS = 500  # CHANGE ME: the most rows /ask ever returns.
TRIES = 2  # CHANGE ME: how many SQL drafts the LLM gets (the second one sees the first one's error).
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"  # OpenRouter's chat endpoint (OpenAI-style).
GOLD_TABLES = {"dim_event", "dim_session", "dim_driver", "fct_lap", "fct_lap_style", "fct_position", "fct_stint",  # The only
               "fct_track_status", "fct_corner", "fct_weather", "fct_telemetry_dist"}  # tables /ask may read.
BLOCKED_WORDS = ("attach", "copy", "pragma", "install", "load", "create", "insert", "update", "delete", "drop", "alter",  # Anything that
                 "export", "import", "call", "set", "glob", "query", "query_table")  # changes data, or hides SQL in a string.
FILE_READ = re.compile(r"\b(read_\w+|\w+_scan|sniff_csv|parquet_\w+)\s*\(")  # read_csv_auto(, parquet_scan(...: file readers.


class UnsafeSQL(ValueError):  # Raised when the guard rejects a query; the API turns it into a 400 error.
    pass  # No extra code: the class name is the message.


def env(name: str) -> str | None:  # Reads a setting from the environment, or from the .env file if not set there.
    if os.environ.get(name):  # Already set in the terminal.
        return os.environ[name]  # Use the value from the environment.
    path = PROJECT_ROOT / ".env"  # The git-ignored secrets file.
    if path.exists():  # Only if you created it.
        for line in path.read_text(encoding="utf-8").splitlines():  # One KEY=value per line.
            key, sep, value = line.partition("=")  # Split at the first "=".
            if sep and key.strip() == name:  # Found our key.
                return value.strip().strip('"')  # Value without spaces or quotes.
    return None  # Not set anywhere.


def openrouter_complete(prompt: str) -> str:  # The LLM adapter: prompt text in, answer text out.
    key, model = env("OPENROUTER_API_KEY"), env("OPENROUTER_MODEL")  # Your key and chosen model, e.g. a free model id.
    if not key or not model:  # Missing setup.
        raise RuntimeError("set OPENROUTER_API_KEY and OPENROUTER_MODEL in .env (see .env.example)")  # Clear message.
    r = httpx.post(OPENROUTER_URL, headers={"Authorization": f"Bearer {key}"}, timeout=60,  # Send the question.
                   json={"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0})  # 0 = least random.
    r.raise_for_status()  # Stop on an HTTP error (wrong key, no credit, etc.).
    return r.json()["choices"][0]["message"]["content"]  # The answer text.


OLLAMA_URL = "http://localhost:11434/api/generate"  # Ollama's local endpoint (Phases 20-21).
OLLAMA_MODEL = "qwen3.5:2b-q4_K_M"  # CHANGE ME (or set OLLAMA_MODEL in .env): a small model that runs on a laptop.


def ollama_complete(prompt: str) -> str:  # The free local LLM adapter: nothing leaves your computer, no key needed.
    model = env("OLLAMA_MODEL") or OLLAMA_MODEL  # Your chosen model, or the default.
    r = httpx.post(OLLAMA_URL, timeout=300, json={"model": model, "prompt": prompt, "stream": False,  # One reply, not a stream.
                                                  "think": False, "options": {"temperature": 0}})  # No thinking text; 0 = least random.
    r.raise_for_status()  # Stop on an HTTP error (Ollama not running, model not pulled).
    return r.json()["response"]  # The answer text.


def default_complete(prompt: str) -> str:  # OpenRouter if you set a key, otherwise local Ollama.
    return openrouter_complete(prompt) if env("OPENROUTER_API_KEY") else ollama_complete(prompt)  # A key is set: use OpenRouter; otherwise Ollama.


def schema_text(con) -> str:  # Describes the gold tables for the LLM, one line per table.
    lines = []  # Collected lines.
    for t in sorted(GOLD_TABLES):  # Alphabetical, so the prompt is stable.
        cols = ", ".join(f"{c[0]} {c[1]}" for c in con.execute(f"describe {t}").fetchall())  # "name TYPE, name TYPE ...".
        lines.append(f"{t}({cols})")  # e.g. fct_lap(session_key BIGINT, ...).
    return "\n".join(lines)  # One block of text.


def make_prompt(question: str, schema: str) -> str:  # The instructions sent to the LLM.
    return ("You write one DuckDB SQL SELECT query that answers the question. Use only these tables:\n"  # The prompt starts with the job.
            f"{schema}\n"  # The allowed tables and their columns.
            "Driver codes like VER are in dim_driver.name_acronym; join on season and driver_number.\n"  # Hint: how to find drivers.
            "Races are rows of dim_session with session = 'R'; join other tables on session_key. Race names are in\n"  # Hint: how to find races.
            "dim_event.meeting_name (join dim_session on meeting_key). Lap times are in seconds.\n"  # Hint: race names and units.
            "A driver's finishing place is arg_max(position, changed_at) in fct_position.\n"  # Hint: how to find who finished where.
            "Always prefix every column with its table alias (e.g. s.season). Do not use DISTINCT ON.\n"  # Rules that avoid common SQL mistakes.
            "Example: Who won each 2025 race?\n"  # Worked example 1: the question...
            "SELECT e.round, e.meeting_name, d.name_acronym FROM dim_session s JOIN dim_event e ON e.meeting_key = s.meeting_key\n"  # ...and its SQL, line 1...
            "JOIN fct_position p ON p.session_key = s.session_key JOIN dim_driver d ON d.season = s.season AND d.driver_number = p.driver_number\n"  # ...line 2...
            "WHERE s.season = 2025 AND s.session = 'R' GROUP BY e.round, e.meeting_name, d.name_acronym\n"  # ...line 3...
            "HAVING arg_max(p.position, p.changed_at) = 1 ORDER BY e.round\n"  # ...line 4.
            "Example: Fastest clean lap per driver at Monza 2025\n"  # Worked example 2: the question...
            "SELECT d.name_acronym, min(l.lap_duration) AS best FROM fct_lap l JOIN dim_session s ON s.session_key = l.session_key\n"  # ...and its SQL, line 1...
            "JOIN dim_driver d ON d.season = l.season AND d.driver_number = l.driver_number\n"  # ...line 2...
            "WHERE s.season = 2025 AND s.session = 'R' AND s.circuit_short_name = 'Monza' AND l.is_clean\n"  # ...line 3...
            "GROUP BY d.name_acronym ORDER BY best\n"  # ...line 4.
            "Reply with the SQL only, no explanation.\n"  # Ask for SQL only, so it is easy to cut out.
            f"Question: {question}")  # The question goes last.


def extract_sql(text: str) -> str:  # Pulls the SQL out of the LLM's reply (it may wrap it in ``` fences).
    m = re.search(r"```(?:sql)?\s*(.*?)```", text, re.S | re.I)  # Text between ``` marks, if any.
    return (m.group(1) if m else text).strip().rstrip(";").strip()  # The SQL without fences or a trailing semicolon.


def guard(sql: str) -> str:  # Checks the SQL is one safe SELECT on gold tables; returns it with a forced row limit.
    lowered = sql.lower()  # Case-insensitive checks.
    if ";" in sql:  # Two statements, e.g. "select 1; drop table x".
        raise UnsafeSQL("only one statement is allowed")  # Two statements could hide a harmful one.
    if not re.match(r"\s*(select|with)\b", lowered):  # Must start with SELECT or WITH.
        raise UnsafeSQL("only SELECT queries are allowed")  # Only reading is allowed.
    for word in BLOCKED_WORDS:  # Words that could change data or read files.
        if re.search(rf"\b{word}\b", lowered):  # As a whole word only, so "settled" does not match "set".
            raise UnsafeSQL(f"'{word}' is not allowed")  # A blocked word, such as DROP or COPY.
    if FILE_READ.search(lowered):  # Any file-reading function (lock() below also blocks them: a second wall).
        raise UnsafeSQL("reading files is not allowed")  # read_csv(), parquet_scan() and friends.
    try:  # Ask DuckDB which tables the query reads.
        tables = {t.split(".")[-1].lower() for t in duckdb.get_table_names(sql)}  # e.g. {"fct_lap", "dim_driver"}.
    except duckdb.Error as e:  # Not valid SQL at all.
        raise UnsafeSQL(f"cannot parse SQL: {e}") from e  # Not valid SQL.
    if not tables:  # A query that reads no table at all.
        raise UnsafeSQL("the query must read a gold table")  # It must read at least one gold table.
    if not tables <= GOLD_TABLES:  # Any table outside the allowed list.
        raise UnsafeSQL(f"tables not allowed: {sorted(tables - GOLD_TABLES)}")  # Any other table is refused.
    return f"select * from ({sql}) as q limit {MAX_ROWS}"  # Wrap it so the row limit always applies.


def lock(con) -> None:  # Turns off every file and network access on this connection, for good.
    con.execute("set enable_external_access = false")  # read_csv(...) and the like now fail, whatever the SQL says.
    con.execute("set lock_configuration = true")  # The SQL cannot switch it back on.


def ask(con, question: str, complete=default_complete) -> dict:  # The whole flow; `complete` can be swapped for a fake in tests.
    from hammer.api.queries import rows  # The shared row reader (imported here to keep the import order simple).

    lock(con)  # First: this connection can never read files, even if the guard missed something.
    prompt = make_prompt(question, schema_text(con))  # The instructions.
    for _ in range(TRIES):  # A small model often gets a column name wrong; one retry with the error usually fixes it.
        sql = extract_sql(complete(prompt))  # Question -> LLM -> SQL.
        try:  # Run the SQL; on an error, retry below.
            safe = guard(sql)  # Reject anything unsafe before it runs.
            return {"question": question, "sql": sql, "rows": rows(con, safe)}  # Always show the SQL alongside the answer.
        except (UnsafeSQL, duckdb.Error) as e:  # Unsafe, or safe but broken (e.g. a column that does not exist).
            error = str(e)  # The reason.
            prompt += f"\nYour SQL:\n{sql}\nfailed with: {error}\nWrite a corrected query."  # Feedback for the retry.
    raise UnsafeSQL(f"{error} | last SQL: {sql}")  # Every try failed: show the reason and the SQL.
