"""
Combinatorics and Number Theory Plugin

Provides combinatorial calculations, number theory functions,
and sequence operations.
"""

import math
from core.base_operations import NumericOperation
from core.numbers import require_integer, validate_count


def _check_trial_division(n):
    # The lightweight installation uses trial division up to sqrt(n).
    if n > 10**12:
        raise ValueError(
            "Number too large for trial division. Install math-cli[scientific] for larger integers."
        )


class CombinationsOperation(NumericOperation):
    name = "combinations"
    category = "number_theory"
    args = ["n", "r"]
    help = "Calculate nCr (n choose r) - number of ways to choose r items from n items"

    @classmethod
    def execute(cls, n, r):
        n, r = validate_count(n, r, ordered=False)
        return math.comb(n, r)


class PermutationsOperation(NumericOperation):
    name = "permutations"
    category = "number_theory"
    args = ["n", "r"]
    help = "Calculate nPr (n permute r) - number of ways to arrange r items from n items"

    @classmethod
    def execute(cls, n, r):
        n, r = validate_count(n, r, ordered=True)
        return math.perm(n, r)


class FibonacciOperation(NumericOperation):
    name = "fibonacci"
    category = "number_theory"
    args = ["n"]
    help = "Calculate the nth Fibonacci number (0-indexed)"

    @classmethod
    def execute(cls, n):
        n = require_integer(n, cls.name)
        if n < 0:
            raise ValueError("Fibonacci index must be non-negative")
        if n > 25000:
            raise ValueError("Fibonacci result is too large to display")
        if n <= 1:
            return n

        a, b = 0, 1
        for _ in range(2, n + 1):
            a, b = b, a + b
        return b


class IsPrimeOperation(NumericOperation):
    name = "is_prime"
    category = "number_theory"
    args = ["n"]
    help = "Check if a number is prime"

    @classmethod
    def execute(cls, n):
        n = require_integer(n, cls.name)
        if n < 2:
            return False
        if n == 2:
            return True
        if n % 2 == 0:
            return False

        _check_trial_division(n)
        for i in range(3, math.isqrt(n) + 1, 2):
            if n % i == 0:
                return False
        return True


class PrimeFactorsOperation(NumericOperation):
    name = "prime_factors"
    category = "number_theory"
    args = ["n"]
    help = "Return a mapping of prime factors to their multiplicities"

    @classmethod
    def execute(cls, n):
        n = require_integer(n, cls.name)
        if n <= 1:
            raise ValueError("Prime factorization requires a number > 1")

        _check_trial_division(n)
        factors = {}
        divisor = 2
        while divisor * divisor <= n:
            while n % divisor == 0:
                factors[divisor] = factors.get(divisor, 0) + 1
                n //= divisor
            divisor = 3 if divisor == 2 else divisor + 2
        if n > 1:
            factors[n] = factors.get(n, 0) + 1
        return factors


class IsEvenOperation(NumericOperation):
    name = "is_even"
    category = "number_theory"
    args = ["n"]
    help = "Return True for even integers"

    @classmethod
    def execute(cls, n):
        n = require_integer(n, cls.name)
        return n % 2 == 0


class IsOddOperation(NumericOperation):
    name = "is_odd"
    category = "number_theory"
    args = ["n"]
    help = "Return True for odd integers"

    @classmethod
    def execute(cls, n):
        n = require_integer(n, cls.name)
        return n % 2 != 0


class DigitSumOperation(NumericOperation):
    name = "digit_sum"
    category = "number_theory"
    args = ["n"]
    help = "Calculate the sum of digits in a number"

    @classmethod
    def execute(cls, n):
        n = abs(require_integer(n, cls.name))  # Work with absolute value
        digit_sum = 0
        while n > 0:
            digit_sum += n % 10
            n //= 10
        return digit_sum


class ReverseNumberOperation(NumericOperation):
    name = "reverse_number"
    category = "number_theory"
    args = ["n"]
    help = "Reverse the digits of a number"

    @classmethod
    def execute(cls, n):
        n = require_integer(n, cls.name)
        sign = -1 if n < 0 else 1
        n = abs(n)

        reversed_n = 0
        while n > 0:
            reversed_n = reversed_n * 10 + n % 10
            n //= 10

        return sign * reversed_n


class IsPerfectSquareOperation(NumericOperation):
    name = "is_perfect_square"
    category = "number_theory"
    args = ["n"]
    help = "Return True for perfect squares"

    @classmethod
    def execute(cls, n):
        n = require_integer(n, cls.name)
        if n < 0:
            return False

        sqrt_n = math.isqrt(n)
        return sqrt_n * sqrt_n == n
