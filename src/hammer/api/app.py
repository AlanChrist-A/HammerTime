"""
WHAT: the local web API. Each function below is one URL; FastAPI turns its return value into JSON.
WHY: the website (Phase 8) reads data from here while you work locally. The public site reads the exported JSON instead.
USED BY: `hammer serve` (cli.py) and tests/test_api.py. Open http://127.0.0.1:8000/docs for a clickable list of endpoints.
USES: api/queries.py (all data reads), api/replay.py (replay clock), api/ask.py (ask the data).
SAFE TO CHANGE: a new per-race URL = add its query function to export.SESSION_FILES (the API and the files both get it).
"""

import asyncio  # Lets the replay wait and listen at the same time.
import json  # Reads control messages from the browser.
from urllib.parse import urlsplit  # Reads the host name out of a web address.

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect  # The web framework pieces.
from fastapi.middleware.trustedhost import TrustedHostMiddleware  # Rejects requests addressed to other host names.
from pydantic import BaseModel, Field  # Describes (and limits) the /ask request body.

from hammer.api import ask as A  # Ask the data.
from hammer.api import export as E  # The list of per-race files (the API serves the same ones).
from hammer.api import queries as Q  # Every data read.
from hammer.api.replay import TICK_SECONDS, FileReplaySource, ReplayClock  # The replay.

LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}  # Who may call /ask ("testclient" = the test runner).


def from_local_page(headers) -> bool:  # False when a web page from another site is calling (browsers always send Origin).
    origin = headers.get("origin")  # e.g. "http://localhost:5173" for our own dev site; missing for curl and scripts.
    return origin is None or urlsplit(origin).hostname in LOCAL_HOSTS  # Stops "cross-site WebSocket hijacking" and CSRF.


def create_app(db_path=None, complete=A.default_complete, sleep=asyncio.sleep) -> FastAPI:  # Builds the app.
    """db_path, complete and sleep can be swapped in tests (a small test database, a fake LLM, an instant sleep)."""
    app = FastAPI(title="Hammer Time API", description="Read-only F1 data from the gold tables.")  # The app object.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]", "testserver"])  # Blocks "DNS
    # rebinding": a web page that renames itself to 127.0.0.1 to reach this API from your browser.

    def con():  # One fresh read-only connection per request: simple, and safe with several requests at once.
        return Q.connect(db_path) if db_path else Q.connect()  # The test database, or the real one.

    def need_session(c, session_key: int) -> None:  # Sends 404 if the session does not exist.
        if not Q.session_exists(c, session_key):  # Not in the gold tables.
            raise HTTPException(404, f"session {session_key} not found")  # HTTP 404 = not found.

    @app.get("/health")  # Is the API up?
    def health():  # Answers "is the API up?".
        return {"status": "ok"}  # Always this, if the server runs.

    @app.get("/seasons")  # Every season with data.
    def seasons():  # The list of seasons.
        with con() as c:  # "with" closes the connection afterwards.
            return Q.seasons(c)  # Read them from the database.

    @app.get("/races")  # Every race's name.
    def races():  # Race id -> name.
        with con() as c:  # Open the database for this request.
            return Q.race_names(c)  # Read them.

    @app.get("/seasons/{year}/events")  # One season's calendar.
    def events(year: int):  # One season's race weekends.
        with con() as c:  # Open the database for this request.
            return Q.events(c, year)  # Read them.

    @app.get("/seasons/{year}/pace")  # Phase 17: race pace and finish place of every driver, race by race.
    def season_pace(year: int):  # One season's pace numbers.
        with con() as c:  # Open the database for this request.
            return Q.season_pace(c, year)  # Read them.

    def session_route(fn):  # Makes one URL handler from one query function (a fresh function each time).
        def route(session_key: int):  # The route for one race file, e.g. /sessions/9094/laps.
            with con() as c:  # Open the database for this request.
                need_session(c, session_key)  # 404 for an unknown session.
                return fn(c, session_key)  # Run that file's query for this race.
        return route  # Hand the finished route back.

    for name, fn in E.SESSION_FILES.items():  # One URL per exported file, e.g. /sessions/{id}/laps, so API and files always match.
        app.get(f"/sessions/{{session_key}}/{name}", name=name)(session_route(fn))  # Register the route under its URL.

    @app.get("/sessions/{session_key}/compare")  # Two drivers' telemetry, aligned by distance.
    def compare(session_key: int, d1: str, d2: str, lap: int | None = None):  # ?d1=VER&d2=NOR&lap=12 (lap optional).
        with con() as c:  # Open the database for this request.
            need_session(c, session_key)  # 404 if the race does not exist.
            return Q.compare(c, session_key, d1, d2, lap)  # The two drivers' telemetry.

    @app.get("/results/core")  # The Phase 6 ML result.
    def core():  # The core result report.
        return Q.core_result()  # Read it from docs/results.

    @app.get("/sessions/{session_key}/recap")  # Phase 20: the AI race recap written by `hammer recaps`.
    def recap(session_key: int):  # One race's AI recap.
        path = E.EXPORT_DIR / "sessions" / str(session_key) / "recap.json.gz"  # Where `hammer recaps` saved it.
        if not path.exists():  # Not written yet.
            raise HTTPException(404, "no recap yet: run `hammer recaps`")  # No file yet: tell the user how to make it.
        return E.read(path)  # Made ahead of time by `hammer recaps` (an LLM is too slow per page view).

    class AskBody(BaseModel):  # The /ask request body: {"question": "..."}.
        question: str = Field(min_length=3, max_length=500)  # The question in plain English (length-limited).

    @app.post("/ask")  # Ask the data (local only).
    def ask(body: AskBody, request: Request):  # Answer a question about the data with SQL.
        if request.client is None or request.client.host not in LOCAL_HOSTS or not from_local_page(request.headers):  # Another machine, or another site's page.
            raise HTTPException(403, "/ask is local only")  # HTTP 403 = forbidden.
        with con() as c:  # Open the database for this request.
            try:  # The guard may reject the SQL.
                return A.ask(c, body.question, complete)  # Question -> SQL -> rows.
            except A.UnsafeSQL as e:  # Unsafe or invalid SQL from the LLM.
                raise HTTPException(400, str(e)) from e  # HTTP 400 = bad request, with the reason.

    @app.websocket("/sessions/{session_key}/replay")  # The live replay stream.
    async def replay(ws: WebSocket, session_key: int):  # Streams a race replay over a WebSocket.
        if not from_local_page(ws.headers):  # A page from another site, open in your browser, is trying to connect.
            await ws.close(code=4403)  # Refuse before accepting (the browser sees HTTP 403).
            return  # Stop.
        await ws.accept()  # Open the connection.
        with con() as c:  # Load the race once.
            if not Q.session_exists(c, session_key):  # Unknown session.
                await ws.close(code=4404)  # Custom close code meaning "not found".
                return  # Unknown race: stop.
            source = FileReplaySource(Q.replay_timeline(c, session_key))  # Race -> frame maker.
        clock = ReplayClock(source.duration)  # Paused at t = 0.
        await ws.send_json({"type": "meta", "duration": source.duration})  # Tell the browser how long the race is.
        await ws.send_json({"type": "frame", **source.frame(clock.t)})  # Show the grid straight away.
        inbox: asyncio.Queue = asyncio.Queue()  # Control messages from the browser wait here.

        async def reader():  # Runs alongside the main loop and only listens.
            try:  # Try to read the next command from the browser.
                while True:  # Every message the browser sends...
                    await inbox.put(await ws.receive_text())  # ...goes into the inbox.
            except WebSocketDisconnect:  # Browser gone.
                await inbox.put(None)  # None tells the main loop to stop.

        listener = asyncio.create_task(reader())  # Start listening in the background.
        try:  # Runs until the browser disconnects.
            while True:  # One loop = one tick (playing) or one command (paused).
                if clock.playing:  # Playing: wait one tick of real time, then move time on.
                    await sleep(TICK_SECONDS)  # 0.25 real seconds.
                    t = clock.tick(TICK_SECONDS)  # At 8x, +2 race seconds.
                    await ws.send_json({"type": "frame", **source.frame(t)})  # Send where every car is now.
                    if inbox.empty():  # No command waiting.
                        continue  # Next tick.
                text = await inbox.get()  # Paused: wait for a command. Playing: take the waiting one.
                if text is None:  # The browser disconnected.
                    return  # The browser left: stop.
                try:  # Apply it.
                    clock.command(json.loads(text))  # play, pause, speed or seek.
                except (ValueError, KeyError) as e:  # Bad message.
                    await ws.send_json({"type": "error", "message": str(e)})  # Say why, keep going.
                    continue  # Paused: send nothing this tick.
                if not clock.playing:  # Paused (or just paused/seeked): show the current moment once.
                    await ws.send_json({"type": "frame", **source.frame(clock.t)})  # Send where every car is right now.
        except WebSocketDisconnect:  # The browser closed the tab while we were sending.
            return  # Nothing to clean up.
        finally:  # Always:
            listener.cancel()  # stop the background listener.

    return app  # Ready to serve.


app = create_app()  # The app uvicorn runs (`hammer serve` points uvicorn at hammer.api.app:app).
