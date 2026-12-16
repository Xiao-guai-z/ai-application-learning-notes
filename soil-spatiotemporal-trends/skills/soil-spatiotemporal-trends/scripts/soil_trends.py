#!/usr/bin/env python3
"""Pixel-level Theil-Sen and Mann-Kendall analysis for aligned annual soil rasters."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.special import ndtr
from scipy.stats import norm
import scipy


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def geo_metadata(tags: dict) -> dict:
    """Read the north-up grid and EPSG hints from common GeoTIFF TIFF tags."""
    scale = tags.get(33550)
    tie = tags.get(33922)
    grid = {"xres": None, "yres": None, "origin_x": None, "origin_y": None}
    if scale and tie and len(scale) >= 2 and len(tie) >= 6:
        grid["xres"] = float(scale[0])
        grid["yres"] = float(scale[1])
        grid["origin_x"] = float(tie[3]) - float(tie[0]) * float(scale[0])
        grid["origin_y"] = float(tie[4]) + float(tie[1]) * float(scale[1])

    crs_type = None
    epsg = None
    directory = tags.get(34735)
    if directory and len(directory) >= 4:
        for pos in range(4, len(directory) - 3, 4):
            key, location, count, value = [int(v) for v in directory[pos : pos + 4]]
            if location == 0 and count == 1 and key == 1024:
                crs_type = value
            if location == 0 and count == 1 and key == 3072:
                epsg = value
    return {"grid": grid, "crs_type": crs_type, "epsg": epsg}


def read_raster(path: Path) -> tuple[np.ndarray, np.ndarray, dict]:
    """Return normalized float values (invalid as NaN), validity mask, and metadata."""
    with Image.open(path) as image:
        tags = dict(image.tag_v2)
        array = np.asarray(image)
        meta = geo_metadata(tags)

    if array.ndim != 2:
        raise ValueError(f"{path.name}: expected one-band 2-D raster, got shape {array.shape}")
    if not np.issubdtype(array.dtype, np.floating):
        values = array.astype(np.float64)
    else:
        values = array.astype(np.float64, copy=True)

    valid = np.isfinite(values)
    raw_nodata = tags.get(42113)
    nodata = None
    if raw_nodata is not None:
        try:
            nodata = float(str(raw_nodata).strip().strip("\x00"))
        except ValueError:
            nodata = None
    if nodata is not None and math.isfinite(nodata):
        valid &= np.abs(values - nodata) > max(abs(nodata) * 1e-6, 1e-6)
    # Some soil rasters omit GDAL_NODATA or store the common -3.4e38 sentinel.
    valid &= np.abs(values) < 1e30
    values[~valid] = np.nan
    meta.update({"shape": [int(array.shape[0]), int(array.shape[1])], "nodata": nodata})
    return values, valid, meta


def pairwise_slopes(values: np.ndarray, years: np.ndarray) -> np.ndarray:
    """values: n_years by n_series. Return the median slope for each series."""
    n = len(years)
    pairs = [(i, j, float(years[j] - years[i])) for i in range(n - 1) for j in range(i + 1, n)]
    slopes = np.empty((len(pairs), values.shape[1]), dtype=np.float64)
    for row, (i, j, dt) in enumerate(pairs):
        slopes[row] = (values[j] - values[i]) / dt
    return np.median(slopes, axis=0)


def mann_kendall(values: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vectorized MK test over columns. Returns S, tie-corrected Z and two-sided p."""
    n, count = values.shape
    s_stat = np.zeros(count, dtype=np.int32)
    tie_term = np.zeros(count, dtype=np.float64)
    for i in range(n - 1):
        later = values[i + 1 :]
        s_stat += np.sum(np.sign(later - values[i]), axis=0).astype(np.int32)
        # Summing f(k+1)-f(k) over later-equal counts k telescopes to
        # t(t-1)(2t+5) for each group of t tied observations.
        k = np.sum(later == values[i], axis=0, dtype=np.int64)
        f_next = (k + 1) * k * (2 * (k + 1) + 5)
        f_now = k * (k - 1) * (2 * k + 5)
        tie_term += (f_next - f_now).astype(np.float64)

    variance = (n * (n - 1) * (2 * n + 5) - tie_term) / 18.0
    z_stat = np.zeros(count, dtype=np.float64)
    nonzero = variance > 0
    positive = (s_stat > 0) & nonzero
    negative = (s_stat < 0) & nonzero
    z_stat[positive] = (s_stat[positive] - 1) / np.sqrt(variance[positive])
    z_stat[negative] = (s_stat[negative] + 1) / np.sqrt(variance[negative])
    p_value = 2.0 * ndtr(-np.abs(z_stat))
    return s_stat, z_stat, p_value


def classify(slope: np.ndarray, p_value: np.ndarray, alpha: float) -> np.ndarray:
    classes = np.zeros(len(slope), dtype=np.int8)
    significant = (p_value < alpha) & (slope != 0)
    classes[significant & (slope < 0)] = -1
    classes[significant & (slope > 0)] = 1
    return classes


def json_number(value):
    if value is None:
        return None
    value = float(value)
    return value if math.isfinite(value) else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Directory containing annual TIFF rasters")
    parser.add_argument("--pattern", default="*.tif*", help="Filename glob inside --input (default: *.tif*)")
    parser.add_argument("--property", required=True, help="Soil property label, e.g. soil pH")
    parser.add_argument("--unit", default="attribute units", help="Measurement unit")
    parser.add_argument("--alpha", type=float, default=0.01, help="Two-sided significance level (default: 0.01)")
    parser.add_argument("--start-year", type=int)
    parser.add_argument("--end-year", type=int)
    parser.add_argument("--pixel-area-km2", type=float, help="Known pixel area when raster tags are insufficient")
    parser.add_argument("--provenance", type=Path, help="Optional JSON with data and literature provenance")
    parser.add_argument("--chunk-size", type=int, default=50000)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    if not (0 < args.alpha < 1):
        parser.error("--alpha must lie strictly between 0 and 1")
    if args.chunk_size < 1:
        parser.error("--chunk-size must be positive")
    if not args.input.is_dir():
        parser.error(f"input directory does not exist: {args.input}")

    discovered = []
    for path in sorted(args.input.glob(args.pattern)):
        if path.is_file() and path.suffix.lower() in {".tif", ".tiff"}:
            matches = re.findall(r"(?<!\d)(\d{4})(?!\d)", path.stem)
            if not matches:
                raise ValueError(f"Cannot find a four-digit year in {path.name}")
            year = int(matches[-1])
            if args.start_year is not None and year < args.start_year:
                continue
            if args.end_year is not None and year > args.end_year:
                continue
            discovered.append((year, path))
    discovered.sort()
    if not discovered:
        raise ValueError(f"No TIFF files matched {args.pattern!r} in {args.input}")
    years = np.array([item[0] for item in discovered], dtype=np.int32)
    if len(np.unique(years)) != len(years):
        raise ValueError(f"Duplicate years in matched rasters: {years.tolist()}")
    if len(years) < 3:
        raise ValueError("At least three annual rasters are required to calculate a slope")

    stack_parts, valid_parts, metas = [], [], []
    for _, path in discovered:
        values, valid, meta = read_raster(path)
        stack_parts.append(values)
        valid_parts.append(valid)
        metas.append(meta)

    shape = metas[0]["shape"]
    reference_grid, reference_crs = metas[0]["grid"], metas[0]["epsg"]
    for (year, path), meta in zip(discovered, metas):
        if meta["shape"] != shape:
            raise ValueError(f"Grid shape mismatch: {discovered[0][1].name}={shape}, {year} {path.name}={meta['shape']}")
        for key in ("xres", "yres", "origin_x", "origin_y"):
            a, b = reference_grid[key], meta["grid"][key]
            if (a is None) != (b is None) or (a is not None and not math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-7)):
                raise ValueError(f"Grid georeference mismatch in {path.name}: {key} differs")
        if reference_crs is not None and meta["epsg"] is not None and reference_crs != meta["epsg"]:
            raise ValueError(f"CRS mismatch in {path.name}: EPSG:{reference_crs} vs EPSG:{meta['epsg']}")

    values = np.stack(stack_parts, axis=0)
    valid_stack = np.stack(valid_parts, axis=0)
    common_mask = np.all(valid_stack, axis=0)
    total_cells = int(common_mask.size)
    common_count = int(common_mask.sum())
    if common_count == 0:
        raise ValueError("No pixel is valid in every selected year; check NoData encoding and alignment")

    pixel_area = args.pixel_area_km2
    area_basis = "user-supplied" if pixel_area is not None else None
    if pixel_area is None and metas[0]["crs_type"] == 1 and all(reference_grid[k] is not None for k in ("xres", "yres")):
        pixel_area = abs(reference_grid["xres"] * reference_grid["yres"]) / 1e6
        area_basis = "projected-grid-tag (coordinate units assumed metres)"
    if pixel_area is not None and pixel_area <= 0:
        raise ValueError("--pixel-area-km2 must be positive")

    warnings = []
    if len(years) < 5:
        warnings.append("short_series")
    if np.any(np.diff(years) != 1):
        warnings.append("non_consecutive_years")
    if common_count < 0.7 * min(int(part.sum()) for part in valid_parts):
        warnings.append("common_core_shrinkage")
    if pixel_area is None:
        warnings.append("no_area")

    x_common = values[:, common_mask]  # years by common valid pixels
    annual = []
    for idx, (year, _) in enumerate(discovered):
        all_valid = values[idx][valid_stack[idx]]
        common_values = x_common[idx]
        count = int(all_valid.size)
        row = {
            "year": int(year),
            "valid_cells": count,
            "coverage_pct_of_grid": 100.0 * count / total_cells,
            "available_mean": float(np.mean(all_valid)),
            "available_median": float(np.median(all_valid)),
            "available_sd": float(np.std(all_valid, ddof=1)) if count > 1 else None,
            "available_min": float(np.min(all_valid)),
            "available_max": float(np.max(all_valid)),
            "common_core_mean": float(np.mean(common_values)),
        }
        if pixel_area is not None:
            row["covered_area_km2"] = count * pixel_area
        annual.append(row)

    slope_values = np.empty(common_count, dtype=np.float64)
    z_values = np.empty(common_count, dtype=np.float64)
    p_values = np.empty(common_count, dtype=np.float64)
    class_values = np.empty(common_count, dtype=np.int8)
    for start in range(0, common_count, args.chunk_size):
        end = min(start + args.chunk_size, common_count)
        chunk = x_common[:, start:end]
        slopes = pairwise_slopes(chunk, years)
        _, z_stat, p_value = mann_kendall(chunk)
        slope_values[start:end] = slopes
        z_values[start:end] = z_stat
        p_values[start:end] = p_value
        class_values[start:end] = classify(slopes, p_value, args.alpha)

    labels = {
        -1: ("significant_decrease", "显著下降"),
        0: ("no_significant_trend", "无显著单调趋势"),
        1: ("significant_increase", "显著上升"),
    }
    classes = []
    for code in (-1, 0, 1):
        count = int(np.sum(class_values == code))
        entry = {
            "code": code,
            "name": labels[code][0],
            "label_zh": labels[code][1],
            "count": count,
            "share_pct": 100.0 * count / common_count,
            "median_slope": json_number(np.median(slope_values[class_values == code])) if count else None,
            "area_km2": count * pixel_area if pixel_area is not None else None,
        }
        classes.append(entry)

    first_mean, last_mean = annual[0]["available_mean"], annual[-1]["available_mean"]
    mean_change = last_mean - first_mean
    quantiles = np.percentile(slope_values, [5, 25, 50, 75, 95])
    provenance = {}
    if args.provenance:
        provenance = json.loads(args.provenance.read_text(encoding="utf-8"))

    results = {
        "schema_version": "1.0",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "analysis": {
            "property": args.property,
            "unit": args.unit,
            "alpha": args.alpha,
            "normal_critical_value_approx": float(norm.ppf(1 - args.alpha / 2)),
            "slope_method": "Theil-Sen median of all year-pair slopes",
            "test": "two-sided Mann-Kendall with tie and continuity correction",
            "footprint": "pixels valid in every selected year",
        },
        "inputs": [{"year": int(year), "file": path.name, "sha256": sha256(path)} for year, path in discovered],
        "grid": {
            "rows": shape[0],
            "cols": shape[1],
            "total_cells": total_cells,
            "common_valid_cells": common_count,
            "common_valid_share_of_grid_pct": 100.0 * common_count / total_cells,
            "pixel_area_km2": pixel_area,
            "area_basis": area_basis,
            "xres": reference_grid["xres"],
            "yres": reference_grid["yres"],
            "origin_x": reference_grid["origin_x"],
            "origin_y": reference_grid["origin_y"],
            "crs_type": metas[0]["crs_type"],
            "epsg": reference_crs,
            "common_valid_area_km2": common_count * pixel_area if pixel_area is not None else None,
        },
        "annual": annual,
        "change": {
            "first_year": int(years[0]),
            "last_year": int(years[-1]),
            "available_mean_change": mean_change,
            "available_mean_change_pct": 100.0 * mean_change / abs(first_mean),
            "common_core_mean_change": annual[-1]["common_core_mean"] - annual[0]["common_core_mean"],
        },
        "trend": {
            "slope": {
                "min": json_number(np.min(slope_values)),
                "p05": json_number(quantiles[0]),
                "p25": json_number(quantiles[1]),
                "median": json_number(quantiles[2]),
                "mean": json_number(np.mean(slope_values)),
                "p75": json_number(quantiles[3]),
                "p95": json_number(quantiles[4]),
                "max": json_number(np.max(slope_values)),
                "negative_share_pct": 100.0 * float(np.mean(slope_values < 0)),
                "positive_share_pct": 100.0 * float(np.mean(slope_values > 0)),
                "zero_count": int(np.sum(slope_values == 0)),
            },
            "z": {"min": json_number(np.min(z_values)), "max": json_number(np.max(z_values))},
            "classes": classes,
            "multiple_testing_note": "Per-pixel diagnostics; spatial dependence and multiple comparisons are not adjusted.",
        },
        "warnings": warnings,
        "provenance": provenance,
        "software": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "pillow": __import__("PIL").__version__,
            "script": Path(__file__).name,
        },
    }

    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    annual_fields = ["year", "valid_cells", "covered_area_km2", "coverage_pct_of_grid", "available_mean", "available_median", "available_sd", "available_min", "available_max", "common_core_mean"]
    with (args.output / "annual_summary.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=annual_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(annual)
    with (args.output / "trend_classes.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        fields = ["code", "name", "label_zh", "count", "share_pct", "area_km2", "median_slope"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(classes)

    slope_map = np.full(shape, np.nan, dtype=np.float32)
    z_map = np.full(shape, np.nan, dtype=np.float32)
    p_map = np.full(shape, np.nan, dtype=np.float64)
    class_map = np.full(shape, 9, dtype=np.int8)
    flat = common_mask.ravel()
    slope_map.ravel()[flat] = slope_values.astype(np.float32)
    z_map.ravel()[flat] = z_values.astype(np.float32)
    p_map.ravel()[flat] = p_values
    class_map.ravel()[flat] = class_values
    # Save display-ready annual layers with sentinels converted to NaN.
    display_stack = np.where(valid_stack, values, np.nan).astype(np.float32)
    np.savez_compressed(args.output / "pixel_maps.npz", years=years, annual_stack=display_stack, slope=slope_map, z=z_map, p=p_map, classes=class_map, common_mask=common_mask)

    print(f"Analyzed {len(years)} years ({years[0]}-{years[-1]}), {args.property}, unit={args.unit}")
    print(f"Grid {shape[1]}x{shape[0]}, common valid pixels={common_count}/{total_cells}")
    print(f"Available-area mean: {first_mean:.8f} -> {last_mean:.8f}, change={mean_change:+.8f}")
    for entry in classes:
        area = f", area={entry['area_km2']:.2f} km2" if entry["area_km2"] is not None else ""
        print(f"{entry['name']}: n={entry['count']}, share={entry['share_pct']:.4f}%{area}")
    print("Warnings:", ", ".join(warnings) if warnings else "none")
    print("Outputs:", args.output)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)
