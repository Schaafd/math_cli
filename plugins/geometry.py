"""
Geometric Functions Plugin

Provides geometric calculations including distance, areas, and
basic geometric operations.
"""

import math
from core.base_operations import NumericOperation
from core.numbers import require_integer


class DistanceOperation(NumericOperation):
    name = "distance"
    category = "geometry"
    args = ["x1", "y1", "x2", "y2"]
    help = "Calculate the Euclidean distance between two points (x1,y1) and (x2,y2)"

    @classmethod
    def execute(cls, x1, y1, x2, y2):
        return math.hypot(x2 - x1, y2 - y1)


class Distance3DOperation(NumericOperation):
    name = "distance3d"
    category = "geometry"
    args = ["x1", "y1", "z1", "x2", "y2", "z2"]
    help = "Calculate the 3D Euclidean distance between two points"

    @classmethod
    def execute(cls, x1, y1, z1, x2, y2, z2):
        return math.hypot(x2 - x1, y2 - y1, z2 - z1)


class CircleAreaOperation(NumericOperation):
    name = "area_circle"
    category = "geometry"
    args = ["radius"]
    help = "Calculate the area of a circle given its radius"

    @classmethod
    def execute(cls, radius):
        if radius < 0:
            raise ValueError("Radius must be non-negative")
        return math.pi * radius**2


class CircleCircumferenceOperation(NumericOperation):
    name = "circumference"
    category = "geometry"
    args = ["radius"]
    help = "Calculate the circumference of a circle given its radius"

    @classmethod
    def execute(cls, radius):
        if radius < 0:
            raise ValueError("Radius must be non-negative")
        return 2 * math.pi * radius


class TriangleAreaOperation(NumericOperation):
    name = "area_triangle"
    category = "geometry"
    args = ["base", "height"]
    help = "Calculate the area of a triangle given base and height"

    @classmethod
    def execute(cls, base, height):
        if base < 0 or height < 0:
            raise ValueError("Base and height must be non-negative")
        return 0.5 * base * height


class TriangleAreaHeronsOperation(NumericOperation):
    name = "area_triangle_heron"
    category = "geometry"
    args = ["a", "b", "c"]
    help = "Calculate triangle area using Heron's formula given three sides"

    @classmethod
    def execute(cls, a, b, c):
        if a <= 0 or b <= 0 or c <= 0:
            raise ValueError("All sides must be positive")
        # Kahan's rearrangement of Heron's formula, with the two large
        # factors scaled by a and the two small ones by c. This preserves
        # a thin base even when adding it to a long side would lose it.
        a, b, c = sorted((a, b, c), reverse=True)
        gap = a - b
        if gap >= c:
            raise ValueError(
                "Invalid triangle: sum of any two sides must be greater than the third"
            )

        span = 1 + b / a
        base = c / a
        shape = (span + base) * (span - base) * ((c - gap) / c) * (1 + gap / c)
        return a * (0.25 * math.sqrt(shape)) * c


class RectangleAreaOperation(NumericOperation):
    name = "area_rectangle"
    category = "geometry"
    args = ["length", "width"]
    help = "Calculate the area of a rectangle"

    @classmethod
    def execute(cls, length, width):
        if length < 0 or width < 0:
            raise ValueError("Length and width must be non-negative")
        return length * width


class RectanglePerimeterOperation(NumericOperation):
    name = "perimeter_rectangle"
    category = "geometry"
    args = ["length", "width"]
    help = "Calculate the perimeter of a rectangle"

    @classmethod
    def execute(cls, length, width):
        if length < 0 or width < 0:
            raise ValueError("Length and width must be non-negative")
        return 2 * (length + width)


class SquareAreaOperation(NumericOperation):
    name = "area_square"
    category = "geometry"
    args = ["side"]
    help = "Calculate the area of a square"

    @classmethod
    def execute(cls, side):
        if side < 0:
            raise ValueError("Side length must be non-negative")
        return side**2


class SphereVolumeOperation(NumericOperation):
    name = "volume_sphere"
    category = "geometry"
    args = ["radius"]
    help = "Calculate the volume of a sphere"

    @classmethod
    def execute(cls, radius):
        if radius < 0:
            raise ValueError("Radius must be non-negative")
        return (4 / 3) * math.pi * radius**3


class SphereSurfaceAreaOperation(NumericOperation):
    name = "surface_area_sphere"
    category = "geometry"
    args = ["radius"]
    help = "Calculate the surface area of a sphere"

    @classmethod
    def execute(cls, radius):
        if radius < 0:
            raise ValueError("Radius must be non-negative")
        return 4 * math.pi * radius**2


class CylinderVolumeOperation(NumericOperation):
    name = "volume_cylinder"
    category = "geometry"
    args = ["radius", "height"]
    help = "Calculate the volume of a cylinder"

    @classmethod
    def execute(cls, radius, height):
        if radius < 0 or height < 0:
            raise ValueError("Radius and height must be non-negative")
        return math.pi * radius**2 * height


class PythagoreanOperation(NumericOperation):
    name = "pythagorean"
    category = "geometry"
    args = ["a", "b"]
    help = "Calculate the hypotenuse of a right triangle using Pythagorean theorem"

    @classmethod
    def execute(cls, a, b):
        if a < 0 or b < 0:
            raise ValueError("Both sides must be non-negative")
        return math.hypot(a, b)


class PythagoreanSideOperation(NumericOperation):
    name = "pythagorean_side"
    category = "geometry"
    args = ["hypotenuse", "side"]
    help = "Calculate the unknown side of a right triangle given hypotenuse and one side"

    @classmethod
    def execute(cls, hypotenuse, side):
        if hypotenuse <= 0 or side <= 0:
            raise ValueError("Hypotenuse and side must be positive")
        if side >= hypotenuse:
            raise ValueError("Side must be less than hypotenuse")
        return math.sqrt(hypotenuse**2 - side**2)


class RegularPolygonAreaOperation(NumericOperation):
    name = "area_regular_polygon"
    category = "geometry"
    args = ["sides", "length"]
    help = "Calculate the area of a regular polygon given number of sides and side length"

    @classmethod
    def execute(cls, sides, length):
        sides = require_integer(sides, "Number of sides")
        if sides < 3:
            raise ValueError("Number of sides must be an integer >= 3")
        if length <= 0:
            raise ValueError("Side length must be positive")

        return (sides * length**2) / (4 * math.tan(math.pi / sides))
