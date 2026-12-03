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
            if test["status"] == "expected" and test["expectedStatus"] != "passed":
                raise ValueError(f"Expected failure is not a passing test: {spec['title']}")
            key = (spec["file"], hierarchy, spec["title"], test["projectName"])
            result.append((key, test["status"]))
    for child in suite.get("suites", []):
        result.extend(cases(child, hierarchy))
    return result


def read_report(path: Path, allowed_skip: str) -> dict[Case, str]:
    report = cast(Report, json.loads(path.read_text(encoding="utf-8")))
    rows = [row for suite in report["suites"] for row in cases(suite)]
    results = dict(rows)
    if not results or len(results) != len(rows):
        raise ValueError(f"{path.name}: empty or duplicate test results")
    for key, status in results.items():
        if status not in ("expected", "skipped"):
            raise ValueError(f"{path.name}: {key}: {status}")
    skipped = [key for key, status in results.items() if status == "skipped"]
    if len(skipped) != 1 or skipped[0][2] != allowed_skip or not skipped[0][0].endswith(MAP_FILE):
        raise ValueError(f"{path.name}: unexpected skips: {skipped}")
    stats = report["stats"]
    if (
        stats["unexpected"] != 0
        or stats["flaky"] != 0
        or stats["expected"] != len(results) - 1
        or stats["skipped"] != 1
    ):
        raise ValueError(f"{path.name}: unexpected statistics: {stats}")
    return results


def validate(baseline: Path, geocoder: Path) -> int:
    default = read_report(baseline, BASE_SKIP)
    configured = read_report(geocoder, KEY_SKIP)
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
    args = parser.parse_args()
    print(f"E2E_COVERAGE_PASS unique={validate(args.baseline, args.geocoder)}", flush=True)
