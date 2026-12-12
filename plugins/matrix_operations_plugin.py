"""Linear algebra on matrix values or dimensions and row-major elements."""

from __future__ import annotations

from numbers import Integral

from core.base_operations import MathOperation
from core.numbers import require_integer, require_number
from utils.lazy_import import LazyModule

REQUIRED_DEPENDENCIES = ("numpy",)
np = LazyModule("numpy")


def _shape(rows, cols):
    rows = require_integer(rows, "Rows")
    cols = require_integer(cols, "Columns")
    if min(rows, cols) < 1:
        raise ValueError("Matrix dimensions must be positive")
    if rows * cols > 1_000_000:
        raise ValueError("Matrix too large for the terminal (maximum 1,000,000 elements)")
    return rows, cols


def _array(values):
    """Validate entries before NumPy can coerce a boolean or lose integer bits."""
    if isinstance(values, np.ndarray) and values.dtype.kind in "iufc":
        return values
    raw = np.asarray(values, dtype=object)
    integral = True
    wide = False
    for value in raw.flat:
        require_number(value, "Matrix entry")
        if isinstance(value, Integral):
            wide |= not -(2**63) <= int(value) < 2**63
        else:
            integral = False
    if integral:
        return raw if wide else raw.astype(np.int64)
    return np.asarray(values)


def _checked(matrix):
    if matrix.dtype.kind == "O":
        for value in matrix.flat:
            require_number(value, "Matrix entry")
    elif matrix.dtype.kind not in "iufc" or not np.isfinite(matrix).all():
        raise ValueError("Matrix entries must be finite numbers")
    return matrix


def _matrix(values, *, square=False):
    if len(values) == 1 and isinstance(values[0], (np.ndarray, list, tuple)):
        matrix = _array(values[0])
        if matrix.ndim != 2:
            raise ValueError("Expected a two-dimensional matrix")
        rows, cols = _shape(*matrix.shape)
        if square and rows != cols:
            raise ValueError("Expected a square matrix")
    else:
        offset = 1 if square else 2
        if len(values) < offset:
            raise ValueError("Supply a matrix or its dimensions followed by its values")
        rows, cols = _shape(values[0], values[offset - 1])
        entries = values[offset:]
        if len(entries) != rows * cols:
            raise ValueError(f"Expected {rows * cols} values for {rows}x{cols}, got {len(entries)}")
        matrix = _array(entries).reshape(rows, cols)
    return _checked(matrix)


def _pair(values, *, multiply):
    if len(values) == 2:
        left = _matrix(values[:1])
        right = _matrix(values[1:])
    else:
        if len(values) < 4:
            raise ValueError("Supply two matrices or dimensions followed by both sets of values")
        rows, cols = _shape(*values[:2])
        offset = 2 + rows * cols
        left = _matrix(values[:offset])
        right_values = values[offset:] if multiply else (rows, cols, *values[offset:])
        right = _matrix(right_values)

    if multiply and left.shape[1] != right.shape[0]:
        raise ValueError(f"Cannot multiply matrices of shapes {left.shape} and {right.shape}")
    if not multiply and left.shape != right.shape:
        raise ValueError("Addition requires two matrices of the same shape")

    if multiply:
        _shape(left.shape[0], right.shape[1])

    # Switch to Python integers if a product or sum could wrap in a NumPy scalar.
    if left.dtype.kind in "iu" and right.dtype.kind in "iu":
        a = max(abs(int(left.min())), abs(int(left.max())))
        b = max(abs(int(right.min())), abs(int(right.max())))
        bound = a * b * left.shape[1] if multiply else a + b
        dtype = object if bound >= 2**63 or max(a, b) >= 2**63 else np.int64
        left, right = left.astype(dtype, copy=False), right.astype(dtype, copy=False)
    return left, right


def _integer_determinant(matrix):
    """Fraction-free Gaussian elimination (Bareiss) with exact row swaps."""
    a = [[int(x) for x in row] for row in matrix]
    sign = previous = 1
    n = len(a)
    for k in range(n - 1):
        if not a[k][k]:
            row = next((r for r in range(k + 1, n) if a[r][k]), None)
            if row is None:
                return 0
            a[k], a[row] = a[row], a[k]
            sign *= -1
        pivot = a[k][k]
        for i in range(k + 1, n):
            for j in range(k + 1, n):
                a[i][j] = (a[i][j] * pivot - a[i][k] * a[k][j]) // previous
        previous = pivot
    return require_number(sign * a[-1][-1], "Determinant")


def _linear_algebra(matrix):
    # NumPy's linear algebra backend cannot consume object arrays directly.
    return _checked(matrix.astype(float)) if matrix.dtype.kind == "O" else matrix


class MatrixCreateOperation(MathOperation):
    name = "matrix"
    args = ["rows", "cols", "*values"]
    help = "Create a row-major matrix, e.g. matrix 2 2 1 2 3 4"
    category = "matrix"

    @classmethod
    def execute(cls, rows, cols, *values):
        return _matrix((rows, cols, *values))


class MatrixAddOperation(MathOperation):
    name = "madd"
    args = ["*matrices"]
    help = "Add two matrices. Use madd $A $B or madd rows cols a... b..."
    category = "matrix"

    @classmethod
    def execute(cls, *values):
        left, right = _pair(values, multiply=False)
        with np.errstate(over="ignore", invalid="ignore"):
            return _checked(left + right)


class MatrixMultiplyOperation(MathOperation):
    name = "mmul"
    args = ["*matrices"]
    help = "Multiply matrices. Use mmul $A $B or mmul r1 c1 a... r2 c2 b..."
    category = "matrix"

    @classmethod
    def execute(cls, *values):
        left, right = _pair(values, multiply=True)
        with np.errstate(over="ignore", invalid="ignore"):
            return _checked(left @ right)


class MatrixMultiplyAlias(MatrixMultiplyOperation):
    name = "matrix_multiply"
    help = "Multiply matrices as on iPhone, e.g. matrix_multiply $A $B"


class MatrixTransposeOperation(MathOperation):
    name = "transpose"
    args = ["*matrix"]
    help = "Transpose a matrix. Use transpose $A or transpose rows cols values..."
    category = "matrix"

    @classmethod
    def execute(cls, *values):
        return _matrix(values).T


class MatrixDeterminantOperation(MathOperation):
    name = "det"
    args = ["*matrix"]
    help = "Determinant of a square matrix. Use det $A or det n values..."
    category = "matrix"

    @classmethod
    def execute(cls, *values):
        matrix = _matrix(values, square=True)
        if matrix.dtype.kind in "iuO" and len(matrix) <= 64:
            return _integer_determinant(matrix)
        with np.errstate(over="ignore", invalid="ignore"):
            return require_number(np.linalg.det(_linear_algebra(matrix)).item(), "Determinant")


class MatrixInverseOperation(MathOperation):
    name = "inverse"
    args = ["*matrix"]
    help = "Invert a square matrix. Use inverse $A or inverse n values..."
    category = "matrix"

    @classmethod
    def execute(cls, *values):
        try:
            return _checked(np.linalg.inv(_linear_algebra(_matrix(values, square=True))))
        except np.linalg.LinAlgError as exc:
            raise ValueError("Matrix is singular and cannot be inverted") from exc


class MatrixEigenvaluesOperation(MathOperation):
    name = "eigenvalues"
    args = ["*matrix"]
    help = "Eigenvalues of a square matrix. Use eigenvalues $A or eigenvalues n values..."
    category = "matrix"

    @classmethod
    def execute(cls, *values):
        return _checked(np.linalg.eigvals(_linear_algebra(_matrix(values, square=True))))


class MatrixEigenvectorsOperation(MathOperation):
    name = "eigenvectors"
    args = ["*matrix"]
    help = "Right eigenvectors as columns. Use eigenvectors $A or eigenvectors n values..."
    category = "matrix"

    @classmethod
    def execute(cls, *values):
        return _checked(np.linalg.eig(_linear_algebra(_matrix(values, square=True)))[1])


class MatrixTraceOperation(MathOperation):
    name = "trace"
    args = ["*matrix"]
    help = "Sum the diagonal. Use trace $A or trace n values..."
    category = "matrix"

    @classmethod
    def execute(cls, *values):
        return require_number(sum(_matrix(values, square=True).diagonal().tolist()), "Trace")


class MatrixRankOperation(MathOperation):
    name = "rank"
    args = ["*matrix"]
    help = "Rank of a matrix. Use rank $A or rank rows cols values..."
    category = "matrix"

    @classmethod
    def execute(cls, *values):
        return int(np.linalg.matrix_rank(_linear_algebra(_matrix(values))))


class IdentityMatrixOperation(MathOperation):
    name = "identity"
    args = ["n"]
    help = "Create an n by n identity matrix"
    category = "matrix"

    @classmethod
    def execute(cls, n):
        return np.eye(*_shape(n, n))


class ZeroMatrixOperation(MathOperation):
    name = "zeros"
    args = ["rows", "cols"]
    help = "Create a matrix filled with zeros"
    category = "matrix"

    @classmethod
    def execute(cls, rows, cols):
        return np.zeros(_shape(rows, cols))


class OnesMatrixOperation(MathOperation):
    name = "ones"
    args = ["rows", "cols"]
    help = "Create a matrix filled with ones"
    category = "matrix"

    @classmethod
    def execute(cls, rows, cols):
        return np.ones(_shape(rows, cols))


class DiagonalMatrixOperation(MathOperation):
    name = "diagonal"
    args = ["*values"]
    help = "Create a diagonal matrix, e.g. diagonal 2 3 5"
    category = "matrix"

    @classmethod
    def execute(cls, *values):
        _shape(len(values), len(values))
        return np.diag(_array(values))
