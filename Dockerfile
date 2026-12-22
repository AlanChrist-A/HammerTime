# WHAT: the recipe for a Docker image that runs the Hammer Time API (`hammer serve`) on any computer.
# WHY: one command (`docker compose up`) starts the API without installing Python or uv by hand.
# DATA: the image holds code only. The data/ folder is attached at run time by compose.yaml (read-only).
# SAFE TO CHANGE: the port, if you also change compose.yaml.

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
# Start from a small Linux with Python 3.12 and uv already installed.

RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
# libgomp1: the maths helper LightGBM needs on Linux. The rm keeps the image small.

WORKDIR /app
# Every later step runs inside /app.

COPY pyproject.toml uv.lock README.md ./
# The library list first: Docker reuses this step until the list changes, so rebuilds are fast.

RUN uv sync --frozen --no-dev --no-install-project
# Install the exact library versions from uv.lock (no test tools, not our own code yet).

COPY src ./src
COPY config ./config
COPY docs/results ./docs/results
# Our code, the locked races list, and the Phase 6 report the API serves.

RUN uv sync --frozen --no-dev
# Now install our own code too.

RUN useradd --create-home --uid 10001 hammer && chown -R hammer /app
USER hammer
# Run as a normal user, not root: if the API were ever broken into, the attacker gets no admin rights in the container.

EXPOSE 8000
# The API listens on port 8000 inside the container.

CMD ["uv", "run", "--no-sync", "hammer", "serve", "--host", "0.0.0.0", "--port", "8000"]
# 0.0.0.0 = accept connections from outside the container. compose.yaml still limits it to this computer.
