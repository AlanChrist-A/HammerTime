"""
WHAT: marks sources/ as a package. sources/ holds one file per data source (today OpenF1; FastF1 maybe later).
WHY: every source returns plain Python data, so the rest of the code does not care where it came from.
USED BY: locked.py, explore/*.py and, from Phase 3, the ingest step.
"""
