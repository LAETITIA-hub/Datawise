"""Domain objects for bundles, readings, packages, and usage reports."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from datawise.formatters import format_number


@dataclass
class UsageReading:
    """One record of how much data was left on a given day."""

    id: str
    recorded_on: str
    remaining_gb: float

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "UsageReading":
        return cls(
            id=str(data["id"]),
            recorded_on=str(data["recorded_on"]),
            remaining_gb=float(data["remaining_gb"]),
        )


@dataclass
class InternetBundle:
    """A bundle the user is monitoring over time."""

    id: str
    name: str
    initial_gb: float
    started_on: str
    threshold_percent: float = 80
    validity_days: int | None = None
    price: float | None = None
    currency: str = "USD"
    readings: list[UsageReading] = field(default_factory=list)

    def add_reading(self, reading: UsageReading) -> None:
        self.readings.append(reading)

    def remove_reading(self, reading_id: str) -> bool:
        kept = [reading for reading in self.readings if reading.id != reading_id]
        removed = len(kept) != len(self.readings)
        self.readings = kept
        return removed

    def latest_reading(self) -> UsageReading | None:
        if not self.readings:
            return None
        return max(
            enumerate(self.readings),
            key=lambda item: (item[1].recorded_on, item[0]),
        )[1]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "InternetBundle":
        validity = data.get("validity_days")
        price = data.get("price")
        readings = [UsageReading.from_dict(item) for item in data.get("readings") or []]
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            initial_gb=float(data["initial_gb"]),
            started_on=str(data["started_on"]),
            threshold_percent=float(data.get("threshold_percent", 80)),
            validity_days=int(validity) if validity not in (None, "") else None,
            price=float(price) if price not in (None, "") else None,
            currency=str(data.get("currency") or "USD"),
            readings=readings,
        )


@dataclass
class InternetPackage:
    """An internet package offered for comparison."""

    id: str
    name: str
    price: float
    size_gb: float
    validity_days: int
    currency: str = "USD"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "InternetPackage":
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            price=float(data["price"]),
            size_gb=float(data["size_gb"]),
            validity_days=int(data["validity_days"]),
            currency=str(data.get("currency") or "USD"),
        )


@dataclass
class UsageReport:
    """Results of the consumption, average, estimate, and alert algorithms."""

    initial_gb: float
    remaining_gb: float
    consumed_gb: float
    percentage_consumed: float
    time_elapsed_days: float
    threshold_percent: float
    average_per_day: float | None
    estimated_days: float | None
    alert: bool
    validity_days: int | None = None
    estimate_note: str | None = None
    steps: list[str] = field(default_factory=list)

    @property
    def alert_message(self) -> str:
        if self.alert:
            used = format_number(self.percentage_consumed, 1)
            limit = format_number(self.threshold_percent, 1)
            return (
                f"Warning: {used}% of this bundle has been used, "
                f"which has reached your {limit}% alert."
            )
        remaining = format_number(self.remaining_gb)
        limit = format_number(self.threshold_percent, 1)
        return (
            f"You have {remaining} GB remaining. "
            f"Usage is below your {limit}% alert, so there is no warning."
        )

    @property
    def expiry_note(self) -> str | None:
        if self.estimated_days is None or not self.validity_days:
            return None
        if self.estimated_days > self.validity_days:
            return (
                "The validity period ends before the data runs out, "
                "so some data may go unused."
            )
        if self.estimated_days < self.validity_days:
            return (
                "At this rate the data is likely to run out before the validity period ends."
            )
        return "At this rate the data runs out as the validity period ends."

    def to_dict(self) -> dict:
        data = asdict(self)
        data["alert_message"] = self.alert_message
        data["expiry_note"] = self.expiry_note
        return data
