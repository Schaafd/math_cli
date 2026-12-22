"""Metadata only. Discover commands without importing the algebra engine."""

from __future__ import annotations

from typing import NamedTuple


class Form(NamedTuple):
    title: str
    fields: tuple[str, ...]
    sample: tuple[str, ...]
    help: str
    topic: str = "algebra"
    optional: int = 0


EXPRESSION = ("expression",)
AXIS = ("expression", "variable")
BOUNDS = ("expression", "variable", "lower", "upper")
MATRIX = ("matrix",)
SYSTEM = ("equations", "variables")

# The Swift runtime and the Field Guide consume the same editable examples.
FORMS = {
    "exact": Form(
        "Exact value",
        EXPRESSION,
        ("1/3 + sqrt(8)/4",),
        "Keep fractions, radicals, π and complex values exact. Decimal input is a rational number.",
    ),
    "precision": Form(
        "High precision",
        ("expression", "digits"),
        ("pi", "50"),
        "Evaluate the original formula to 1–250 significant digits. The default is 50.",
        optional=1,
    ),
    "simplify": Form(
        "Simplify",
        EXPRESSION,
        ("(x^2-1)/(x-1)",),
        "Simplify a symbolic expression. Keep the restrictions of the original formula.",
    ),
    "expand": Form(
        "Expand",
        EXPRESSION,
        ("(x+y)^3",),
        "Distribute products and powers, keeping all coefficients exact.",
    ),
    "factor": Form(
        "Factor",
        EXPRESSION,
        ("x^4-y^4",),
        "Factor polynomials over the rationals, including several variables.",
    ),
    "factor_complex": Form(
        "Complex factors",
        EXPRESSION,
        ("x^4-1",),
        "Factor a polynomial over the Gaussian rationals, allowing i.",
    ),
    "substitute": Form(
        "Substitute",
        ("expression", "replacements"),
        ("a*x^2+b", "a=1/3; b=2; x=3"),
        "Substitute values or formulas simultaneously. Separate replacements with semicolons.",
    ),
    "assume": Form(
        "Simplify with assumptions",
        ("expression", "assumptions"),
        ("sqrt(x^2)", "x>0"),
        "Declare real variables or signs for one calculation. Try x real, x>0, x<0 or x integer.",
    ),
    "collect": Form(
        "Collect terms",
        AXIS,
        ("a*x+b*x+2*x^2", "x"),
        "Group like powers of a variable. Other symbols stay as coefficients.",
    ),
    "complete_square": Form(
        "Complete the square",
        AXIS,
        ("2*x^2-8*x+5", "x"),
        "Write a quadratic in vertex form with exact coefficients.",
    ),
    "cancel": Form(
        "Cancel factors",
        EXPRESSION,
        ("(x^2-4)/(x-2)",),
        "Reduce a rational expression. A cancelled zero of the denominator stays excluded.",
    ),
    "together": Form(
        "Common denominator",
        EXPRESSION,
        ("1/x+1/(x+1)",),
        "Combine fractions over a common denominator.",
    ),
    "apart": Form(
        "Partial fractions",
        AXIS,
        ("(2*x+3)/(x^2-1)", "x"),
        "Split a rational function into simpler fractions in one variable.",
    ),
    "rationalize": Form(
        "Rationalize",
        EXPRESSION,
        ("1/(sqrt(3)+sqrt(2))",),
        "Remove radicals from numeric denominators using conjugates.",
    ),
    "polydiv": Form(
        "Polynomial division",
        ("dividend", "divisor", "variable"),
        ("x^3+2*x+1", "x-1", "x"),
        "Return the quotient and remainder. Multiply the quotient by the divisor and add the remainder.",
    ),
    "poly_gcd": Form(
        "Common factor",
        ("first", "second", "variable"),
        ("x^3-1", "x^2-1", "x"),
        "Find the greatest common polynomial divisor of two expressions.",
    ),
    "trigsimp": Form(
        "Trig identities",
        EXPRESSION,
        ("sin(x)^4-cos(x)^4",),
        "Simplify with trigonometric identities. Angles are in radians.",
    ),
    "expand_trig": Form(
        "Expand angles",
        EXPRESSION,
        ("sin(2*x+y)",),
        "Expand sums of angles and small integer multiples of an angle.",
    ),
    "complex_expand": Form(
        "Real and imaginary parts",
        EXPRESSION,
        ("(a+b*i)^3",),
        "Separate a complex expression into real and imaginary terms, assuming real variables.",
    ),
    "solve_exact": Form(
        "Exact solutions",
        ("equation", "variable"),
        ("a*x^2+b*x+c=0", "x"),
        "Solve over the complex numbers with exact coefficients. Other letters are parameters.",
        optional=1,
    ),
    "solve_real": Form(
        "Real solutions",
        ("equation", "variable"),
        ("sin(x)=1/2", "x"),
        "Find the real solution set, including periodic families. Angles are in radians.",
        optional=1,
    ),
    "inequality_exact": Form(
        "Exact intervals",
        ("comparison", "variable"),
        ("x^2<2", "x"),
        "Solve an inequality or a chain of inequalities on the real line with exact endpoints.",
        optional=1,
    ),
    "solve_system": Form(
        "Symbolic system",
        SYSTEM,
        ("x+y=5; x*y=6", "x,y"),
        "Solve simultaneous equations. Separate equations with semicolons and unknowns with commas.",
    ),
    "diff_exact": Form(
        "Symbolic derivative",
        ("expression", "variable", "order"),
        ("exp(a*x)*sin(x)", "x", "2"),
        "Differentiate a formula with symbolic coefficients. Order can be 1–20.",
        "calculus",
        1,
    ),
    "implicit_diff": Form(
        "Implicit derivative",
        ("equation", "dependent", "independent"),
        ("x^2+y^2=25", "y", "x"),
        "Find dy/dx from a relation without first isolating y.",
        "calculus",
    ),
    "integral_exact": Form(
        "Exact integral",
        BOUNDS,
        ("exp(-x^2)", "x", "-inf", "inf"),
        "Find a definite integral with exact or infinite endpoints.",
        "calculus",
    ),
    "limit_exact": Form(
        "Symbolic limit",
        ("expression", "variable", "point"),
        ("(1+1/x)^x", "x", "inf"),
        "Find an exact two-sided limit at a finite point or a limit at infinity.",
        "calculus",
    ),
    "series_exact": Form(
        "Power series",
        ("expression", "variable", "point", "order"),
        ("sin(x)/x", "x", "0", "8"),
        "Expand about a point through terms below the requested order, including the error term.",
        "calculus",
    ),
    "sum_exact": Form(
        "Symbolic sum",
        BOUNDS,
        ("k^2", "k", "1", "n"),
        "Sum a sequence inclusively. The upper bound can be a symbol or infinity.",
        "sequences",
    ),
    "product_exact": Form(
        "Symbolic product",
        BOUNDS,
        ("k", "k", "1", "n"),
        "Multiply a sequence over integer bounds, including symbolic endpoints.",
        "sequences",
    ),
    "det_exact": Form(
        "Exact determinant",
        MATRIX,
        ("[[a,b],[c,d]]",),
        "Find a determinant using exact arithmetic and symbolic entries.",
        "matrices",
    ),
    "inverse_exact": Form(
        "Exact inverse",
        MATRIX,
        ("[[1,2],[3,4]]",),
        "Invert a nonsingular matrix, preserving fractions and parameters.",
        "matrices",
    ),
    "rref_exact": Form(
        "Exact row reduction",
        MATRIX,
        ("[[2,1,1],[1,-1,0]]",),
        "Reduce rows without floating-point rounding. The final column can hold constants.",
        "matrices",
    ),
    "eigen_exact": Form(
        "Exact eigenvalues",
        MATRIX,
        ("[[1,1],[1,0]]",),
        "Find exact eigenvalues with multiplicity, including complex and irrational roots.",
        "matrices",
    ),
    "charpoly": Form(
        "Characteristic polynomial",
        ("matrix", "variable"),
        ("[[1,1],[1,0]]", "t"),
        "Compute det(tI − A) to study the eigenvalues of a square matrix.",
        "matrices",
    ),
}

STANDARD = frozenset({"simplify", "expand", "factor"})
NEW = FORMS.keys() - STANDARD
