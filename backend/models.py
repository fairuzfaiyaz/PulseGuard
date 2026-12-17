"""
PulseGuard - models.py
Loads the two trained Decision Trees saved by the notebook (Joblib files)
and runs them. A "bundle" is a dict saved with joblib.dump():

  {
    "model": DecisionTreeClassifier,
    "feature_names": [...],        # exact order used in training
    "classes": [...],
    "model_name": "model1_signal_quality",
    "trained_at": "2026-...",
    "params": {"max_depth": .., "min_samples_leaf": ..},
    "preprocessing": {"fs": {...}, "window_s": 4, ...},
    "synthetic": False,            # True if trained on SYNTHETIC test data
    "n_train_windows": ..., "n_participants": ...
  }

The server REFUSES to start if feature_names does not match features.py,
because the model would then receive numbers in the wrong order.
"""
from __future__ import annotations

import logging
from pathlib import Path

import joblib

from features import MODEL1_FEATURES, MODEL2_FEATURES, features_to_row

log = logging.getLogger("pulseguard.models")


class FeatureOrderError(RuntimeError):
    pass


class LoadedModel:
    def __init__(self, bundle: dict, path: Path):
        self.bundle = bundle
        self.path = path
        self.model = bundle["model"]
        self.feature_names = list(bundle["feature_names"])
        self.synthetic = bool(bundle.get("synthetic", False))
        self.size_bytes = path.stat().st_size

    @property
    def source_label(self) -> str:
        return "model_SYNTHETIC" if self.synthetic else "model"

    def predict(self, features: dict) -> tuple[str, dict]:
        row = [features_to_row(features, self.feature_names)]
        label = str(self.model.predict(row)[0])
        proba = {}
        if hasattr(self.model, "predict_proba"):
            p = self.model.predict_proba(row)[0]
            proba = {str(c): float(v) for c, v in zip(self.model.classes_, p)}
        return label, proba

    def info(self) -> dict:
        b = self.bundle
        return {
            "path": str(self.path), "size_bytes": self.size_bytes, "synthetic": self.synthetic,
            "trained_at": b.get("trained_at"), "params": b.get("params"),
            "feature_names": self.feature_names, "n_participants": b.get("n_participants"),
            "n_train_samples": b.get("n_train_samples"),
        }


def load_model(path: Path, expected_features: list[str]) -> LoadedModel | None:
    """Load a bundle. Returns None if the file does not exist yet (not trained)."""
    if not path.exists():
        log.warning("Model file not found: %s (train it with the notebook)", path)
        return None
    bundle = joblib.load(path)
    names = list(bundle.get("feature_names", []))
    if names != list(expected_features):
        raise FeatureOrderError(
            f"{path.name}: feature order {names} does not match features.py {expected_features}. "
            "Retrain the model with the current features.py.")
    m = LoadedModel(bundle, path)
    if m.synthetic:
        log.warning("!!! %s was trained on SYNTHETIC data: its outputs are NOT results !!!", path.name)
    log.info("Loaded %s (%d bytes)", path.name, m.size_bytes)
    return m


def load_all(models_dir: Path) -> tuple[LoadedModel | None, LoadedModel | None]:
    m1 = load_model(models_dir / "model1_signal_quality.joblib", MODEL1_FEATURES)
    m2 = load_model(models_dir / "model2_resting_state.joblib", MODEL2_FEATURES)
    return m1, m2
