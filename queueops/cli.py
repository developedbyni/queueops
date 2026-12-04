from __future__ import annotations

import argparse
import json
from pathlib import Path

from queueops.db import import_csv, init_db, run_analysis
from queueops.report import format_terminal_report, write_html_report, write_queue_csv
from queueops.server import serve_dashboard

DEFAULT_SAMPLE_CSV = Path(__file__).resolve().parent.parent / "data" / "sample_tickets.csv"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="queueops",
        description="SQLite + Python ticketing SLA, bottleneck, and Six Sigma analyzer.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Create the SQLite schema")
    p_init.add_argument("--db", default="queueops.db", help="Path to SQLite file")

    p_import = sub.add_parser("import", help="Load a ticket CSV into SQLite")
    p_import.add_argument("csv_file", help="Path to ticket CSV")
    p_import.add_argument("--db", default="queueops.db", help="Path to SQLite file")

    p_analyze = sub.add_parser("analyze", help="Print SLA, bottleneck, and Six Sigma metrics")
    p_analyze.add_argument("--db", default="queueops.db", help="Path to SQLite file")
    p_analyze.add_argument("--json", action="store_true", help="Output raw JSON")

    p_report = sub.add_parser("report", help="Generate a standalone HTML dashboard")
    p_report.add_argument("--db", default="queueops.db", help="Path to SQLite file")
    p_report.add_argument("--out", default="report.html", help="Output HTML file")

    p_export = sub.add_parser("export", help="Export queue SLA summary table to CSV")
    p_export.add_argument("--db", default="queueops.db", help="Path to SQLite file")
    p_export.add_argument("--out", default="queue_summary.csv", help="Output CSV file")

    p_serve = sub.add_parser("serve", help="Run a local dashboard server")
    p_serve.add_argument("--db", default="queueops.db", help="Path to SQLite file")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8080)

    p_demo = sub.add_parser("demo", help="Load sample data, analyze it, and build report.html")
    p_demo.add_argument("--db", default="queueops.db")
    p_demo.add_argument("--out", default="report.html")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "init":
        init_db(args.db)
        print(f"initialized {args.db}")
        return 0

    if args.command == "import":
        count = import_csv(args.db, args.csv_file)
        print(f"imported {count} tickets into {args.db}")
        return 0

    if args.command == "analyze":
        result = run_analysis(args.db)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(format_terminal_report(result))
        return 0

    if args.command == "report":
        result = run_analysis(args.db)
        out = write_html_report(result, args.out)
        print(f"wrote {out}")
        return 0

    if args.command == "export":
        result = run_analysis(args.db)
        out = write_queue_csv(result, args.out)
        print(f"wrote {out}")
        return 0

    if args.command == "serve":
        serve_dashboard(args.db, host=args.host, port=args.port)
        return 0

    if args.command == "demo":
        count = import_csv(args.db, DEFAULT_SAMPLE_CSV)
        result = run_analysis(args.db)
        out = write_html_report(result, args.out)
        print(f"loaded {count} sample tickets -> {out}\n")
        print(format_terminal_report(result))
        return 0

    return 1
