"""JSON storage for saved bundles and comparison packages."""

from __future__ import annotations

import json
import threading
from pathlib import Path

from datawise.models import InternetBundle, InternetPackage


class DataStoreError(Exception):
    """Raised when saved data cannot be read or written."""


class DataStore:
    """Persists one person's bundles and packages on this computer."""

    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()

    def list_bundles(self) -> list[InternetBundle]:
        data = self._read()
        try:
            return [InternetBundle.from_dict(item) for item in data["bundles"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise DataStoreError("Saved bundle data is not valid.") from exc

    def get_bundle(self, bundle_id: str) -> InternetBundle | None:
        for bundle in self.list_bundles():
            if bundle.id == bundle_id:
                return bundle
        return None

    def save_bundle(self, bundle: InternetBundle) -> InternetBundle:
        with self._lock:
            data = self._load()
            data["bundles"] = [item for item in data["bundles"] if item.get("id") != bundle.id]
            data["bundles"].insert(0, bundle.to_dict())
            self._write(data)
        return bundle

    def delete_bundle(self, bundle_id: str) -> bool:
        with self._lock:
            data = self._load()
            kept = [item for item in data["bundles"] if item.get("id") != bundle_id]
            removed = len(kept) != len(data["bundles"])
            if removed:
                data["bundles"] = kept
                self._write(data)
            return removed

    def list_packages(self) -> list[InternetPackage]:
        data = self._read()
        try:
            return [InternetPackage.from_dict(item) for item in data["packages"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise DataStoreError("Saved package data is not valid.") from exc

    def get_package(self, package_id: str) -> InternetPackage | None:
        for package in self.list_packages():
            if package.id == package_id:
                return package
        return None

    def save_package(self, package: InternetPackage) -> InternetPackage:
        with self._lock:
            data = self._load()
            data["packages"] = [item for item in data["packages"] if item.get("id") != package.id]
            data["packages"].append(package.to_dict())
            self._write(data)
        return package

    def delete_package(self, package_id: str) -> bool:
        with self._lock:
            data = self._load()
            kept = [item for item in data["packages"] if item.get("id") != package_id]
            removed = len(kept) != len(data["packages"])
            if removed:
                data["packages"] = kept
                self._write(data)
            return removed

    def clear_packages(self) -> None:
        with self._lock:
            data = self._load()
            data["packages"] = []
            self._write(data)

    def _read(self) -> dict:
        with self._lock:
            return self._load()

    def _load(self) -> dict:
        if not self.path.exists():
            return {"bundles": [], "packages": [], "currency": "USD"}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DataStoreError("Saved data could not be read.") from exc
        if not isinstance(data, dict):
            raise DataStoreError("Saved data could not be read.")
        bundles = data.get("bundles", [])
        packages = data.get("packages", [])
        if not isinstance(bundles, list) or not isinstance(packages, list):
            raise DataStoreError("Saved data could not be read.")
        data["bundles"] = bundles
        data["packages"] = packages
        data.setdefault("currency", "USD")
        return data

    def _write(self, data: dict) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
            temporary.replace(self.path)
        except OSError as exc:
            raise DataStoreError("Saved data could not be written.") from exc
