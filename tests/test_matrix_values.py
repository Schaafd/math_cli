"""Matrices can be passed by value and by dimensions followed by row-major data."""

import numpy as np
import pytest

from core.variables import get_variable_store


def test_matrix_addition_both_forms(operations):
    expected = [[11, 22], [33, 44]]
    result = operations.execute_operation("madd", 2, 2, 1, 2, 3, 4, 10, 20, 30, 40)
    np.testing.assert_array_equal(result, expected)
    get_variable_store().set("A", np.array([[1, 2], [3, 4]]))
    get_variable_store().set("B", np.array([[10, 20], [30, 40]]))
    np.testing.assert_array_equal(operations.execute_operation("madd", "$A", "$B"), expected)


def test_matrix_multiply_accepts_values_and_legacy_encoding(operations):
    a, b = [[1, 2, 3], [4, 5, 6]], [[1], [2], [3]]
    for name in ("mmul", "matrix_multiply"):
        np.testing.assert_array_equal(operations.execute_operation(name, a, b), [[14], [32]])
        np.testing.assert_array_equal(
            operations.execute_operation(name, 2, 3, 1, 2, 3, 4, 5, 6, 3, 1, 1, 2, 3),
            [[14], [32]],
        )


@pytest.mark.parametrize(
    "name,expected",
    [
        ("trace", 7),
        ("rank", 2),
        ("det", 10),
        ("inverse", [[0.5, 0], [0, 0.2]]),
        ("transpose", [[2, 0], [0, 5]]),
        ("eigenvalues", [2, 5]),
    ],
)
def test_matrix_operations_accept_previous_values(operations, name, expected):
    a = np.array([[2, 0], [0, 5]])
    np.testing.assert_allclose(operations.execute_operation(name, a), expected)


def test_diagonal_and_eigenvectors(operations):
    a = operations.execute_operation("diagonal", 2, 3)
    np.testing.assert_array_equal(a, [[2, 0], [0, 3]])
    v = operations.execute_operation("eigenvectors", a)
    np.testing.assert_array_equal(abs(v), [[1, 0], [0, 1]])


@pytest.mark.parametrize(
    "name,args",
    [
        ("mmul", [1, 1, 2, 1, 1, 3, 99]),
        ("mmul", [1.5, 1, 2, 1, 1, 3]),
        ("madd", [1, 2, 3, 4, 5]),
        ("madd", [[[1]], [[1, 2]]]),
        ("matrix", [1, 1, "oops"]),
        ("matrix", [0, 1]),
        ("zeros", [-1, 2]),
        ("identity", [0]),
        ("det", [[[1, 2]]]),
        ("rank", [1, 2, 1]),
    ],
)
def test_matrix_rejects_incompatible_shapes_and_extra_values(operations, name, args):
    with pytest.raises(ValueError):
        operations.execute_operation(name, *args)


def test_integer_matrices_do_not_wrap_at_64_bits(operations):
    assert operations.execute_operation("mmul", 1, 1, 2**40, 1, 1, 2**40)[0, 0] == 2**80
    assert operations.execute_operation("trace", 2, 2**62, 0, 0, 2**62) == 2**63


@pytest.mark.parametrize(
    "source,expected",
    [
        ("det [[1,2],[3,4]]", -2),
        ("trace [[1, 2], [3, 4]]", 5),
        ("madd [[1, 2], [3, 4]] [[2, 1], [4, 3]]", [[3, 3], [7, 7]]),
        ("matrix_multiply [[1,2],[3,4]] [[5],[6]]", [[17], [39]]),
        ("diagonal [2,3,4]", [[2, 0, 0], [0, 3, 0], [0, 0, 4]]),
        ("mmul 1 1 1099511627776 1 1 1099511627776 | trace", 2**80),
    ],
)
def test_bracketed_matrices_and_exact_output_chaining(operations, source, expected):
    from cli.command_engine import MathCommandEngine

    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), record_history=False
    )
    value = engine.execute(source).result
    if isinstance(expected, int):
        assert value == expected
    else:
        np.testing.assert_array_equal(value, expected)


def test_integer_determinants_are_exact(operations):
    assert operations.execute_operation("det", [[2, 0], [0, 5]]) == 10
    n = 10**12
    assert operations.execute_operation("det", [[n + 1, n], [n, n - 1]]) == -1


@pytest.mark.parametrize(
    "command,args",
    [
        ("madd", [[[1e308]], [[1e308]]]),
        ("mmul", [[[1e308]], [[2]]]),
        ("trace", [[[1e308, 0], [0, 1e308]]]),
        ("matrix", [1, 2, True, 1]),
    ],
)
def test_matrices_do_not_silently_produce_invalid_results(operations, command, args):
    with pytest.raises(ValueError):
        operations.execute_operation(command, *args)


def test_determinants_cross_check_against_independent_symbolic_evaluation(operations):
    import sympy

    random = np.random.default_rng(79)
    for n in range(1, 9):
        for _ in range(5):
            a = random.integers(-1000, 1000, size=(n, n))
            a[0, 0] = 0  # pivoting and singular rows
            assert operations.execute_operation("det", a) == int(sympy.Matrix(a).det())


def test_panel_multiplication_rejects_excessive_output_size(operations):
    with pytest.raises(ValueError, match="too large"):
        operations.execute_operation("mmul", np.ones((1100, 1)), np.ones((1, 1100)))
