"""Number theory and combinatorics plugin for Math Zen."""

from core.base_operations import NumericOperation
import math
from core.numbers import validate_count
from core.numbers import factorial, require_integer
from utils.lazy_import import LazyModule


REQUIRED_DEPENDENCIES = ("sympy",)
sympy = LazyModule("sympy")


def _bounded(n, maximum, label):
    if n > maximum:
        raise ValueError(f"{label} input too large. Maximum {maximum}.")
    return n


# Factorization and enumeration costs grow rapidly with the input.
_MAX_FACTOR = 2**64 - 1


class IsPrimeOperation(NumericOperation):
    """Test if a number is prime."""

    name = "is_prime"
    args = ["n"]
    help = "Test if prime: is_prime 17 -> true"
    category = "number_theory"

    @classmethod
    def execute(cls, n: int) -> bool:
        """Test if number is prime.

        Args:
            n: Number to test

        Returns:
            True if prime, False otherwise
        """
        n = require_integer(n, cls.name)
        if n < 2:
            return False
        if n.bit_length() > 4096:
            raise ValueError("Number too large for a primality test (4096 bits maximum)")
        return sympy.isprime(n)


class PrimeFactorsOperation(NumericOperation):
    """Find prime factorization of a number."""

    name = "prime_factors"
    args = ["n"]
    help = "Prime factorization: prime_factors 84"
    category = "number_theory"

    @classmethod
    def execute(cls, n: int) -> dict:
        """Find prime factorization.

        Args:
            n: Number to factor

        Returns:
            Dictionary of {prime: power}
        """
        n = require_integer(n, cls.name)
        if n < 2:
            raise ValueError("Number must be >= 2")

        return sympy.factorint(_bounded(n, _MAX_FACTOR, cls.name))


class GCDOperation(NumericOperation):
    """Calculate greatest common divisor."""

    name = "gcd"
    args = ["*numbers"]
    help = "Greatest common divisor: gcd 48 18 24"
    category = "number_theory"

    @classmethod
    def execute(cls, *numbers) -> int:
        """Calculate GCD.

        Args:
            *numbers: Numbers to find GCD of

        Returns:
            Greatest common divisor
        """
        if len(numbers) == 0:
            raise ValueError("Need at least one number")

        return math.gcd(*(require_integer(n, cls.name) for n in numbers))


class LCMOperation(NumericOperation):
    """Calculate least common multiple."""

    name = "lcm"
    args = ["*numbers"]
    help = "Least common multiple: lcm 12 18 24"
    category = "number_theory"

    @classmethod
    def execute(cls, *numbers) -> int:
        """Calculate LCM.

        Args:
            *numbers: Numbers to find LCM of

        Returns:
            Least common multiple
        """
        if len(numbers) == 0:
            raise ValueError("Need at least one number")

        return math.lcm(*(require_integer(n, cls.name) for n in numbers))


class ModPowerOperation(NumericOperation):
    """Calculate modular exponentiation (a^b mod m)."""

    name = "mod_power"
    args = ["base", "exponent", "modulus"]
    help = "Modular power: mod_power 3 4 5 -> 3^4 mod 5"
    category = "number_theory"

    @classmethod
    def execute(cls, base: int, exponent: int, modulus: int) -> int:
        """Calculate modular exponentiation.

        Args:
            base: Base number
            exponent: Exponent
            modulus: Modulus

        Returns:
            base^exponent mod modulus
        """
        base = require_integer(base, cls.name)
        exponent = require_integer(exponent, cls.name)
        modulus = require_integer(modulus, cls.name)

        if modulus <= 0:
            raise ValueError("Modulus must be positive")

        return pow(base, exponent, modulus)


class ModInverseOperation(NumericOperation):
    """Calculate modular multiplicative inverse."""

    name = "mod_inverse"
    args = ["a", "m"]
    help = "Modular inverse: mod_inverse 3 11"
    category = "number_theory"

    @classmethod
    def execute(cls, a: int, m: int) -> int:
        """Calculate modular inverse.

        Args:
            a: Number
            m: Modulus

        Returns:
            x such that (a * x) mod m = 1

        Raises:
            ValueError: If inverse doesn't exist
        """
        a = require_integer(a, cls.name)
        m = require_integer(m, cls.name)

        try:
            return int(sympy.mod_inverse(a, m))
        except ValueError:
            raise ValueError(f"Modular inverse of {a} mod {m} does not exist")


class PermutationsOperation(NumericOperation):
    """Calculate permutations P(n, r) = n!/(n-r)!"""

    name = "permutations"
    args = ["n", "r"]
    help = "Permutations: permutations 5 3 -> 60"
    category = "number_theory"

    @classmethod
    def execute(cls, n: int, r: int) -> int:
        """Calculate permutations.

        Args:
            n: Total items
            r: Items to arrange

        Returns:
            Number of permutations
        """
        n, r = validate_count(n, r, ordered=True)
        return math.perm(n, r)


class CombinationsOperation(NumericOperation):
    """Calculate combinations C(n, r) = n!/(r!(n-r)!)"""

    name = "combinations"
    args = ["n", "r"]
    help = "Combinations: combinations 5 3 -> 10"
    category = "number_theory"

    @classmethod
    def execute(cls, n: int, r: int) -> int:
        """Calculate combinations.

        Args:
            n: Total items
            r: Items to choose

        Returns:
            Number of combinations
        """
        n, r = validate_count(n, r, ordered=False)
        return math.comb(n, r)


class FactorialOperation(NumericOperation):
    """Calculate factorial n!"""

    name = "factorial"
    args = ["n"]
    help = "Factorial: factorial 5 -> 120"
    category = "number_theory"

    @classmethod
    def execute(cls, n: int) -> int:
        """Calculate factorial.

        Args:
            n: Non-negative integer

        Returns:
            n!
        """
        return factorial(n)


class FibonacciOperation(NumericOperation):
    """Calculate nth Fibonacci number."""

    name = "fibonacci"
    args = ["n"]
    help = "Fibonacci number: fibonacci 10 -> 55"
    category = "number_theory"

    @classmethod
    def execute(cls, n: int) -> int:
        """Calculate nth Fibonacci number.

        Args:
            n: Index (0-indexed)

        Returns:
            nth Fibonacci number
        """
        n = require_integer(n, cls.name)
        if n < 0:
            raise ValueError("Index must be non-negative")

        if n > 25000:
            raise ValueError("Fibonacci result is too large to display")
        return int(sympy.fibonacci(n))


class BinomialCoefficientOperation(NumericOperation):
    """Calculate binomial coefficient (n choose k)."""

    name = "binomial"
    args = ["n", "k"]
    help = "Binomial coefficient: binomial 5 2 -> 10"
    category = "number_theory"

    @classmethod
    def execute(cls, n: int, k: int) -> int:
        """Calculate binomial coefficient.

        Args:
            n: Upper index
            k: Lower index

        Returns:
            Binomial coefficient C(n, k)
        """
        n = require_integer(n, cls.name)
        k = require_integer(k, cls.name)

        if 0 <= k <= n:
            validate_count(n, k, ordered=False)
        return math.comb(n, k)


class IsCoprime(NumericOperation):
    """Test if two numbers are coprime (GCD = 1)."""

    name = "is_coprime"
    args = ["a", "b"]
    help = "Test if coprime: is_coprime 8 15 -> true"
    category = "number_theory"

    @classmethod
    def execute(cls, a: int, b: int) -> bool:
        """Test if numbers are coprime.

        Args:
            a: First number
            b: Second number

        Returns:
            True if coprime
        """
        a = require_integer(a, cls.name)
        b = require_integer(b, cls.name)

        return math.gcd(a, b) == 1


class EulerTotientOperation(NumericOperation):
    """Calculate Euler's totient function φ(n)."""

    name = "euler_phi"
    args = ["n"]
    help = "Euler totient: euler_phi 12 -> 4"
    category = "number_theory"

    @classmethod
    def execute(cls, n: int) -> int:
        """Calculate Euler's totient.

        Args:
            n: Positive integer

        Returns:
            φ(n) - count of numbers ≤ n that are coprime to n
        """
        n = require_integer(n, cls.name)
        if n < 1:
            raise ValueError("n must be positive")

        return int(sympy.totient(_bounded(n, _MAX_FACTOR, cls.name)))


class NextPrimeOperation(NumericOperation):
    """Find the next prime number after n."""

    name = "next_prime"
    args = ["n"]
    help = "Next prime: next_prime 10 -> 11"
    category = "number_theory"

    @classmethod
    def execute(cls, n: int) -> int:
        """Find next prime.

        Args:
            n: Starting number

        Returns:
            Next prime after n
        """
        n = require_integer(n, cls.name)
        return int(sympy.nextprime(_bounded(n, 2**256 - 1, cls.name)))


class NthPrimeOperation(NumericOperation):
    """Find the nth prime number."""

    name = "nth_prime"
    args = ["n"]
    help = "Nth prime: nth_prime 10 -> 29"
    category = "number_theory"

    @classmethod
    def execute(cls, n: int) -> int:
        """Find nth prime.

        Args:
            n: Index (1-indexed)

        Returns:
            nth prime number
        """
        n = require_integer(n, cls.name)
        if n < 1:
            raise ValueError("Index must be positive")

        return int(sympy.prime(_bounded(n, 10_000_000, cls.name)))


class PrimeCountOperation(NumericOperation):
    """Count primes less than or equal to n."""

    name = "prime_count"
    args = ["n"]
    help = "Count primes: prime_count 100 -> 25"
    category = "number_theory"

    @classmethod
    def execute(cls, n: int) -> int:
        """Count primes up to n.

        Args:
            n: Upper limit

        Returns:
            Number of primes <= n
        """
        n = require_integer(n, cls.name)
        if n < 2:
            return 0

        return int(sympy.primepi(_bounded(n, 10**10, cls.name)))


# All operations are automatically discovered by the plugin manager


def _positive(value):
    n = require_integer(value)
    if n < 1:
        raise ValueError("Expected a positive integer")
    return _bounded(n, _MAX_FACTOR, "Factorization")


def _index(value, maximum):
    n = require_integer(value)
    if not 0 <= n <= maximum:
        raise ValueError(f"Expected an index from 0 to {maximum}")
    return n


class DivisorsOperation(NumericOperation):
    name = "divisors"
    args = ["n"]
    category = "number_theory"
    help = "List the positive divisors of n in ascending order"

    @classmethod
    def execute(cls, n):
        return [int(value) for value in sympy.divisors(_positive(n))]


class PerfectNumberOperation(NumericOperation):
    name = "perfect_number"
    args = ["n"]
    category = "number_theory"
    help = "Test whether n equals the sum of its positive proper divisors"

    @classmethod
    def execute(cls, n):
        n = require_integer(n)
        return n > 1 and int(sympy.divisor_sigma(n)) == 2 * n


class CatalanOperation(NumericOperation):
    name = "catalan"
    args = ["n"]
    category = "number_theory"
    help = "Return the nth Catalan number, starting at index 0"

    @classmethod
    def execute(cls, n):
        n = _index(n, 7500)
        return math.comb(2 * n, n) // (n + 1)


class BellNumberOperation(NumericOperation):
    name = "bell_number"
    args = ["n"]
    category = "number_theory"
    help = "Count the partitions of an n-element set"

    @classmethod
    def execute(cls, n):
        return int(sympy.bell(_index(n, 1000)))


class StirlingOperation(NumericOperation):
    name = "stirling"
    args = ["n", "k"]
    category = "number_theory"
    help = "Count partitions into k nonempty subsets (Stirling number of the second kind)"

    @classmethod
    def execute(cls, n, k):
        from sympy.functions.combinatorial.numbers import stirling

        return int(stirling(_index(n, 1000), _index(k, 1000), kind=2))


class PartitionOperation(NumericOperation):
    name = "partition"
    args = ["n"]
    category = "number_theory"
    help = "Count the integer partitions of n"

    @classmethod
    def execute(cls, n):
        return int(sympy.partition(_index(n, 1_000_000)))


class MobiusOperation(NumericOperation):
    name = "mobius"
    args = ["n"]
    category = "number_theory"
    help = "Return the Möbius function of a positive integer"

    @classmethod
    def execute(cls, n):
        return int(sympy.mobius(_positive(n)))


class TotientOperation(NumericOperation):
    name = "totient"
    args = ["n"]
    category = "number_theory"
    help = "Count integers from 1 through n that are coprime to n (Euler's totient)"

    @classmethod
    def execute(cls, n):
        return int(sympy.totient(_positive(n)))
