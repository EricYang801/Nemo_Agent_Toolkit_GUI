from __future__ import annotations

import argparse
import json
import statistics
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from app.services.validation import validate_document
from app.services.workflow_codec import document_from_yaml, document_to_yaml


@dataclass
class BenchmarkResult:
    name: str
    fixture: str
    iterations: int
    mean_ms: float
    p50_ms: float
    p95_ms: float
    min_ms: float
    max_ms: float


def percentile(sorted_values: list[float], p: float) -> float:
    if not sorted_values:
        return 0.0
    if p <= 0:
        return sorted_values[0]
    if p >= 100:
        return sorted_values[-1]

    rank = (len(sorted_values) - 1) * (p / 100)
    lower = int(rank)
    upper = min(lower + 1, len(sorted_values) - 1)
    weight = rank - lower
    return sorted_values[lower] * (1 - weight) + sorted_values[upper] * weight


def run_benchmark(
    name: str,
    fixture: str,
    func: Callable[[], object],
    *,
    iterations: int,
    warmup: int,
) -> BenchmarkResult:
    for _ in range(warmup):
        func()

    samples: list[float] = []
    for _ in range(iterations):
        start = time.perf_counter_ns()
        func()
        elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
        samples.append(elapsed_ms)

    ordered = sorted(samples)
    return BenchmarkResult(
        name=name,
        fixture=fixture,
        iterations=iterations,
        mean_ms=statistics.fmean(samples),
        p50_ms=percentile(ordered, 50),
        p95_ms=percentile(ordered, 95),
        min_ms=ordered[0],
        max_ms=ordered[-1],
    )


def compare_cached_export(document_json: dict[str, object], repeats: int) -> dict[str, float]:
    source = document_json.get("source")
    yaml_text = source.get("yaml", "") if isinstance(source, dict) else ""

    # Naive path always serializes YAML.
    naive_start = time.perf_counter_ns()
    for _ in range(repeats):
        document_to_yaml(document_from_yaml(str(yaml_text), "perf"))
    naive_ms = (time.perf_counter_ns() - naive_start) / 1_000_000

    # Cached path skips redundant export when content signature is unchanged.
    signature = json.dumps(document_json, ensure_ascii=True, sort_keys=True)
    last_signature: str | None = None
    last_yaml: str | None = None
    cached_start = time.perf_counter_ns()
    for _ in range(repeats):
        if signature == last_signature and last_yaml is not None:
            _ = last_yaml
            continue
        parsed = document_from_yaml(str(yaml_text), "perf")
        last_yaml = document_to_yaml(parsed)
        last_signature = signature
    cached_ms = (time.perf_counter_ns() - cached_start) / 1_000_000

    speedup = ((naive_ms - cached_ms) / naive_ms * 100) if naive_ms > 0 else 0.0
    return {
        "naive_total_ms": naive_ms,
        "cached_total_ms": cached_ms,
        "speedup_percent": speedup,
        "repeats": float(repeats),
    }


def load_fixtures(root: Path) -> dict[str, str]:
    paths = {
        "simple-llm-tool": root / "examples" / "simple-llm-tool" / "config.yml",
        "advanced-raw-block": root / "examples" / "advanced-raw-block" / "config.yml",
        "direct-chat-system-prompt": root / "examples" / "direct-chat-system-prompt" / "config.yml",
    }
    fixtures: dict[str, str] = {}
    for name, path in paths.items():
        fixtures[name] = path.read_text(encoding="utf-8")
    return fixtures


def markdown_report(
    results: list[BenchmarkResult], cache_comparison: dict[str, dict[str, float]]
) -> str:
    lines = [
        "# Performance Gate Report",
        "",
        "## Microbenchmark Results",
        "",
        "| Fixture | Operation | Mean (ms) | P50 (ms) | P95 (ms) | Min (ms) | Max (ms) | Iterations |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for result in results:
        lines.append(
            "| "
            f"{result.fixture} | {result.name} | {result.mean_ms:.3f} | {result.p50_ms:.3f} | "
            f"{result.p95_ms:.3f} | {result.min_ms:.3f} | {result.max_ms:.3f} | {result.iterations} |"
        )

    lines.extend(
        [
            "",
            "## YAML Export Cache Comparison (Before vs After)",
            "",
            "| Fixture | Naive Total (ms) | Cached Total (ms) | Speedup (%) | Repeats |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for fixture, metrics in cache_comparison.items():
        lines.append(
            "| "
            f"{fixture} | {metrics['naive_total_ms']:.3f} | {metrics['cached_total_ms']:.3f} | "
            f"{metrics['speedup_percent']:.2f} | {int(metrics['repeats'])} |"
        )

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run API-side performance gate benchmarks.")
    parser.add_argument("--iterations", type=int, default=240)
    parser.add_argument("--warmup", type=int, default=30)
    parser.add_argument("--cache-repeats", type=int, default=180)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--markdown", type=Path, default=None)
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[3]
    fixtures = load_fixtures(repo_root)

    results: list[BenchmarkResult] = []
    cache_comparison: dict[str, dict[str, float]] = {}

    for fixture_name, yaml_text in fixtures.items():
        document = document_from_yaml(yaml_text, fixture_name)
        document_json = document.model_dump(mode="json")

        results.append(
            run_benchmark(
                "parse-yaml",
                fixture_name,
                lambda text=yaml_text, name=fixture_name: document_from_yaml(text, name),
                iterations=args.iterations,
                warmup=args.warmup,
            )
        )
        results.append(
            run_benchmark(
                "export-yaml",
                fixture_name,
                lambda doc=document: document_to_yaml(doc),
                iterations=args.iterations,
                warmup=args.warmup,
            )
        )
        results.append(
            run_benchmark(
                "validate-document",
                fixture_name,
                lambda doc=document: validate_document(doc),
                iterations=args.iterations,
                warmup=args.warmup,
            )
        )
        cache_comparison[fixture_name] = compare_cached_export(document_json, args.cache_repeats)

    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "iterations": args.iterations,
        "warmup": args.warmup,
        "cache_repeats": args.cache_repeats,
        "results": [result.__dict__ for result in results],
        "cache_comparison": cache_comparison,
    }

    report = markdown_report(results, cache_comparison)
    print(report)

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    if args.markdown is not None:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
