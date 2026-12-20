"""Command-line entry point (`wig20`)."""

import logging
from datetime import datetime
from typing import Annotated

import typer

from wig20_analytics import __version__

app = typer.Typer(no_args_is_help=True, help="WIG20 financial health analytics.")


@app.command()
def version() -> None:
    """Print the package version."""
    typer.echo(__version__)


@app.command()
def refresh(
    as_of: Annotated[datetime | None, typer.Option(formats=["%Y-%m-%d"], help="Price cut-off date.")] = None,
    verbose: bool = False,
) -> None:
    """Download, validate and write data/curated/*.parquet (Power BI then only needs 'Refresh')."""
    from wig20_analytics.pipeline import refresh as run  # heavy imports only for this command

    logging.basicConfig(
        level=logging.INFO if verbose else logging.WARNING, format="%(levelname)s %(message)s"
    )
    counts = run(as_of.date() if as_of else None)
    for name, n in counts.items():
        typer.echo(f"{name:<18} {n:>8} rows")


@app.command()
def excel(
    no_recalc: Annotated[
        bool, typer.Option("--no-recalc", help="Write formulas only; skip the Excel (COM) recalculation.")
    ] = False,
) -> None:
    """Build excel/WIG20_Excel_Master.xlsx from data/curated (live formulas) and recalculate it in Excel."""
    from wig20_analytics.exporters.excel_master import export  # heavy imports only for this command

    typer.echo(export(recalc=not no_recalc))


@app.command()
def report(
    no_pdf: Annotated[
        bool,
        typer.Option("--no-pdf", help="Write the DOCX files only; skip Word (TOC update and PDF export)."),
    ] = False,
) -> None:
    """Build reports/Report_Premium_EN.docx and Raport_Premium_PL.docx (+ PDF via Word) from data/curated."""
    from wig20_analytics.exporters.report_docx import export  # heavy imports only for this command

    for path in export(pdf=not no_pdf):
        typer.echo(path)


@app.command()
def validate() -> None:
    """Re-validate the curated Parquet files against the Pandera contracts."""
    from wig20_analytics.exporters.parquet import read_table, validate_all
    from wig20_analytics.validation.schemas import SCHEMAS

    tables = {n: df for n in SCHEMAS if (df := read_table(n)) is not None}
    validate_all(tables)
    typer.echo(f"OK: {len(tables)} tables valid")
