"""Regression tests for the CI Playwright coverage gate."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts/ci/check-e2e.py"
BASE_SKIP = "configured geocoder: suggestions, missing results and reverse lookup"
KEY_SKIP = "automatic reverse fills empty field, updates previous address and preserves custom text"


def report(*, alternate: bool) -> dict[str, Any]:
    def spec(title: str, file: str, status: str) -> dict[str, Any]:
        return {
            "title": title,
            "file": file,
            "tests": [
                {
                    "status": status,
                    "projectName": "",
                    "expectedStatus": "skipped" if status == "skipped" else "passed",
                }
            ],
        }

    file = "location-picker.spec.ts"
    maps = [
        spec(BASE_SKIP, file, "expected" if alternate else "skipped"),
        spec(KEY_SKIP, file, "skipped" if alternate else "expected"),
        spec("ordinary map", file, "expected"),
    ]
    suites = [{"title": file, "specs": maps}]
    if not alternate:
        suites.append(
            {
                "title": "constructor.spec.ts",
                "specs": [spec("ordinary form", "constructor.spec.ts", "expected")],
            }
        )
    return {
        "suites": suites,
        "stats": {"expected": 2 if alternate else 3, "skipped": 1, "unexpected": 0, "flaky": 0},
    }


@pytest.mark.parametrize(
    "defect",
    [
        None,
        "unexpected_skip",
        "flaky",
        "failure",
        "missing_map",
        "expected_failure",
        "duplicate",
        "wrong_skip",
    ],
)
def test_e2e_coverage_gate(tmp_path: Path, defect: str | None) -> None:
    baseline, configured = report(alternate=False), report(alternate=True)
    maps = configured["suites"][0]["specs"]
    if defect == "unexpected_skip":
        maps[2]["tests"][0]["status"] = "skipped"
        configured["stats"].update(expected=1, skipped=2)
    elif defect == "flaky":
        maps[2]["tests"][0]["status"] = "flaky"
        configured["stats"].update(expected=1, flaky=1)
    elif defect == "failure":
        maps[2]["tests"][0]["status"] = "unexpected"
        configured["stats"].update(expected=1, unexpected=1)
    elif defect == "missing_map":
        maps.pop()
        configured["stats"]["expected"] = 1
    elif defect == "expected_failure":
        maps[2]["tests"][0]["expectedStatus"] = "failed"
    elif defect == "duplicate":
        maps.append(maps[2])
        configured["stats"]["expected"] = 3
    elif defect == "wrong_skip":
        maps[1]["tests"][0]["status"] = "expected"
        maps[1]["tests"][0]["expectedStatus"] = "passed"
        maps[2]["tests"][0]["status"] = "skipped"
    for name, data in (("baseline", baseline), ("configured", configured)):
        (tmp_path / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(tmp_path / "baseline.json"),
            str(tmp_path / "configured.json"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if defect is None:
        assert result.returncode == 0, result.stderr
        assert "E2E_COVERAGE_PASS unique=4" in result.stdout
    else:
        assert result.returncode != 0
        assert "E2E_COVERAGE_PASS" not in result.stdout


@pytest.mark.parametrize(
    "defect", [None, "missing", "duplicate", "no_manifest", "bad_stats", "extra"]
)
def test_sharded_e2e_coverage_gate(tmp_path: Path, defect: str | None) -> None:
    baseline, configured = report(alternate=False), report(alternate=True)
    manifest = json.loads(json.dumps(baseline))
    first: dict[str, Any] = {
        "suites": baseline["suites"][:1],
        "stats": {"expected": 2, "skipped": 1, "unexpected": 0, "flaky": 0},
    }
    second: dict[str, Any] = {
        "suites": baseline["suites"][1:],
        "stats": {"expected": 1, "skipped": 0, "unexpected": 0, "flaky": 0},
    }
    if defect == "missing":
        manifest["suites"][1]["specs"].append(
            {"title": "not executed", "file": "constructor.spec.ts", "tests": [{"projectName": ""}]}
        )
    elif defect == "duplicate":
        second["suites"] += first["suites"]
        second["stats"].update(expected=3, skipped=1)
    elif defect == "bad_stats":
        second["stats"]["expected"] = 0
    elif defect == "extra":
        manifest["suites"] = manifest["suites"][:1]
    for name, data in (
        ("baseline", first),
        ("shard", second),
        ("configured", configured),
        ("manifest", manifest),
    ):
        (tmp_path / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    args = [
        sys.executable,
        str(SCRIPT),
        str(tmp_path / "baseline.json"),
        str(tmp_path / "configured.json"),
        "--baseline-shard",
        str(tmp_path / "shard.json"),
    ]
    if defect != "no_manifest":
        args += ["--manifest", str(tmp_path / "manifest.json")]
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    assert (result.returncode == 0) == (defect is None), result.stderr
