"""Check the recorded phone results against a trusted local Swift checkout on macOS."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

FIXTURE = Path(__file__).resolve().parents[1] / "tests/fixtures/swift_samples.json"
# Keep the registry order. The last definitions of is_prime and prime_factors win.
SOURCES = [
    "MathOperation",
    "StatisticsOperations",
    "DataAnalysisOperations",
    "CombinatoricsOperations",
    "MatrixOperations",
    "PlottingOperations",
    "BasicArithmeticOperations",
    "ComplexOperations",
    "ExtendedTrigOperations",
    "GeometryOperations",
    "ControlFlowOperations",
    "ConstantOperations",
    "ConversionOperations",
    "CalculusOperations",
    "NumberTheoryOperations",
    "AdvancedMathOperations",
    "DataTransformOperations",
]
DISPATCHER = """import Foundation

let operations: [any MathOperation.Type] = [
    @OPERATIONS@
]
let command = CommandLine.arguments[1]
guard let op = operations.last(where: { $0.name == command }) else {
    exit(2)
}
let args: [Any] = CommandLine.arguments.dropFirst(2).map { $0 }
let result = try op.execute(args: args)
FileHandle.standardOutput.write(try JSONEncoder().encode(result))
"""


def same(value, expected) -> bool:
    if isinstance(value, dict) and isinstance(expected, dict):
        return value.keys() == expected.keys() and all(same(value[k], expected[k]) for k in value)
    if isinstance(value, list) and isinstance(expected, list):
        return len(value) == len(expected) and all(same(a, b) for a, b in zip(value, expected))
    if type(value) in (int, float) and type(expected) in (int, float):
        return math.isclose(value, expected, rel_tol=1e-10)
    return type(value) is type(expected) and value == expected


def build(root: Path, temp: Path) -> Path:
    """Compile just the Swift operations and an ephemeral command dispatcher."""
    directory = root / "MathCLI/Core/Operations" if (root / "MathCLI").exists() else root
    sources, operations = [], []
    for name in SOURCES:
        path = directory / f"{name}.swift"
        if name == "MathOperation" and not path.exists():
            path = directory.parent / path.name
        source = path.read_text(encoding="utf-8")
        sources.append(path)
        operations.extend(re.findall(r"\bstruct\s+(\w+)\s*:\s*MathOperation\b", source))
    main = temp / "main.swift"
    registry = ",\n    ".join(f"{operation}.self" for operation in operations)
    main.write_text(DISPATCHER.replace("@OPERATIONS@", registry), encoding="utf-8")
    executable = temp / "compare"
    subprocess.run(["swiftc", *sources, main, "-o", executable], cwd=temp, check=True)
    return executable


def check(executable: Path, row: dict) -> bool:
    args = shlex.split(row["input"])
    if args[0] in {"load_data", "save_data"}:
        raise ValueError("Keep file operations out of the numeric samples")
    result = subprocess.run(
        [executable, *args], cwd=executable.parent, text=True, capture_output=True, timeout=5
    )
    if result.returncode:
        return False
    output = json.loads(result.stdout)
    # Only unlabeled Swift enum payloads get the synthesized "_0" key.
    if row["type"] not in output:
        return False
    payload = output[row["type"]]
    return same(payload.get("_0", payload), row["swift"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ios", type=Path, help="Path to math_cli_iOS or its Operations directory")
    args = parser.parse_args()
    samples = json.loads(FIXTURE.read_text(encoding="utf-8"))["samples"]
    failures = []
    with tempfile.TemporaryDirectory() as directory:
        program = build(args.ios.resolve(), Path(directory))
        for row in samples:
            try:
                matches = check(program, row)
            except (KeyError, ValueError, subprocess.TimeoutExpired):
                matches = False
            if not matches:
                failures.append(row["input"])
    for command in failures:
        print(f"Changed Swift result for {command}")
    print(f"{len(samples) - len(failures)} of {len(samples)} recorded Swift results reproduced")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
