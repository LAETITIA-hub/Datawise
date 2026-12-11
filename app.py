"""DataWise website: track a bundle, estimate how long it lasts, compare packages."""

from __future__ import annotations

import math
import os
import re
import uuid
from datetime import date
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

from datawise.calculator import BundleMonitor, DataUsageCalculator, PackageRanker
from datawise.formatters import format_date, format_days, format_number, format_rate
from datawise.models import InternetBundle, InternetPackage, UsageReading
from datawise.store import DataStore, DataStoreError

BASE_DIR = Path(__file__).resolve().parent
ID_PATTERN = re.compile(r"[0-9a-f]{8}")
MAX_NUMBER = 10_000_000

CHECK_DEFAULTS = {
    "initial_gb": "",
    "remaining_gb": "",
    "time_elapsed": "",
    "threshold_percent": "80",
    "validity_days": "",
}
BUNDLE_DEFAULTS = {
    "name": "",
    "initial_gb": "",
    "started_on": "",
    "threshold_percent": "80",
    "validity_days": "",
    "price": "",
    "currency": "USD",
    "remaining_gb": "",
    "recorded_on": "",
}

EXAMPLE_PACKAGES = (
    ("Daily Pass", 1.5, 1, 1),
    ("Study Week", 6, 6, 7),
    ("Month Saver", 18, 25, 30),
)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("DATAWISE_SECRET", "datawise-local-dev")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

calculator = DataUsageCalculator()
ranker = PackageRanker(calculator)
store = DataStore(BASE_DIR / "data" / "store.json")

app.jinja_env.filters["num"] = format_number
app.jinja_env.filters["rate"] = format_rate
app.jinja_env.filters["days"] = format_days
app.jinja_env.filters["when"] = format_date


@app.route("/", methods=["GET", "POST"])
def dashboard():
    if request.method == "POST":
        form = _check_form_from_request()
        try:
            report = calculator.analyse(
                _required_float(form["initial_gb"], "the initial bundle size"),
                _required_float(form["remaining_gb"], "the remaining data"),
                _required_float(form["time_elapsed"], "the time elapsed"),
                _required_float(form["threshold_percent"], "the warning threshold"),
                _optional_int(form["validity_days"], "The validity period"),
            )
        except (ValueError, DataStoreError) as exc:
            session["check"] = {"form": form, "report": None}
            flash(str(exc), "error")
            return redirect(url_for("dashboard"))
        session["check"] = {"form": form, "report": report.to_dict()}
        return redirect(url_for("dashboard"))
    return _render_dashboard()


@app.get("/check/clear")
def clear_check():
    session.pop("check", None)
    return redirect(url_for("dashboard"))


@app.post("/bundles")
def create_bundle():
    form = _bundle_form_from_request()
    try:
        bundle = InternetBundle(
            id=_new_id(),
            name=_required_name(form["name"], "this bundle"),
            initial_gb=_required_float(form["initial_gb"], "the initial bundle size"),
            started_on=_required_date(form["started_on"], "The start date").isoformat(),
            threshold_percent=_required_float(form["threshold_percent"], "the warning threshold"),
            validity_days=_optional_int(form["validity_days"], "The validity period"),
            price=_optional_float(form["price"], "The price"),
            currency=_currency(form["currency"]),
        )
        if form["remaining_gb"].strip():
            reading_day = _required_date(form["recorded_on"], "The reading date")
            if reading_day < date.fromisoformat(bundle.started_on):
                raise ValueError("A reading cannot be dated before the bundle start date.")
            remaining = _required_float(form["remaining_gb"], "the remaining data")
            calculator.data_consumed(bundle.initial_gb, remaining)
            bundle.add_reading(
                UsageReading(id=_new_id(), recorded_on=reading_day.isoformat(), remaining_gb=remaining)
            )
        elif form["recorded_on"].strip() and not form["remaining_gb"].strip():
            raise ValueError("Enter the remaining data for this reading.")
        store.save_bundle(bundle)
    except (ValueError, DataStoreError) as exc:
        session["bundle_form"] = form
        flash(str(exc), "error")
        return redirect(url_for("dashboard"))
    session.pop("bundle_form", None)
    flash(f"{bundle.name} is now being monitored.", "ok")
    return redirect(url_for("dashboard"))


@app.post("/bundles/<bundle_id>/readings")
def add_reading(bundle_id: str):
    bundle = _bundle_or_404(bundle_id)
    try:
        remaining = _required_float(request.form.get("remaining_gb", ""), "the remaining data")
        reading_day = _required_date(request.form.get("recorded_on", ""), "The reading date")
        if reading_day < date.fromisoformat(bundle.started_on):
            raise ValueError("A reading cannot be dated before the bundle start date.")
        calculator.data_consumed(bundle.initial_gb, remaining)
        bundle.add_reading(
            UsageReading(id=_new_id(), recorded_on=reading_day.isoformat(), remaining_gb=remaining)
        )
        store.save_bundle(bundle)
    except (ValueError, DataStoreError) as exc:
        flash(str(exc), "error")
        return redirect(url_for("dashboard"))
    flash(f"Reading saved for {bundle.name}.", "ok")
    return redirect(url_for("dashboard"))


@app.post("/bundles/<bundle_id>/readings/<reading_id>/delete")
def delete_reading(bundle_id: str, reading_id: str):
    bundle = _bundle_or_404(bundle_id)
    _valid_id_or_404(reading_id)
    if not bundle.remove_reading(reading_id):
        abort(404)
    try:
        store.save_bundle(bundle)
    except DataStoreError as exc:
        flash(str(exc), "error")
        return redirect(url_for("dashboard"))
    flash("Reading removed.", "ok")
    return redirect(url_for("dashboard"))


@app.post("/bundles/<bundle_id>/delete")
def delete_bundle(bundle_id: str):
    _valid_id_or_404(bundle_id)
    try:
        removed = store.delete_bundle(bundle_id)
    except DataStoreError as exc:
        flash(str(exc), "error")
        return redirect(url_for("dashboard"))
    if not removed:
        abort(404)
    flash("Bundle removed.", "ok")
    return redirect(url_for("dashboard"))


@app.route("/compare", methods=["GET", "POST"])
def compare():
    if request.method == "POST":
        try:
            currency = _currency(request.form.get("currency", ""))
            package = InternetPackage(
                id=_new_id(),
                name=_required_name(request.form.get("name", ""), "this package"),
                price=_required_float(request.form.get("price", ""), "the price"),
                size_gb=_required_float(request.form.get("size_gb", ""), "the bundle size"),
                validity_days=_required_int(request.form.get("validity_days", ""), "The validity period"),
                currency=currency,
            )
            if package.price < 0:
                raise ValueError("Bundle price cannot be negative.")
            calculator.cost_per_gb(package.price, package.size_gb)
            store.save_package(package)
        except (ValueError, DataStoreError) as exc:
            session["package_form"] = {
                "name": request.form.get("name", ""),
                "price": request.form.get("price", ""),
                "size_gb": request.form.get("size_gb", ""),
                "validity_days": request.form.get("validity_days", ""),
                "currency": request.form.get("currency", "USD"),
            }
            flash(str(exc), "error")
            return redirect(url_for("compare"))
        session["currency"] = currency
        session.pop("package_form", None)
        flash(f"{package.name} added to the comparison.", "ok")
        return redirect(url_for("compare"))
    return _render_compare()


@app.post("/packages/examples")
def add_examples():
    try:
        currency = _currency(request.form.get("currency", ""))
        for name, price, size_gb, validity_days in EXAMPLE_PACKAGES:
            store.save_package(
                InternetPackage(
                    id=_new_id(),
                    name=name,
                    price=price,
                    size_gb=size_gb,
                    validity_days=validity_days,
                    currency=currency,
                )
            )
    except (ValueError, DataStoreError) as exc:
        flash(str(exc), "error")
        return redirect(url_for("compare"))
    session["currency"] = currency
    flash("Example packages added. Their prices are fictional.", "ok")
    return redirect(url_for("compare"))


@app.post("/packages/<package_id>/delete")
def delete_package(package_id: str):
    _valid_id_or_404(package_id)
    try:
        removed = store.delete_package(package_id)
    except DataStoreError as exc:
        flash(str(exc), "error")
        return redirect(url_for("compare"))
    if not removed:
        abort(404)
    flash("Package removed.", "ok")
    return redirect(url_for("compare"))


@app.post("/packages/clear")
def clear_packages():
    try:
        store.clear_packages()
    except DataStoreError as exc:
        flash(str(exc), "error")
        return redirect(url_for("compare"))
    flash("Comparison cleared.", "ok")
    return redirect(url_for("compare"))


@app.get("/about")
def about():
    return render_template("about.html", active="about")


@app.errorhandler(404)
def not_found(_error):
    return render_template("not_found.html", active=""), 404


@app.errorhandler(DataStoreError)
def storage_failed(error):
    flash(str(error), "error")
    return redirect(request.referrer or url_for("dashboard"))


def _render_dashboard():
    saved = session.get("check") or {}
    form = dict(CHECK_DEFAULTS)
    form.update(saved.get("form") or {})
    bundle_form = dict(BUNDLE_DEFAULTS)
    bundle_form.update(session.get("bundle_form") or {})
    today = date.today().isoformat()
    if not bundle_form["started_on"]:
        bundle_form["started_on"] = today
    if not bundle_form["recorded_on"]:
        bundle_form["recorded_on"] = today
    try:
        monitored = [_bundle_view(bundle) for bundle in reversed(store.list_bundles())]
    except DataStoreError as exc:
        monitored = []
        flash(str(exc), "error")
    return render_template(
        "dashboard.html",
        active="check",
        form=form,
        report=saved.get("report"),
        bundle_form=bundle_form,
        bundle_open=bool(session.get("bundle_form")),
        monitored=monitored,
        today=today,
    )


def _render_compare():
    saved = session.get("package_form") or {}
    form = {
        "name": saved.get("name", ""),
        "price": saved.get("price", ""),
        "size_gb": saved.get("size_gb", ""),
        "validity_days": saved.get("validity_days", ""),
        "currency": saved.get("currency") or session.get("currency") or "USD",
    }
    try:
        packages = store.list_packages()
        rankings = ranker.rank(packages)
    except DataStoreError as exc:
        packages = []
        rankings = []
        flash(str(exc), "error")
    return render_template(
        "compare.html",
        active="compare",
        form=form,
        rankings=rankings,
        package_count=len(packages),
    )


def _bundle_view(bundle: InternetBundle) -> dict:
    monitor = BundleMonitor(bundle, calculator)
    report = monitor.report()
    readings = sorted(bundle.readings, key=lambda reading: (reading.recorded_on, reading.id), reverse=True)
    return {
        "bundle": bundle,
        "report": None if report is None else report.to_dict(),
        "readings": readings,
        "elapsed_days": monitor.elapsed_days(),
    }


def _bundle_or_404(bundle_id: str) -> InternetBundle:
    _valid_id_or_404(bundle_id)
    try:
        bundle = store.get_bundle(bundle_id)
    except DataStoreError as exc:
        flash(str(exc), "error")
        abort(404)
    if bundle is None:
        abort(404)
    return bundle


def _valid_id_or_404(value: str) -> None:
    if not ID_PATTERN.fullmatch(value or ""):
        abort(404)


def _new_id() -> str:
    while True:
        candidate = uuid.uuid4().hex[:8]
        try:
            taken = store.get_bundle(candidate) or store.get_package(candidate)
        except DataStoreError:
            return candidate
        if not taken:
            return candidate


def _check_form_from_request() -> dict:
    return {
        "initial_gb": request.form.get("initial_gb", "").strip(),
        "remaining_gb": request.form.get("remaining_gb", "").strip(),
        "time_elapsed": request.form.get("time_elapsed", "").strip(),
        "threshold_percent": request.form.get("threshold_percent", "").strip() or "80",
        "validity_days": request.form.get("validity_days", "").strip(),
    }


def _bundle_form_from_request() -> dict:
    return {
        "name": request.form.get("name", "").strip(),
        "initial_gb": request.form.get("initial_gb", "").strip(),
        "started_on": request.form.get("started_on", "").strip(),
        "threshold_percent": request.form.get("threshold_percent", "").strip() or "80",
        "validity_days": request.form.get("validity_days", "").strip(),
        "price": request.form.get("price", "").strip(),
        "currency": request.form.get("currency", "").strip() or "USD",
        "remaining_gb": request.form.get("remaining_gb", "").strip(),
        "recorded_on": request.form.get("recorded_on", "").strip(),
    }


def _required_name(raw: str, label: str) -> str:
    name = raw.strip()
    if not name:
        raise ValueError(f"Enter a name for {label}.")
    if len(name) > 60:
        raise ValueError("Use a name of 60 characters or fewer.")
    return name


def _parse_float(raw: str, label: str) -> float | None:
    text = raw.strip()
    if text == "":
        return None
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f"{label} must be a number.") from None
    if isinstance(value, bool) or not math.isfinite(value):
        raise ValueError(f"{label} must be a number.")
    if abs(value) > MAX_NUMBER:
        raise ValueError(f"{label} is too large.")
    return value


def _required_float(raw: str, label: str) -> float:
    value = _parse_float(raw, _sentence_label(label))
    if value is None:
        raise ValueError(f"Enter {label}.")
    return value


def _optional_float(raw: str, label: str) -> float | None:
    value = _parse_float(raw, label)
    if value is not None and value < 0:
        raise ValueError(f"{label} cannot be negative.")
    return value


def _sentence_label(label: str) -> str:
    if label[:1].islower():
        return label[:1].upper() + label[1:]
    return label


def _required_int(raw: str, label: str) -> int:
    value = _optional_int(raw, label)
    if value is None:
        raise ValueError(f"{label} is required.")
    return value


def _optional_int(raw: str, label: str) -> int | None:
    text = raw.strip()
    if text == "":
        return None
    if not re.fullmatch(r"\d+", text):
        raise ValueError(f"{label} must be a whole number of days.")
    value = int(text)
    if value < 1:
        raise ValueError(f"{label} must be at least 1 day.")
    if value > 3650:
        raise ValueError(f"{label} is too large.")
    return value


def _required_date(raw: str, label: str) -> date:
    text = raw.strip()
    if not text:
        raise ValueError(f"{label} is required.")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"{label} must be a valid date.") from None


def _currency(raw: str) -> str:
    text = raw.strip().upper()
    if not text:
        return "USD"
    if not re.fullmatch(r"[A-Z$€£¥]{1,8}", text):
        raise ValueError("Use a currency code such as USD, UGX, KES, or ZAR.")
    return text


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
