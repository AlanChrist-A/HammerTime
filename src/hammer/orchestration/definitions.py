"""
WHAT: tells Dagster which data "assets" this project builds. An asset is a named piece of data Dagster knows how to make.
WHY: Dagster shows each asset in a web UI, records every run and its row counts, and can retry failures.
HOW TO OPEN THE UI: `uv run dagster dev -m hammer.orchestration.definitions`, then open http://localhost:3000.
     In the UI: Assets -> bronze_openf1 -> Materialize -> pick a season. Close the UI (Ctrl+C) when done; it uses RAM.
USED BY: Dagster only. `hammer ingest` does the same work without Dagster.
USES: ingest/bronze.py (the real work lives there, so it can be tested without Dagster).
SAFE TO CHANGE: add a new asset with @asset below. Keep the work itself in a normal Python module, not here.
"""

from dagster import AssetExecutionContext, Definitions, MaterializeResult, StaticPartitionsDefinition, asset  # Dagster building blocks.

from hammer.config import SEASONS  # 2023-2026.
from hammer.ingest.bronze import ingest  # The function that does the download.

SEASON_PARTITIONS = StaticPartitionsDefinition([str(y) for y in SEASONS])  # A partition = one slice of an asset. Here one per season: "2023" ... "2026".


@asset(partitions_def=SEASON_PARTITIONS, group_name="bronze")  # Registers the function below as an asset, built one season at a time.
def bronze_openf1(context: AssetExecutionContext) -> MaterializeResult:  # Dagster passes in a "context" that knows which season was picked.
    """Raw OpenF1 Race, Qualifying and Sprint tables for one season, saved as Parquet in data/lake/bronze."""  # Shown in the UI.
    results = ingest(int(context.partition_key), log=context.log.info)  # Run the ingest; progress lines go to the Dagster run log.
    written = [r for r in results if not r["skipped"]]  # Sessions downloaded in this run.
    return MaterializeResult(metadata={  # Numbers shown on the asset page in the UI.
        "sessions_written": len(written),  # New sessions this run.
        "sessions_already_done": len(results) - len(written),  # Skipped because their manifest existed.
        "car_data_rows_written": sum(r["rows"]["car_data"] for r in written),  # Telemetry rows added.
    })


defs = Definitions(assets=[bronze_openf1])  # Dagster looks for a variable of type Definitions in this module.
