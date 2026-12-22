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


# Shared after-answer lessons. Keep examples distinct from the user's input
# and from the short descriptions used when browsing the tool catalog.
METHODS = {
    "exact": "Keep a fraction through each step. For example, 1/3 + 1/6 becomes 2/6 + 1/6, which reduces to 1/2.",
    "precision": "Round only once. For a tie, keep an even last digit. At two significant digits 0.125 gives 0.12 and 0.135 gives 0.14.",
    "simplify": "Look for equivalent pieces. Replacing sin²(x) + cos²(x) by 1 often reveals what cancels.",
    "expand": "Distribute each term. In (x + 2)(x + 3), the two cross products give 3x + 2x = 5x.",
    "factor": "Look for a common factor first. In 2x² − 8, take out 2 and split the difference of squares into (x − 2)(x + 2).",
    "factor_complex": "Allow i² = −1. The real polynomial x² + 1 splits into (x − i)(x + i) over the complex numbers.",
    "substitute": "Group every replacement. Substituting −3 into x² means (−3)², so the result is 9.",
    "assume": "A condition can fix a sign. For real x, √(x²) = |x|. If x is negative, this becomes −x.",
    "collect": "Group the coefficients of each power. For example, ax² + bx² becomes (a + b)x².",
    "complete_square": "First normalize the leading coefficient. For x² + 6x, add and subtract 3² to obtain (x + 3)² − 9.",
    "cancel": "Cancel shared factors. For example, (x² − 1)/(x − 1) reduces to x + 1, with x = 1 still excluded.",
    "together": "Find a shared denominator. For example, 1/x + 1/y becomes (x + y)/(xy) when both variables are nonzero.",
    "apart": "Split a fraction into simpler parts. For example, 1/(x(x + 1)) becomes 1/x − 1/(x + 1).",
    "rationalize": "Multiply by a form of 1. For 1/√2, multiply the top and bottom by √2 to get √2/2.",
    "polydiv": "Divide the leading terms, multiply back, then subtract. Repeat until the remainder has lower degree than the divisor.",
    "poly_gcd": "Use successive remainders. The last nonzero remainder, normalized for the coefficient field, gives the common factor.",
    "trigsimp": "Try the Pythagorean identity. Replacing 1 − cos²(x) by sin²(x) can expose a common factor.",
    "expand_trig": "Break an angle into parts. For example, sin(a + b) = sin(a) cos(b) + cos(a) sin(b).",
    "complex_expand": "Collect the real and imaginary terms. In (2 + i)² the last term is i² = −1, giving 3 + 4i.",
    "solve_exact": "Gather the terms on one side and find the zeros. A square can give two roots. For x² = −4 they are 2i and −2i.",
    "solve_real": "Determine the allowed inputs first. Squaring √x = x − 2 gives candidates 1 and 4, but only 4 satisfies the original equation.",
    "inequality_exact": "Divide the number line at zeros and undefined points. Test one value in each interval and check each endpoint separately.",
    "solve_system": "Use all equations together. Adding x + y = 5 and x − y = 1 removes y and gives 2x = 6.",
    "diff_exact": "Differentiate with respect to one variable at a time. In sin(x²), the chain rule gives cos(x²) multiplied by 2x.",
    "implicit_diff": "Treat the dependent variable as a function. In x² + y² = 1, differentiating with respect to x gives 2x + 2y(dy/dx) = 0.",
    "integral_exact": "Think in signed areas. For y = x on [−1, 1], the two triangles have equal areas with opposite signs.",
    "limit_exact": "A limit describes nearby values. For x ≠ 1, (x² − 1)/(x − 1) equals x + 1, so its limit at 1 is 2.",
    "series_exact": "Use powers of the distance from the center. Check both sides. At zero, |x| agrees with x on the right and −x on the left.",
    "sum_exact": "Pairing terms can reveal a pattern. The first and last terms of 1 + 2 + … + n sum to n + 1, as do the next pair.",
    "product_exact": "Look for factors that cancel across terms. In (2/1) × (3/2) × (4/3), only 4/1 remains.",
    "det_exact": "For a 2 × 2 matrix with rows [a,b] and [c,d], subtract the diagonal products to get ad − bc.",
    "inverse_exact": "Place the identity beside the matrix. Row operations that turn the original matrix into the identity turn the other half into the inverse.",
    "rref_exact": "Make each pivot 1 and clear the other entries in its column. The number of pivots gives the rank.",
    "eigen_exact": "An eigenvector v is nonzero and satisfies Av = λv. Find the values of λ for which A − λI has a nontrivial null space.",
    "charpoly": "Form tI − A and take its determinant. For a diagonal matrix, multiply the factors t minus each diagonal entry.",
}
