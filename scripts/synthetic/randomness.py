from __future__ import annotations

import hashlib
import random

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import TypeVar

import numpy as np
from faker import Faker


T = TypeVar("T")


class RandomContext:
    """Isolated, reproducible random generators."""

    def __init__(
        self,
        seed: int = 42,
        locale: str = "en_GB",
    ):
        if seed < 0:
            raise ValueError(
                "Random seed cannot be negative"
            )

        self.seed = seed
        self.locale = locale

        self.python = random.Random(seed)

        self.numpy = np.random.default_rng(seed)

        self.faker = Faker(locale)
        self.faker.seed_instance(seed)

    def spawn(self, namespace: str) -> RandomContext:
        """Create a deterministic independent random stream."""

        if not namespace.strip():
            raise ValueError(
                "Namespace cannot be empty"
            )

        payload = f"{self.seed}:{namespace}".encode(
            "utf-8"
        )

        digest = hashlib.sha256(payload).digest()

        child_seed = int.from_bytes(
            digest[:8],
            byteorder="big",
        )

        return RandomContext(
            seed=child_seed,
            locale=self.locale,
        )

    def chance(self, probability: float) -> bool:
        """Return True with the supplied probability."""

        if not 0 <= probability <= 1:
            raise ValueError(
                "Probability must be between 0 and 1"
            )

        return self.python.random() < probability

    def integer(
        self,
        minimum: int,
        maximum: int,
    ) -> int:
        """Generate an inclusive random integer."""

        return self.python.randint(
            minimum,
            maximum,
        )

    def uniform(
        self,
        minimum: float,
        maximum: float,
    ) -> float:
        """Generate a uniformly distributed value."""

        if minimum > maximum:
            raise ValueError(
                "Minimum cannot exceed maximum"
            )

        return self.python.uniform(
            minimum,
            maximum,
        )

    def choice(self, values: Sequence[T]) -> T:
        """Select one value from a sequence."""

        if len(values) == 0:
            raise ValueError(
                "Cannot select from an empty sequence"
            )

        return self.python.choice(values)

    def weighted_choice(
        self,
        values: Sequence[T],
        weights: Sequence[float],
    ) -> T:
        """Select a value using relative probabilities."""

        if len(values) == 0:
            raise ValueError(
                "Values cannot be empty"
            )

        if len(values) != len(weights):
            raise ValueError(
                "Values and weights must have equal lengths"
            )

        if any(
            not np.isfinite(w) or w < 0
            for w in weights
        ):
            raise ValueError(
                "Weights must be finite and nonnegative"
            )

        if sum(weights) <= 0:
            raise ValueError(
                "Total weight must be positive"
            )

        return self.python.choices(
            values,
            weights=weights,
            k=1,
        )[0]

    def normal(
        self,
        mean: float,
        standard_deviation: float,
    ) -> float:
        """Generate a normally distributed value."""

        if standard_deviation < 0:
            raise ValueError(
                "Standard deviation cannot be negative"
            )

        return float(
            self.numpy.normal(
                loc=mean,
                scale=standard_deviation,
            )
        )

    def poisson(self, rate: float) -> int:
        """Generate a Poisson-distributed event count."""

        if rate < 0:
            raise ValueError(
                "Poisson rate cannot be negative"
            )

        return int(self.numpy.poisson(rate))

    def lognormal(
        self,
        mean: float,
        sigma: float,
    ) -> float:
        """Generate positive, right-skewed values."""

        if sigma < 0:
            raise ValueError(
                "Sigma cannot be negative"
            )

        return float(
            self.numpy.lognormal(
                mean=mean,
                sigma=sigma,
            )
        )

    def random_datetime(
        self,
        start: datetime,
        end: datetime,
    ) -> datetime:
        """Generate a timestamp within a supplied interval."""

        if start.utcoffset() is None:
            raise ValueError(
                "Start must be timezone-aware"
            )

        if end.utcoffset() is None:
            raise ValueError(
                "End must be timezone-aware"
            )

        if end < start:
            raise ValueError(
                "End cannot precede start"
            )

        duration = end - start

        total_microseconds = (
            duration.days * 86_400_000_000
            + duration.seconds * 1_000_000
            + duration.microseconds
        )

        offset = self.integer(
            0,
            total_microseconds,
        )

        return start + timedelta(
            microseconds=offset
        )