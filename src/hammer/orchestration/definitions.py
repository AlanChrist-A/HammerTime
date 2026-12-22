"""
WHAT: tells Dagster which data "assets" this project builds. An asset is a named piece of data Dagster knows how to make.
WHY: Dagster shows each asset in a web UI, records every run and its row counts, and can retry failures.
HOW TO OPEN THE UI: `uv run dagster dev -m hammer.orchestration.definitions`, then open http://localhost:3000.
     In the UI: Assets -> bronze_openf1 -> Materialize -> pick a season. Close the UI (Ctrl+C) when done; it uses RAM.
USED BY: Dagster only. `hammer ingest` does the same work without Dagster.
USES: ingest/bronze.py, clean/silver.py and build.py (the real work lives there, so it can be tested without Dagster).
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


@asset(partitions_def=SEASON_PARTITIONS, group_name="silver", deps=[bronze_openf1])  # Silver for one season; deps = drawn after bronze in the UI's lineage graph.
def silver_tables(context: AssetExecutionContext) -> MaterializeResult:  # Bronze -> silver for the season picked in the UI.
    """Cleaned, typed silver tables (Polars + Pandera checks) for one season, in data/lake/silver."""  # Shown in the UI.
    from hammer.clean.silver import build_silver  # Imported inside so the UI starts fast.

    results = build_silver(int(context.partition_key), log=context.log.info)  # Run the cleaning; progress goes to the run log.
    return MaterializeResult(metadata={"sessions_built": sum(not r["skipped"] for r in results)})  # Shown on the asset page.


@asset(group_name="gold", deps=[silver_tables])  # Gold is not split by season: dbt rebuilds the small tables from all silver and adds only new sessions to fct_lap_style.
def gold_tables(context: AssetExecutionContext) -> MaterializeResult:  # Silver -> gold with dbt, plus the quality summary.
    """Gold tables in data/warehouse.duckdb, built and tested by dbt. Same as `hammer build` after silver."""  # Shown in the UI.
    from hammer.build import run_dbt, summarise, write_summary  # Imported inside so the UI starts fast.

    results = run_dbt()  # Build and test every gold model.
    failed = [r for r in results if r["status"] in ("fail", "error")]  # Real failures.
    if failed:  # CAREFUL: never mark gold as built if a test failed.
        raise RuntimeError(f"dbt build failed: {failed}")  # The run shows as failed in the UI.
    summary = summarise()  # Row counts and dropped rows.
    write_summary(summary, results)  # Save docs/results/phase4/data_quality.*.
    return MaterializeResult(metadata={f"rows_{t}": n for t, n in summary["gold_rows"].items()})  # Row count per gold table, shown in the UI.


@asset(group_name="ml", deps=[gold_tables])  # Phase 5: the features table, built from gold.
def ml_features(context: AssetExecutionContext) -> MaterializeResult:  # One run builds the whole table.
    """ml_features: one row per (last clean lap, next clean lap) pair in a stint, Race + Sprint, checked for no future data."""  # Shown in the UI.
    from hammer.model.features import write_features  # The real work lives in model/features.py.

    df = write_features()  # Build, check the no-future rule, save.
    return MaterializeResult(metadata={"rows": df.height})  # Shown on the asset page.


@asset(group_name="ml", deps=[ml_features])  # Phase 5: the walk-forward models, after the features.
def walk_forward(context: AssetExecutionContext) -> MaterializeResult:  # Tunes once, then walks forward.
    """B0, B1, M0, M1 walk-forward from 2024 round 1, logged to MLflow. Same as `hammer train`."""  # Shown in the UI.
    from hammer.model.walk_forward import run_phase5  # The real work lives in model/walk_forward.py.

    s = run_phase5(log=context.log.info)  # Progress goes to the Dagster run log.
    return MaterializeResult(metadata={"mae_M0": s["mae"]["M0"], "mae_M1": s["mae"]["M1"], "gain": s["gain_all"]["gain"]})  # Headline numbers.


defs = Definitions(assets=[bronze_openf1, silver_tables, gold_tables, ml_features, walk_forward])  # Dagster looks for a variable of type Definitions in this module.
