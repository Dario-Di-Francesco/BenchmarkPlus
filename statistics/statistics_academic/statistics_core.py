"""PRE-R1 / NOT RELEASED: pure mathematics for frozen R1.2 SPEC section 4.

No evidence reader, filesystem operations, CLI, JSON report or performance
interpretation. Inputs are in-memory UINT32 samples, including every zero.
The adapter's minimum of 50 records and nonzero requirement do not apply here.
Fractions are exact; use format_six for decimal estimators and bin edges.
Only standard-library modules are used. No physical time unit is inferred.
"""

from dataclasses import dataclass
from fractions import Fraction
from math import isqrt
from typing import Iterable, Optional, Tuple


_SCALE = 1_000_000
_UINT32_MAX = (1 << 32) - 1
_PROBABILITIES = (
    ("P05", Fraction(5, 100)),
    ("P25", Fraction(25, 100)),
    ("P50", Fraction(50, 100)),
    ("P75", Fraction(75, 100)),
    ("P95", Fraction(95, 100)),
    ("P99", Fraction(99, 100)),
)


def _exact(value):
    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise TypeError("expected an integer or exact Fraction")
    return Fraction(value)


def _millionths(value: int) -> str:
    # Applying the sign after rounding also suppresses negative zero.
    sign = "-" if value < 0 else ""
    whole, decimal = divmod(abs(value), _SCALE)
    return f"{sign}{whole}.{decimal:06d}"


def format_six(value) -> str:
    """Round an integer/Fraction to six decimal places, nearest/ties-to-even."""
    value = _exact(value)
    magnitude, remainder = divmod(abs(value.numerator) * _SCALE,
                                  value.denominator)
    twice = 2 * remainder
    if twice > value.denominator or (
        twice == value.denominator and magnitude % 2
    ):
        magnitude += 1
    return _millionths(-magnitude if value < 0 else magnitude)


def sqrt_six(radicand) -> str:
    """Exactly round sqrt(nonnegative integer/Fraction), without floats."""
    radicand = _exact(radicand)
    if radicand < 0:
        raise ValueError("square root requires a nonnegative radicand")
    scaled_numerator = radicand.numerator * _SCALE * _SCALE
    denominator = radicand.denominator
    lower = isqrt(scaled_numerator // denominator)
    midpoint_square = denominator * (2 * lower + 1) ** 2
    comparison = 4 * scaled_numerator - midpoint_square
    if comparison > 0 or (comparison == 0 and lower % 2):
        lower += 1
    return _millionths(lower)


def _quantile_sorted(values, probability: Fraction) -> Fraction:
    """Type 7 on a nonempty sorted integer sequence, exact interpolation."""
    position = (len(values) - 1) * probability
    index = position.numerator // position.denominator
    weight = position - index
    return ((1 - weight) * values[index]
            + weight * values[min(index + 1, len(values) - 1)])


@dataclass(frozen=True)
class HistogramBin:
    index: int
    count: int
    lower: Fraction
    upper: Fraction
    lower_inclusive: bool
    upper_inclusive: bool


@dataclass(frozen=True)
class Statistics:
    """Mathematical result, not the final report schema.

    Rational estimators/edges remain exact. Standard deviations are the
    required six-decimal strings; variances retain their exact radicands.
    Percentiles are immutable (label, exact value) pairs in fixed order.
    """

    count: int
    min: int
    max: int
    sum: int
    sum_squares: int
    mean: Fraction
    population_variance: Fraction
    population_std: str
    sample_variance: Optional[Fraction]
    sample_std: Optional[str]
    sample_std_availability: str
    median: Fraction
    percentiles: Tuple[Tuple[str, Fraction], ...]
    histogram: Tuple[HistogramBin, ...]
    range: int
    zero_count: int
    nonzero_count: int
    distinct_count: int
    q1: Fraction
    q3: Fraction
    iqr: Fraction
    mad_from_median: Fraction


def compute_statistics(samples: Iterable[int]) -> Statistics:
    """Describe all supplied UINT32 integers; preserve the caller's input.

    Accepts one-pass iterables. Rejects empty data, bools, nonintegers and
    out-of-range values rather than filtering or coercing any observation.
    N=1 and all-zero data are valid mathematical boundary cases.
    """
    values = []
    total = total_squares = zeros = 0
    for sample in samples:
        if isinstance(sample, bool) or not isinstance(sample, int):
            raise TypeError("every sample must be a UINT32 integer")
        if not 0 <= sample <= _UINT32_MAX:
            raise ValueError("sample outside UINT32 range")
        values.append(sample)
        total += sample
        total_squares += sample * sample
        zeros += sample == 0
    count = len(values)
    if not count:
        raise ValueError("at least one sample is required")
    values.sort()  # This is our own copy; no observations are removed.
    minimum, maximum = values[0], values[-1]
    spread = maximum - minimum
    numerator = count * total_squares - total * total
    population_variance = Fraction(numerator, count * count)
    sample_variance = (Fraction(numerator, count * (count - 1))
                       if count >= 2 else None)
    percentiles = tuple((name, _quantile_sorted(values, probability))
                        for name, probability in _PROBABILITIES)
    quantiles = dict(percentiles)
    median = quantiles["P50"]

    # The median is integral or half-integral. Scale deviations to integers
    # before sorting, then restore the exact scale after their type-7 median.
    deviations = sorted(abs(sample * median.denominator - median.numerator)
                        for sample in values)
    mad = (_quantile_sorted(deviations, Fraction(1, 2))
           / median.denominator)

    if spread == 0:
        histogram = (HistogramBin(0, count, Fraction(minimum),
                                  Fraction(maximum), True, True),)
    else:
        counts = [0] * 10
        for sample in values:
            # Exact rational bin assignment, including the closed maximum.
            index = min(9, (10 * (sample - minimum)) // spread)
            counts[index] += 1
        histogram = tuple(
            HistogramBin(index, counts[index],
                         Fraction(minimum) + Fraction(index * spread, 10),
                         Fraction(minimum) + Fraction((index + 1) * spread, 10),
                         True, index == 9)
            for index in range(10)
        )

    distinct = 1 + sum(values[index] != values[index - 1]
                       for index in range(1, count))
    q1, q3 = quantiles["P25"], quantiles["P75"]
    return Statistics(
        count=count, min=minimum, max=maximum, sum=total,
        sum_squares=total_squares, mean=Fraction(total, count),
        population_variance=population_variance,
        population_std=sqrt_six(population_variance),
        sample_variance=sample_variance,
        sample_std=(sqrt_six(sample_variance)
                    if sample_variance is not None else None),
        sample_std_availability="AVAILABLE" if count >= 2 else "N_LT_2",
        median=median, percentiles=percentiles, histogram=histogram,
        range=spread, zero_count=zeros, nonzero_count=count - zeros,
        distinct_count=distinct, q1=q1, q3=q3, iqr=q3 - q1,
        mad_from_median=mad,
    )
