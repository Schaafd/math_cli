"""Compare the CLI with real outputs from the pinned Swift operation implementations.

The fixture is a sample of direct operation calls, not a run of the iPhone UI.
Differences in units, representations and semantics have explicit checks below.
"""

from collections import Counter
import json
from pathlib import Path

import numpy as np
import pytest

from cli.command_engine import MathCommandEngine


SAMPLES = json.loads((Path(__file__).parent / "fixtures/swift_samples.json").read_text())["samples"]


@pytest.mark.parametrize("row", SAMPLES, ids=lambda row: row["input"].split()[0])
def test_swift_result(operations, row):
    calc = MathCommandEngine(operations, operations.get_operations_metadata(), record_history=False)
    command, expected = row["input"], row["swift"]
    name = command.split()[0]
    actual = calc.execute(command).result
    if row.get("difference") == "rounded unit factor":
        assert actual == pytest.approx(expected, rel=5e-7)
    elif name == "polar":
        assert actual == pytest.approx((2.5, np.arctan2(1.5, 2)))
        converted = calc.execute(command.replace("polar ", "from_polar ")).result
        assert converted == pytest.approx(complex(expected["real"], expected["imaginary"]))
    elif name == "missing_values":
        assert expected == 1 and actual == 0
    elif name == "prime_factors":
        assert Counter(expected) == actual
    elif name == "eigenvectors":
        # The sign of an eigenvector is arbitrary. The phone emits rows.
        mat = np.array([[2, 1], [1, 2]])
        for vectors in (actual, np.array(expected).T):
            values = (np.linalg.inv(vectors) @ mat @ vectors).round(10)
            np.testing.assert_array_equal(np.diag(np.diag(values)), values)
            np.testing.assert_array_equal(sorted(np.diag(values)), [1, 3])
    elif name == "eigenvalues":
        np.testing.assert_allclose(sorted(actual), sorted(expected))
    elif name == "integrate_symbolic":
        assert expected == "2.0*x^3.0 + C" and actual == "2*x**3"
    elif row["type"] == "complex":
        np.testing.assert_allclose(
            actual, complex(expected["real"], expected["imaginary"]), rtol=1e-10
        )
    elif row["type"] in ("boolean", "string"):
        assert actual == expected and type(actual) is type(expected)
    else:
        np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=0)
