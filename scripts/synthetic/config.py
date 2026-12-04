from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


GENERATOR_VERSION = "1.0.0"
DEFAULT_SEED = 42

SIMULATION_END = datetime(
    2026, 12, 1, tzinfo=timezone.utc
)


@dataclass(frozen=True, slots=True)
class SimulationConfig:
    """Central configuration for synthetic warehouse simulation."""

    profile: str

    warehouses: int
    zones_per_warehouse: int
    locations_per_warehouse: int

    items: int
    suppliers: int
    customers: int
    workers: int

    purchase_orders: int
    call_offs: int

    history_days: int

    seed: int = DEFAULT_SEED

    simulation_end: datetime = SIMULATION_END

    # Procurement variability
    supplier_delay_probability: float = 0.18
    short_delivery_probability: float = 0.08
    over_delivery_probability: float = 0.04

    # Quality exceptions
    damage_probability: float = 0.03
    missing_certificate_probability: float = 0.05

    # Inventory exceptions
    stock_discrepancy_probability: float = 0.06

    # Outbound operational variability
    picking_block_probability: float = 0.08
    transport_delay_probability: float = 0.12
    delivery_rejection_probability: float = 0.03

    # Feature generation
    feature_version: str = "v1"

    # Database insertion batch size
    batch_size: int = 1000

    def __post_init__(self):

        positive_fields = (
            "warehouses",
            "zones_per_warehouse",
            "locations_per_warehouse",
            "items",
            "suppliers",
            "customers",
            "workers",
            "purchase_orders",
            "history_days",
            "batch_size",
        )

        for field in positive_fields:
            if getattr(self, field) <= 0:
                raise ValueError(
                    f"{field} must be positive"
                )

        if self.call_offs < 0:
            raise ValueError(
                "call_offs cannot be negative"
            )

        probability_fields = (
            "supplier_delay_probability",
            "short_delivery_probability",
            "over_delivery_probability",
            "damage_probability",
            "missing_certificate_probability",
            "stock_discrepancy_probability",
            "picking_block_probability",
            "transport_delay_probability",
            "delivery_rejection_probability",
        )

        for field in probability_fields:
            value = getattr(self, field)

            if not 0 <= value <= 1:
                raise ValueError(
                    f"{field} must be between 0 and 1"
                )

        if (
            self.short_delivery_probability
            + self.over_delivery_probability
            > 1
        ):
            raise ValueError(
                "Delivery exception probabilities exceed 1"
            )

        if self.seed < 0:
            raise ValueError(
                "Random seed cannot be negative"
            )

        if self.simulation_end.utcoffset() != timedelta(0):
            raise ValueError(
                "Simulation end must use UTC"
            )

    @property
    def simulation_start(self) -> datetime:
        """Beginning of the historical simulation period."""

        return self.simulation_end - timedelta(
            days=self.history_days
        )

    @property
    def total_zones(self) -> int:
        return (
            self.warehouses
            * self.zones_per_warehouse
        )

    @property
    def total_locations(self) -> int:
        return (
            self.warehouses
            * self.locations_per_warehouse
        )


def get_config(
    profile: str = "small",
    seed: int = DEFAULT_SEED,
) -> SimulationConfig:
    """Return the requested dataset configuration."""

    profiles = {
        "small": {
            "warehouses": 1,
            "zones_per_warehouse": 8,
            "locations_per_warehouse": 80,
            "items": 80,
            "suppliers": 10,
            "customers": 5,
            "workers": 15,
            "purchase_orders": 60,
            "call_offs": 100,
            "history_days": 90,
        },

        "medium": {
            "warehouses": 2,
            "zones_per_warehouse": 8,
            "locations_per_warehouse": 200,
            "items": 300,
            "suppliers": 25,
            "customers": 15,
            "workers": 60,
            "purchase_orders": 500,
            "call_offs": 1000,
            "history_days": 180,
        },

        "full": {
            "warehouses": 3,
            "zones_per_warehouse": 8,
            "locations_per_warehouse": 400,
            "items": 800,
            "suppliers": 45,
            "customers": 30,
            "workers": 120,
            "purchase_orders": 2500,
            "call_offs": 6000,
            "history_days": 365,
        },
    }

    profile = profile.strip().lower()

    if profile not in profiles:
        raise ValueError(
            f"Unknown dataset profile: {profile}. "
            f"Available profiles: {list(profiles)}"
        )

    return SimulationConfig(
        profile=profile,
        seed=seed,
        **profiles[profile],
    )