"""Search & identification logic over the parsed merit-list DataFrame."""

from __future__ import annotations

import pandas as pd

from .config import SearchTarget
from .name_correction import fuzzy_contains


def filter_target_partition(df: pd.DataFrame, target: SearchTarget) -> pd.DataFrame:
    """Narrow the full merit list down to the target taluka + school."""
    taluka_mask = df["Taluka"].apply(lambda v: fuzzy_contains(v, target.taluka, threshold=80))
    school_mask = df["School Name"].apply(
        lambda v: fuzzy_contains(v, target.school_name_key, threshold=75)
    )
    return df[taluka_mask & school_mask].copy()


def find_by_district_rank(df: pd.DataFrame, rank: int) -> pd.DataFrame:
    return df[df["District Rank"] == rank]


def find_second_highest_by_marks(df: pd.DataFrame) -> pd.DataFrame:
    """Fallback when District Rank wasn't printed/OCR'd reliably: rank by marks."""
    ranked = df.sort_values("Total Marks", ascending=False).reset_index(drop=True)
    return ranked.iloc[[1]] if len(ranked) > 1 else ranked.iloc[0:0]


def locate_target_student(df: pd.DataFrame, target: SearchTarget) -> pd.DataFrame:
    """End-to-end search: filter to the target partition, then identify the row.

    Tries an exact District Rank match first (most reliable when present),
    and falls back to the marks-based second-highest heuristic only if that
    yields nothing -- OCR frequently drops or garbles the rank column before
    it garbles the marks column, since marks are only 2-3 digits and more
    visually distinct.
    """
    partition = filter_target_partition(df, target)
    if partition.empty:
        return partition

    by_rank = find_by_district_rank(partition, target.target_rank)
    if not by_rank.empty:
        return by_rank

    return find_second_highest_by_marks(partition)
