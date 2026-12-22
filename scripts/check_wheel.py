"""Verify one built wheel in a clean environment outside the source checkout.

Usage: python scripts/check_wheel.py dist/nifty_market_lab-*.whl
The wheel is installed without network access or dependency installation.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import venv


def run(command: list[str], *, cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=cwd, env=env, capture_output=True,
                          text=True, timeout=60, check=False)


def require_success(result: subprocess.CompletedProcess) -> str:
    if result.returncode:
        raise RuntimeError(f"Command failed ({result.returncode}): {result.args}\n{result.stderr}")
    return result.stdout


def reject_constant(value: str):
    raise ValueError(f"Non-JSON numeric constant: {value}")


def unique_object(pairs: list[tuple]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def check_rows(output: str) -> list[dict]:
    lines = output.splitlines()
    assert len(lines) == 35, "Expected precisely 35 JSON Lines observations"
    rows = [json.loads(line, parse_constant=reject_constant,
                       object_pairs_hook=unique_object) for line in lines]
    expected_keys = {"synthetic", "seq", "instrument", "state", "mid",
                     "sequence_gap", "local_data_issue"}
    for seq, row in enumerate(rows, 1):
        assert isinstance(row, dict) and set(row) == expected_keys
        assert row["synthetic"] is True
        assert type(row["seq"]) is int and row["seq"] == seq
        assert row["instrument"] == "SYNTH_NIFTY_CALL"
        assert row["sequence_gap"] == 0 and row["local_data_issue"] is None
        expected_state = "MISSING_SIDE" if seq % 7 == 0 else "CROSSED" if seq % 5 == 0 else "OBSERVED"
        assert row["state"] == expected_state, f"Wrong fault precedence at tick {seq}"
        if expected_state == "OBSERVED":
            assert type(row["mid"]) in (int, float)
            assert math.isfinite(row["mid"]) and 98 <= row["mid"] <= 102
        else:
            assert row["mid"] is None, f"Invalid quote produced a mid at tick {seq}"
    assert [row["mid"] for row in rows[:3]] == [100.56, 98.1, 99.1], "Seed 42 reference changed"
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    args = parser.parse_args()
    wheel = args.wheel.resolve(strict=True)
    if wheel.suffix != ".whl":
        parser.error("Expected a built .whl file")
    env = {key: value for key, value in os.environ.items()
           if key not in {"PYTHONPATH", "PYTHONHOME"}}
    env.update(PYTHONDONTWRITEBYTECODE="1", PIP_NO_INDEX="1",
               PIP_DISABLE_PIP_VERSION_CHECK="1")
    with tempfile.TemporaryDirectory(prefix="marketlab-wheel-") as temporary:
        work = Path(temporary).resolve()
        environment = work / "environment"
        venv.EnvBuilder(with_pip=True).create(environment)
        scripts = environment / ("Scripts" if os.name == "nt" else "bin")
        python = scripts / ("python.exe" if os.name == "nt" else "python")
        console = scripts / ("marketlab.exe" if os.name == "nt" else "marketlab")
        require_success(run([str(python), "-I", "-m", "pip", "install", "--no-index",
                             "--no-deps", str(wheel)], cwd=work, env=env))
        # Optional extras may declare requirements; the default runtime must not.
        probe = """
import importlib.metadata as metadata
import json
from pathlib import Path
import sys
import marketlab
root = Path(sys.prefix).resolve()
origin = Path(marketlab.__file__).resolve()
assert origin.is_relative_to(root), (origin, root)
requirements = metadata.requires('nifty-market-lab') or []
assert all('extra ==' in requirement.split(';', 1)[-1] for requirement in requirements), requirements
print(json.dumps({'installed_under_environment': True, 'default_runtime_dependencies': []}))
"""
        require_success(run([str(python), "-I", "-c", probe], cwd=work, env=env))
        module_command = [str(python), "-I", "-m", "marketlab"]
        arguments = ["--steps", "35", "--seed", "42"]
        module_output = require_success(run(module_command + arguments, cwd=work, env=env))
        console_output = require_success(run([str(console)] + arguments, cwd=work, env=env))
        check_rows(module_output)
        assert module_output == console_output, "Console and module entry points differ"
        repeated = require_success(run(module_command + arguments, cwd=work, env=env))
        assert module_output == repeated, "Replay is not reproducible"
        other_seed = require_success(run(module_command + ["--steps", "35", "--seed", "7"], cwd=work, env=env))
        assert module_output != other_seed, "Seed has no observable effect"
        for invalid in ["0", "-1", "100001", "not-an-integer"]:
            result = run([str(console), "--steps", invalid], cwd=work, env=env)
            assert result.returncode == 2 and not result.stdout and "error:" in result.stderr, invalid
    print("Wheel acceptance passed: isolated installation, both entry points, strict JSONL, seed and CLI bounds.")


if __name__ == "__main__":
    main()
