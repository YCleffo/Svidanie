"""Require complete Playwright coverage across mutually exclusive map configurations."""

import argparse
import json
from pathlib import Path
from typing import TypedDict, cast


class Test(TypedDict):
    status: str
    projectName: str
    expectedStatus: str


class Spec(TypedDict):
    title: str
    file: str
    tests: list[Test]


class Suite(TypedDict, total=False):
    title: str
    specs: list[Spec]
    suites: list["Suite"]


class Report(TypedDict):
    suites: list[Suite]
    stats: dict[str, int | float | str]


BASE_SKIP = "configured geocoder: suggestions, missing results and reverse lookup"
KEY_SKIP = "automatic reverse fills empty field, updates previous address and preserves custom text"
MAP_FILE = "location-picker.spec.ts"
Case = tuple[str, tuple[str, ...], str, str]


def cases(suite: Suite, parents: tuple[str, ...] = ()) -> list[tuple[Case, str]]:
    hierarchy = (*parents, suite.get("title", ""))
    result: list[tuple[Case, str]] = []
    for spec in suite.get("specs", []):
        for test in spec["tests"]:
            status = test.get("status", "listed")
            if status == "expected" and test["expectedStatus"] != "passed":
                raise ValueError(f"Expected failure is not a passing test: {spec['title']}")
            key = (spec["file"], hierarchy, spec["title"], test["projectName"])
            result.append((key, status))
    for child in suite.get("suites", []):
        result.extend(cases(child, hierarchy))
    return result


def report_rows(path: Path) -> tuple[dict[Case, str], Report]:
    report = cast(Report, json.loads(path.read_text(encoding="utf-8")))
    rows = [row for suite in report["suites"] for row in cases(suite)]
    results = dict(rows)
    if not results or len(results) != len(rows):
        raise ValueError(f"{path.name}: empty or duplicate test results")
    return results, report


def read_reports(paths: tuple[Path, ...], allowed_skip: str) -> dict[Case, str]:
    combined: dict[Case, str] = {}
    for path in paths:
        results, report = report_rows(path)
        if combined.keys() & results.keys():
            raise ValueError(f"{path.name}: duplicate test across shards")
        for key, status in results.items():
            if status not in ("expected", "skipped"):
                raise ValueError(f"{path.name}: {key}: {status}")
        stats = report["stats"]
        passed = sum(status == "expected" for status in results.values())
        skipped_count = sum(status == "skipped" for status in results.values())
        if (
            stats["unexpected"] != 0
            or stats["flaky"] != 0
            or stats["expected"] != passed
            or stats["skipped"] != skipped_count
        ):
            raise ValueError(f"{path.name}: unexpected statistics: {stats}")
        combined.update(results)
    skipped = [key for key, status in combined.items() if status == "skipped"]
    if len(skipped) != 1 or skipped[0][2] != allowed_skip or not skipped[0][0].endswith(MAP_FILE):
        raise ValueError(f"Unexpected skips: {skipped}")
    return combined


def validate(
    baseline: Path, geocoder: Path, shards: tuple[Path, ...] = (), manifest: Path | None = None
) -> int:
    if shards and manifest is None:
        raise ValueError("Sharded baseline requires a complete test manifest")
    default = read_reports((baseline, *shards), BASE_SKIP)
    configured = read_reports((geocoder,), KEY_SKIP)
    if manifest is not None:
        expected, _ = report_rows(manifest)
        missing = expected.keys() - default.keys()
        extra = default.keys() - expected.keys()
        if missing or extra:
            raise ValueError(
                f"Baseline coverage mismatch: missing={sorted(missing)}, extra={sorted(extra)}"
            )
    maps = {key for key in default if key[0].endswith(MAP_FILE)}
    if set(configured) != maps:
        raise ValueError("Configured geocoder suite must match the baseline map suite exactly")
    if any(
        status != "expected" and configured.get(key) != "expected"
        for key, status in default.items()
    ):
        raise ValueError("A baseline scenario was not passed in either configuration")
    return len(default)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("geocoder", type=Path)
    parser.add_argument("--baseline-shard", type=Path, action="append", default=[])
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    count = validate(args.baseline, args.geocoder, tuple(args.baseline_shard), args.manifest)
    print(f"E2E_COVERAGE_PASS unique={count}", flush=True)
