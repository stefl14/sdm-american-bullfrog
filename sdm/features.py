from __future__ import annotations

import pandas as pd

from sdm.config import LandCoverConfig


def _coerce_wc_to_int64(series: pd.Series) -> pd.Series:
    """Robustly coerce raster-sampled codes to nullable Int64 (handles floats/NaN)."""
    return pd.to_numeric(series, errors="coerce").round().astype("Int64")


def add_worldcover_onehots(
    df: pd.DataFrame, cfg: LandCoverConfig
) -> tuple[pd.DataFrame, list[str]]:
    """
    Adds:
      - normalized Int64 code column (replaces/overwrites cfg.source_col)
      - name column (categorical) at cfg.name_col
      - one-hot columns with fixed categories (cfg.prefix + '_<name>')
    Returns (new_df, list_of_dummy_cols).
    """
    if cfg.source_col not in df.columns:
        raise KeyError(f"Column '{cfg.source_col}' not found.")

    out = df.copy()

    # 1) normalize code dtype
    lc_raw = _coerce_wc_to_int64(out[cfg.source_col])

    # 2) map codes -> names, unknown -> 'unknown' if enabled
    mapped = lc_raw.map(cfg.code_to_name)
    if cfg.include_unknown_bucket:
        mapped = mapped.fillna("unknown")

    # 3) categorical with fixed category set for stable dummy matrix
    categories = cfg.all_category_names()
    lc_cat = pd.Categorical(mapped, categories=categories, ordered=False)

    # 4) one-hot encode (uint8) with stable columns even if a category is absent
    #    pd.get_dummies will create all present categories; to enforce all categories,
    #    we build from the categorical and then reindex.
    dummies = pd.get_dummies(lc_cat, prefix=cfg.prefix, dtype="uint8")
    # Ensure all expected dummy columns exist
    expected_cols = [f"{cfg.prefix}_{c}" for c in categories]
    dummies = dummies.reindex(columns=expected_cols, fill_value=0)

    # 5) attach columns
    out[cfg.source_col] = lc_raw
    out[cfg.name_col] = lc_cat
    out = pd.concat([out, dummies], axis=1)

    # Optionally drop raw/name columns
    drop_cols = []
    if not cfg.keep_raw_code:
        drop_cols.append(cfg.source_col)
    if not cfg.keep_name_col:
        drop_cols.append(cfg.name_col)
    if drop_cols:
        out = out.drop(columns=drop_cols, errors="ignore")

    return out, list(dummies.columns)


def worldcover_value_counts(df: pd.DataFrame, cfg: LandCoverConfig) -> str:
    """Convenience: return a printable value-counts summary for the name column."""
    if cfg.name_col not in df.columns:
        return f"Column '{cfg.name_col}' not in DataFrame."
    return df[cfg.name_col].value_counts(dropna=False).to_string()
