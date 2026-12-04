from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist, mean, median


@dataclass(frozen=True)
class SigmaSummary:
    total_units: int
    total_defects: int
    opportunities_per_unit: int
    dpmo: float
    yield_pct: float
    sigma_level: float


@dataclass(frozen=True)
class ControlLimits:
    center_line: float
    ucl: float
    lcl: float
    avg_moving_range: float
    outlier_indices: list[int]


@dataclass(frozen=True)
class ParetoItem:
    label: str
    count: int
    share_pct: float
    cumulative_pct: float


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    rank = (p / 100.0) * (len(ordered) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return float(ordered[lo])
    frac = rank - lo
    return float(ordered[lo] + frac * (ordered[hi] - ordered[lo]))


def compute_sigma_summary(
    total_units: int,
    total_defects: int,
    opportunities_per_unit: int = 3,
) -> SigmaSummary:
    if total_units <= 0 or opportunities_per_unit <= 0:
        return SigmaSummary(0, 0, opportunities_per_unit, 0.0, 100.0, 6.0)

    total_opportunities = total_units * opportunities_per_unit
    clamped_defects = max(0, min(total_defects, total_opportunities))
    defect_rate = clamped_defects / total_opportunities
    dpmo = defect_rate * 1_000_000.0
    yield_pct = (1.0 - defect_rate) * 100.0

    if defect_rate <= 0.0:
        sigma_level = 6.0
    elif defect_rate >= 1.0:
        sigma_level = 0.0
    else:
        z_score = NormalDist().inv_cdf(1.0 - defect_rate)
        sigma_level = max(0.0, min(6.0, z_score + 1.5))

    return SigmaSummary(
        total_units=total_units,
        total_defects=clamped_defects,
        opportunities_per_unit=opportunities_per_unit,
        dpmo=round(dpmo, 1),
        yield_pct=round(yield_pct, 2),
        sigma_level=round(sigma_level, 2),
    )


def compute_imr_limits(series: list[float]) -> ControlLimits:
    """Individual and Moving Range (I-MR) 3-sigma control limits (d2 = 1.128)."""
    if not series:
        return ControlLimits(0.0, 0.0, 0.0, 0.0, [])
    if len(series) == 1:
        v = round(series[0], 2)
        return ControlLimits(v, v, v, 0.0, [])

    cl = mean(series)
    moving_ranges = [abs(series[i] - series[i - 1]) for i in range(1, len(series))]
    mr_bar = mean(moving_ranges)
    delta = 2.66 * mr_bar
    ucl = cl + delta
    lcl = max(0.0, cl - delta)
    outliers = [i for i, val in enumerate(series) if val > ucl or val < lcl]

    return ControlLimits(
        center_line=round(cl, 2),
        ucl=round(ucl, 2),
        lcl=round(lcl, 2),
        avg_moving_range=round(mr_bar, 2),
        outlier_indices=outliers,
    )


def compute_littles_law_wip(arrival_rate_per_hour: float, avg_cycle_mins: float) -> float:
    """L = lambda * W (converts cycle time from minutes to hours)."""
    if arrival_rate_per_hour <= 0 or avg_cycle_mins <= 0:
        return 0.0
    return round(arrival_rate_per_hour * (avg_cycle_mins / 60.0), 2)


def build_pareto(counts: dict[str, int]) -> list[ParetoItem]:
    total = sum(v for v in counts.values() if v > 0)
    if total == 0:
        return []
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    running = 0.0
    items: list[ParetoItem] = []
    for label, count in ranked:
        if count <= 0:
            continue
        share = (count / total) * 100.0
        running += share
        items.append(
            ParetoItem(
                label=label,
                count=count,
                share_pct=round(share, 1),
                cumulative_pct=round(min(100.0, running), 1),
            )
        )
    return items


def summarize_cycle_times(values: list[float]) -> dict[str, float]:
    if not values:
        return {"mean": 0.0, "median": 0.0, "p90": 0.0, "p95": 0.0, "max": 0.0}
    return {
        "mean": round(mean(values), 2),
        "median": round(median(values), 2),
        "p90": round(percentile(values, 90), 2),
        "p95": round(percentile(values, 95), 2),
        "max": round(max(values), 2),
    }
