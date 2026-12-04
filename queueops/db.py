from __future__ import annotations

import csv
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from queueops.metrics import (
    build_pareto,
    compute_imr_limits,
    compute_littles_law_wip,
    compute_sigma_summary,
    summarize_cycle_times,
)

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"


@contextmanager
def connect(db_path: str | Path) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | Path) -> None:
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with connect(db_path) as conn:
        conn.executescript(schema_sql)


def import_csv(db_path: str | Path, csv_path: str | Path) -> int:
    init_db(db_path)
    inserted = 0
    with connect(db_path) as conn, open(csv_path, mode="r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            queue_name = row["queue"].strip()
            sla_target = float(row["sla_target_mins"])
            agent_handle = row["agent"].strip()
            team = row["team"].strip()

            conn.execute(
                "INSERT OR IGNORE INTO queues (name, sla_target_mins) VALUES (?, ?)",
                (queue_name, sla_target),
            )
            conn.execute(
                "INSERT OR IGNORE INTO agents (handle, team) VALUES (?, ?)",
                (agent_handle, team),
            )

            queue_id = conn.execute(
                "SELECT id FROM queues WHERE name = ?", (queue_name,)
            ).fetchone()["id"]
            agent_id = conn.execute(
                "SELECT id FROM agents WHERE handle = ?", (agent_handle,)
            ).fetchone()["id"]

            conn.execute(
                """
                INSERT OR REPLACE INTO tickets (
                    ticket_id, queue_id, agent_id, category, priority, created_at,
                    first_response_mins, triage_mins, investigation_mins, resolution_mins,
                    reopened, escalated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["ticket_id"].strip(),
                    queue_id,
                    agent_id,
                    row["category"].strip(),
                    row["priority"].strip().lower(),
                    row["created_at"].strip(),
                    float(row["first_response_mins"]),
                    float(row["triage_mins"]),
                    float(row["investigation_mins"]),
                    float(row["resolution_mins"]),
                    int(row.get("reopened", 0)),
                    int(row.get("escalated", 0)),
                ),
            )
            inserted += 1
        conn.commit()
    return inserted


def run_analysis(db_path: str | Path) -> dict[str, Any]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM ticket_cycle_summary
            ORDER BY created_at ASC, ticket_id ASC
            """
        ).fetchall()

        if not rows:
            return {"empty": True, "ticket_count": 0}

        queue_stats = [
            dict(r)
            for r in conn.execute(
                """
                WITH base AS (
                    SELECT * FROM ticket_cycle_summary
                )
                SELECT
                    queue_name,
                    sla_target_mins,
                    COUNT(*) AS tickets,
                    ROUND(AVG(first_response_mins), 2) AS avg_first_response,
                    ROUND(AVG(total_cycle_mins), 2) AS avg_cycle_mins,
                    SUM(sla_breached) AS breaches,
                    ROUND(100.0 * SUM(sla_breached) / COUNT(*), 1) AS breach_pct,
                    ROUND(100.0 * SUM(CASE WHEN reopened = 0 AND escalated = 0 THEN 1 ELSE 0 END) / COUNT(*), 1) AS fpy_pct
                FROM base
                GROUP BY queue_name, sla_target_mins
                ORDER BY breach_pct DESC, avg_cycle_mins DESC
                """
            ).fetchall()
        ]

        agent_stats = [
            dict(r)
            for r in conn.execute(
                """
                SELECT
                    agent_handle,
                    agent_team,
                    COUNT(*) AS tickets,
                    ROUND(AVG(total_cycle_mins), 2) AS avg_cycle_mins,
                    SUM(sla_breached) AS breaches,
                    SUM(reopened) AS reopens,
                    SUM(escalated) AS escalations
                FROM ticket_cycle_summary
                GROUP BY agent_handle, agent_team
                ORDER BY tickets DESC, avg_cycle_mins ASC
                """
            ).fetchall()
        ]

        stage_row = dict(
            conn.execute(
                """
                SELECT
                    ROUND(AVG(triage_mins), 2) AS triage,
                    ROUND(AVG(investigation_mins), 2) AS investigation,
                    ROUND(AVG(resolution_mins), 2) AS resolution
                FROM ticket_cycle_summary
                """
            ).fetchone()
        )

    cycle_times = [float(r["total_cycle_mins"]) for r in rows]
    first_responses = [float(r["first_response_mins"]) for r in rows]
    breaches = sum(int(r["sla_breached"]) for r in rows)
    reopens = sum(int(r["reopened"]) for r in rows)
    escalations = sum(int(r["escalated"]) for r in rows)
    first_pass_clean = sum(1 for r in rows if r["reopened"] == 0 and r["escalated"] == 0)

    total_defects = breaches + reopens + escalations
    sigma = compute_sigma_summary(len(rows), total_defects, opportunities_per_unit=3)
    imr = compute_imr_limits(cycle_times)
    cycle_summary = summarize_cycle_times(cycle_times)
    response_summary = summarize_cycle_times(first_responses)

    timestamps = [datetime.fromisoformat(r["created_at"]) for r in rows]
    span_hours = max(1.0, (max(timestamps) - min(timestamps)).total_seconds() / 3600.0)
    arrival_rate_hr = round(len(rows) / span_hours, 2)
    littles_wip = compute_littles_law_wip(arrival_rate_hr, cycle_summary["mean"])

    category_defects: dict[str, int] = {}
    category_counts: dict[str, int] = {}
    for r in rows:
        cat = r["category"]
        category_counts[cat] = category_counts.get(cat, 0) + 1
        defect_hits = int(r["sla_breached"]) + int(r["reopened"]) + int(r["escalated"])
        if defect_hits > 0:
            category_defects[cat] = category_defects.get(cat, 0) + defect_hits

    stage_total = sum(stage_row.values()) or 1.0
    stages = sorted(
        [
            {
                "stage": name,
                "avg_mins": val,
                "share_pct": round((val / stage_total) * 100.0, 1),
            }
            for name, val in stage_row.items()
        ],
        key=lambda item: -item["avg_mins"],
    )

    outliers = [
        {
            "ticket_id": rows[idx]["ticket_id"],
            "queue": rows[idx]["queue_name"],
            "category": rows[idx]["category"],
            "cycle_mins": float(rows[idx]["total_cycle_mins"]),
            "sla_target_mins": float(rows[idx]["sla_target_mins"]),
        }
        for idx in imr.outlier_indices
    ]

    return {
        "empty": False,
        "ticket_count": len(rows),
        "span_hours": round(span_hours, 1),
        "arrival_rate_per_hour": arrival_rate_hr,
        "littles_law_wip": littles_wip,
        "sla_compliance_pct": round(((len(rows) - breaches) / len(rows)) * 100.0, 1),
        "sla_breaches": breaches,
        "first_pass_yield_pct": round((first_pass_clean / len(rows)) * 100.0, 1),
        "reopens": reopens,
        "escalations": escalations,
        "cycle_time": cycle_summary,
        "first_response": response_summary,
        "six_sigma": {
            "dpmo": sigma.dpmo,
            "yield_pct": sigma.yield_pct,
            "sigma_level": sigma.sigma_level,
            "total_defects": sigma.total_defects,
            "opportunities_per_unit": sigma.opportunities_per_unit,
        },
        "control_chart": {
            "center_line": imr.center_line,
            "ucl": imr.ucl,
            "lcl": imr.lcl,
            "avg_moving_range": imr.avg_moving_range,
            "outliers": outliers,
            "points": [
                {"ticket_id": r["ticket_id"], "cycle_mins": float(r["total_cycle_mins"])}
                for r in rows
            ],
        },
        "bottleneck_stage": stages[0],
        "stages": stages,
        "queues": queue_stats,
        "agents": agent_stats,
        "pareto_defects": [
            {
                "category": p.label,
                "defects": p.count,
                "share_pct": p.share_pct,
                "cumulative_pct": p.cumulative_pct,
            }
            for p in build_pareto(category_defects)
        ],
        "pareto_volume": [
            {
                "category": p.label,
                "tickets": p.count,
                "share_pct": p.share_pct,
                "cumulative_pct": p.cumulative_pct,
            }
            for p in build_pareto(category_counts)
        ],
    }
