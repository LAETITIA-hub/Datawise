"""Mathematical algorithms used by DataWise.

Each method follows one algorithm from the project specification:
data consumed, average usage, estimated remaining time, usage alert,
and cost per GB comparison.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from datawise.formatters import format_number
from datawise.models import InternetBundle, InternetPackage, UsageReport

INSUFFICIENT_ESTIMATE = (
    "There is insufficient usage information to calculate the estimated time."
)


class DataUsageCalculator:
    """Calculates consumption, pace, remaining time, threshold alerts, and cost per GB."""

    def data_consumed(self, initial_gb: float, remaining_gb: float) -> float:
        """Data Consumed = Initial Data − Remaining Data."""
        self._require_positive(initial_gb, "Initial bundle size")
        if remaining_gb < 0:
            raise ValueError("Remaining data cannot be negative.")
        if remaining_gb > initial_gb:
            raise ValueError("Remaining data cannot be greater than the initial bundle size.")
        return initial_gb - remaining_gb

    def average_usage(self, data_consumed: float, time_elapsed: float) -> float:
        """Average Usage = Data Consumed ÷ Time Elapsed."""
        if data_consumed < 0:
            raise ValueError("Data consumed cannot be negative.")
        if time_elapsed <= 0:
            raise ValueError("Time elapsed must be greater than zero.")
        return data_consumed / time_elapsed

    def estimated_remaining_time(self, remaining_gb: float, average_usage: float) -> float | None:
        """Estimated Time = Remaining Data ÷ Average Usage.

        Returns None when average usage is zero, because there is not
        enough usage information to estimate a duration.
        """
        if remaining_gb < 0:
            raise ValueError("Remaining data cannot be negative.")
        if average_usage < 0:
            raise ValueError("Average usage cannot be negative.")
        if average_usage == 0:
            return None
        return remaining_gb / average_usage

    def percentage_consumed(self, data_consumed: float, initial_gb: float) -> float:
        """Percentage Consumed = (Data Consumed ÷ Initial Data) × 100."""
        self._require_positive(initial_gb, "Initial bundle size")
        if data_consumed < 0:
            raise ValueError("Data consumed cannot be negative.")
        return (data_consumed / initial_gb) * 100

    def usage_alert(self, percentage_consumed: float, threshold_percent: float) -> bool:
        """True when consumption has reached or passed the warning threshold."""
        if percentage_consumed < 0:
            raise ValueError("Percentage consumed cannot be negative.")
        if not 0 <= threshold_percent <= 100:
            raise ValueError("Warning threshold must be between 0 and 100.")
        return percentage_consumed >= threshold_percent

    def cost_per_gb(self, price: float, size_gb: float) -> float:
        """Cost per GB = Bundle Price ÷ Bundle Size in GB."""
        if price < 0:
            raise ValueError("Bundle price cannot be negative.")
        if size_gb <= 0:
            raise ValueError("Bundle size must be greater than zero.")
        return price / size_gb

    def analyse(
        self,
        initial_gb: float,
        remaining_gb: float,
        time_elapsed_days: float,
        threshold_percent: float,
        validity_days: int | None = None,
    ) -> UsageReport:
        """Run the consumption, average, estimate, and alert algorithms together."""
        if validity_days is not None and validity_days <= 0:
            raise ValueError("Validity period must be greater than zero.")
        if time_elapsed_days <= 0:
            raise ValueError("Time elapsed must be greater than zero.")

        consumed = self.data_consumed(initial_gb, remaining_gb)
        percentage = self.percentage_consumed(consumed, initial_gb)
        alert = self.usage_alert(percentage, threshold_percent)
        average = self.average_usage(consumed, time_elapsed_days)
        estimated = self.estimated_remaining_time(remaining_gb, average)
        note = INSUFFICIENT_ESTIMATE if estimated is None else None

        return UsageReport(
            initial_gb=initial_gb,
            remaining_gb=remaining_gb,
            consumed_gb=consumed,
            percentage_consumed=percentage,
            time_elapsed_days=time_elapsed_days,
            threshold_percent=threshold_percent,
            average_per_day=average,
            estimated_days=estimated,
            alert=alert,
            validity_days=validity_days,
            estimate_note=note,
            steps=self._steps(initial_gb, remaining_gb, consumed, time_elapsed_days, average, estimated, percentage),
        )

    def _steps(
        self,
        initial_gb: float,
        remaining_gb: float,
        consumed: float,
        time_elapsed_days: float,
        average: float,
        estimated: float | None,
        percentage: float,
    ) -> list[str]:
        steps = [
            (
                f"Data consumed = {format_number(initial_gb)} − {format_number(remaining_gb)} "
                f"= {format_number(consumed)} GB."
            ),
            (
                f"Average usage = {format_number(consumed)} ÷ {format_number(time_elapsed_days)} "
                f"= {format_number(average)} GB per day."
            ),
        ]
        if estimated is None:
            steps.append(INSUFFICIENT_ESTIMATE)
        else:
            steps.append(
                f"Estimated time = {format_number(remaining_gb)} ÷ {format_number(average)} "
                f"= {format_number(estimated)} days."
            )
        steps.append(
            f"Percentage consumed = ({format_number(consumed)} ÷ {format_number(initial_gb)}) "
            f"× 100 = {format_number(percentage, 1)}%."
        )
        return steps

    @staticmethod
    def _require_positive(value: float, label: str) -> None:
        if value <= 0:
            raise ValueError(f"{label} must be greater than zero.")


class BundleMonitor:
    """Applies the usage algorithms to the latest reading of a saved bundle."""

    def __init__(self, bundle: InternetBundle, calculator: DataUsageCalculator | None = None):
        self.bundle = bundle
        self.calculator = calculator or DataUsageCalculator()

    def elapsed_days(self) -> float | None:
        latest = self.bundle.latest_reading()
        if latest is None:
            return None
        start = date.fromisoformat(self.bundle.started_on)
        recorded = date.fromisoformat(latest.recorded_on)
        return float((recorded - start).days)

    def report(self) -> UsageReport | None:
        latest = self.bundle.latest_reading()
        elapsed = self.elapsed_days()
        if latest is None or elapsed is None:
            return None
        if elapsed <= 0:
            return self._report_without_elapsed_time(latest.remaining_gb, elapsed)
        return self.calculator.analyse(
            self.bundle.initial_gb,
            latest.remaining_gb,
            elapsed,
            self.bundle.threshold_percent,
            self.bundle.validity_days,
        )

    def _report_without_elapsed_time(self, remaining_gb: float, elapsed: float) -> UsageReport:
        consumed = self.calculator.data_consumed(self.bundle.initial_gb, remaining_gb)
        percentage = self.calculator.percentage_consumed(consumed, self.bundle.initial_gb)
        alert = self.calculator.usage_alert(percentage, self.bundle.threshold_percent)
        return UsageReport(
            initial_gb=self.bundle.initial_gb,
            remaining_gb=remaining_gb,
            consumed_gb=consumed,
            percentage_consumed=percentage,
            time_elapsed_days=elapsed,
            threshold_percent=self.bundle.threshold_percent,
            average_per_day=None,
            estimated_days=None,
            alert=alert,
            validity_days=self.bundle.validity_days,
            estimate_note=INSUFFICIENT_ESTIMATE,
            steps=[
                (
                    f"Data consumed = {format_number(self.bundle.initial_gb)} − {format_number(remaining_gb)} "
                    f"= {format_number(consumed)} GB."
                ),
                INSUFFICIENT_ESTIMATE,
                (
                    f"Percentage consumed = ({format_number(consumed)} ÷ {format_number(self.bundle.initial_gb)}) "
                    f"× 100 = {format_number(percentage, 1)}%."
                ),
            ],
        )


@dataclass
class RankedPackage:
    """One package after its cost per GB has been calculated."""

    package: InternetPackage
    cost_per_gb: float
    rank: int
    best_value: bool
    value_percent: float


@dataclass
class CurrencyRanking:
    """Packages in one currency, ordered from lowest cost per GB to highest."""

    currency: str
    ranked: list[RankedPackage]


class PackageRanker:
    """Ranks internet packages by cost per GB, lowest price first."""

    def __init__(self, calculator: DataUsageCalculator | None = None):
        self.calculator = calculator or DataUsageCalculator()

    def rank(self, packages: list[InternetPackage]) -> list[CurrencyRanking]:
        """Rank each currency separately so mixed currencies are not compared."""
        groups: dict[str, list[InternetPackage]] = {}
        for package in packages:
            groups.setdefault(package.currency.upper(), []).append(package)
        return [self._rank_group(currency, groups[currency]) for currency in sorted(groups)]

    def _rank_group(self, currency: str, packages: list[InternetPackage]) -> CurrencyRanking:
        scored = [
            (package, self.calculator.cost_per_gb(package.price, package.size_gb))
            for package in packages
        ]
        scored.sort(key=lambda item: (item[1], item[0].name.casefold()))
        lowest = scored[0][1]
        ranked = [
            RankedPackage(
                package=package,
                cost_per_gb=cost,
                rank=index,
                best_value=cost == lowest,
                value_percent=self._value_percent(lowest, cost),
            )
            for index, (package, cost) in enumerate(scored, start=1)
        ]
        return CurrencyRanking(currency=currency, ranked=ranked)

    @staticmethod
    def _value_percent(lowest: float, cost: float) -> float:
        """The lowest cost per GB fills the bar. Higher costs fill less of it."""
        if cost == 0 or lowest == 0:
            return 100.0 if cost == lowest else 0.0
        return (lowest / cost) * 100
