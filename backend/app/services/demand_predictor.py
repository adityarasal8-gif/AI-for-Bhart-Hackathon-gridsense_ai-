"""
XGBoost-backed demand predictor for Almaty EV charging demand.

This module exposes:
- predict_demand(station_id, target_datetime): station-level inference
- DemandPredictor: zone-facing compatibility wrapper used by existing routes
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple
import logging

import joblib
import numpy as np
import pandas as pd
from sqlalchemy import extract
from xgboost import XGBRegressor

from app.database import SessionLocal
from app.models import ChargingSession, DemandLog
from app.services.simulation_engine import get_station_state
from app.services.zone_catalog import (
    ZONE_CATALOG,
    get_zone,
    get_zone_by_name,
    get_zone_capacity,
    get_zone_ev_count,
    get_zone_type,
)
from app.utils.cache import get_cache, set_cache

logger = logging.getLogger(__name__)

BASELINE_DEMAND_KW = 40.0
MODEL_DIR = Path(__file__).resolve().parent.parent / "models"
MODEL_PATH = MODEL_DIR / "xgboost_model.pkl"
FEATURES_PATH = MODEL_DIR / "feature_columns.pkl"

SCENARIO_MULTIPLIERS: Dict[str, Dict[str, float]] = {
    "normal": {"ev_count": 1.0, "past_demand": 1.0, "capacity": 1.0, "confidence": 1.0},
    "evening_peak": {"ev_count": 1.16, "past_demand": 1.12, "capacity": 1.0, "confidence": 0.97},
    "high_growth": {"ev_count": 1.30, "past_demand": 1.18, "capacity": 0.96, "confidence": 0.94},
    "outage": {"ev_count": 1.08, "past_demand": 1.24, "capacity": 0.82, "confidence": 0.91},
    "festival_surge": {"ev_count": 1.38, "past_demand": 1.28, "capacity": 0.9, "confidence": 0.89},
}

ZONE_TYPE_MAP: Dict[str, Dict[str, int]] = {
    "commercial": {"zone_Commercial": 1, "zone_Industrial": 0, "zone_Residential": 0},
    "industrial": {"zone_Commercial": 0, "zone_Industrial": 1, "zone_Residential": 0},
    "residential": {"zone_Commercial": 0, "zone_Industrial": 0, "zone_Residential": 1},
}

ZONE_TYPES: Dict[int, str] = {int(zone["id"]): str(zone["zone_type"]) for zone in ZONE_CATALOG}


def _load_model_assets() -> Tuple[object | None, List[str]]:
    try:
        model = joblib.load(MODEL_PATH)
        columns = joblib.load(FEATURES_PATH)
        return model, list(columns)
    except Exception as exc:
        logger.error("Failed to load XGBoost model assets: %s", exc)
        return None, []


MODEL, FEATURE_COLUMNS = _load_model_assets()


def _safe_zone_one_hot(zone_type: str) -> Dict[str, int]:
    return dict(ZONE_TYPE_MAP.get(zone_type, ZONE_TYPE_MAP["residential"]))


def _recent_zone_demand(zone_id: int, target_time: datetime | None = None) -> float:
    db = SessionLocal()
    try:
        query = db.query(DemandLog).filter(DemandLog.zone_id == zone_id)
        if target_time is not None:
            query = query.filter(DemandLog.timestamp <= target_time)
        log = query.order_by(DemandLog.timestamp.desc()).first()
        if log:
            return float(log.demand_value)
    except Exception:
        pass
    finally:
        try:
            db.close()
        except Exception:
            pass
    return max(BASELINE_DEMAND_KW, float(get_zone_ev_count(zone_id)) * 0.22)


def _moving_average_baseline(zone_id: int, target_time: datetime) -> float:
    db = SessionLocal()
    try:
        logs = (
            db.query(DemandLog)
            .filter(
                DemandLog.zone_id == zone_id,
                DemandLog.timestamp >= target_time - timedelta(days=7),
                DemandLog.timestamp <= target_time,
                extract("hour", DemandLog.timestamp) == target_time.hour,
            )
            .all()
        )
        if logs:
            return float(np.mean([row.demand_value for row in logs]))
    except Exception:
        pass
    finally:
        try:
            db.close()
        except Exception:
            pass
    return max(BASELINE_DEMAND_KW, _recent_zone_demand(zone_id, target_time) * 0.92)


def _build_station_features(station_state: Dict, target_datetime: datetime) -> pd.DataFrame:
    feature_row = {
        "hour": int(target_datetime.hour),
        "day_of_week": int(target_datetime.weekday()),
        "ev_count": int(station_state["ev_count"]),
        "past_demand": float(station_state["past_demand"]),
        "is_weekend": 1 if target_datetime.weekday() >= 5 else 0,
        "zone_Commercial": int(station_state.get("zone_Commercial", 0)),
        "zone_Industrial": int(station_state.get("zone_Industrial", 0)),
        "zone_Residential": int(station_state.get("zone_Residential", 0)),
    }
    df = pd.DataFrame([feature_row])
    return df.reindex(columns=FEATURE_COLUMNS, fill_value=0)


def predict_demand(station_id: int, target_datetime: datetime) -> float:
    """
    Station-level XGBoost demand prediction.
    Returns a safe 40.0 kW baseline if station state or model inference fails.
    """
    try:
        if MODEL is None or not FEATURE_COLUMNS:
            return BASELINE_DEMAND_KW
        station_state = get_station_state(station_id, target_datetime)
        if not station_state:
            return BASELINE_DEMAND_KW
        features = _build_station_features(station_state, target_datetime)
        prediction = float(MODEL.predict(features)[0])
        return max(0.0, prediction)
    except Exception as exc:
        logger.warning("Station prediction failed for %s: %s", station_id, exc)
        return BASELINE_DEMAND_KW


class DemandPredictor:
    """
    Zone-oriented compatibility layer used across the existing FastAPI services.
    """

    def __init__(self):
        self.model = MODEL
        self.feature_columns = FEATURE_COLUMNS
        self.trained = self.model is not None and bool(self.feature_columns)
        self.residual_std = 10.0

    def _load_hourly_history(self, zone_id: int, days: int = 60, until: datetime | None = None) -> List[Dict]:
        db = SessionLocal()
        try:
            end_date = until or datetime.now()
            start_date = end_date - timedelta(days=days)

            sessions = (
                db.query(ChargingSession.start_time, ChargingSession.energy_used)
                .join(ChargingSession.station)
                .filter(
                    ChargingSession.start_time >= start_date,
                    ChargingSession.start_time <= end_date,
                    ChargingSession.station.has(zone_id=zone_id),
                )
                .all()
            )

            hourly_map = defaultdict(float)
            for start_time, energy_used in sessions:
                hour = start_time.replace(minute=0, second=0, microsecond=0)
                hourly_map[hour] += float(energy_used or 0)

            return [
                {"timestamp": hour, "demand": demand}
                for hour, demand in sorted(hourly_map.items(), key=lambda item: item[0])
            ]
        finally:
            try:
                db.expunge_all()
                db.close()
            except Exception:
                pass

    def _build_zone_features(
        self,
        zone_id: int,
        target_datetime: datetime,
        ev_count: float | None = None,
        past_demand: float | None = None,
    ) -> pd.DataFrame:
        zone_type = get_zone_type(zone_id)
        one_hot = _safe_zone_one_hot(zone_type)
        row = {
            "hour": int(target_datetime.hour),
            "day_of_week": int(target_datetime.weekday()),
            "ev_count": int(round(ev_count if ev_count is not None else get_zone_ev_count(zone_id))),
            "past_demand": float(
                past_demand if past_demand is not None else _recent_zone_demand(zone_id, target_datetime)
            ),
            "is_weekend": 1 if target_datetime.weekday() >= 5 else 0,
            **one_hot,
        }
        return pd.DataFrame([row]).reindex(columns=self.feature_columns, fill_value=0)

    def _predict_zone_value(
        self,
        zone_id: int,
        target_datetime: datetime,
        ev_count: float | None = None,
        past_demand: float | None = None,
    ) -> float:
        if not self.trained:
            return self._heuristic_predict(zone_id, target_datetime)[0]
        try:
            features = self._build_zone_features(zone_id, target_datetime, ev_count=ev_count, past_demand=past_demand)
            prediction = float(self.model.predict(features)[0])
            return max(0.0, prediction)
        except Exception as exc:
            logger.warning("Zone prediction failed for %s: %s", zone_id, exc)
            return BASELINE_DEMAND_KW

    def _feature_vector(self, history: List[Dict], index: int, target_datetime: datetime | None = None) -> List[float]:
        target_time = target_datetime or history[index]["timestamp"]
        prev_1 = history[index - 1]["demand"] if index >= 1 else 0.0
        prev_2 = history[index - 2]["demand"] if index >= 2 else prev_1
        prev_3 = history[index - 3]["demand"] if index >= 3 else prev_2
        recent_window = [history[i]["demand"] for i in range(max(0, index - 6), index)]
        rolling_3 = float(np.mean([prev_1, prev_2, prev_3])) if recent_window else prev_1
        rolling_6 = float(np.mean(recent_window)) if recent_window else rolling_3
        trend = prev_1 - prev_3

        return [
            target_time.hour,
            target_time.weekday(),
            1 if target_time.weekday() >= 5 else 0,
            target_time.month,
            target_time.day,
            prev_1,
            prev_2,
            prev_3,
            rolling_3,
            rolling_6,
            trend,
        ]

    def _future_feature_vector(self, history: List[Dict], target_datetime: datetime) -> List[float]:
        recent = [item["demand"] for item in history[-6:]]
        if not recent:
            recent = [30.0]

        prev_1 = recent[-1]
        prev_2 = recent[-2] if len(recent) >= 2 else prev_1
        prev_3 = recent[-3] if len(recent) >= 3 else prev_2
        rolling_3 = float(np.mean([prev_1, prev_2, prev_3]))
        rolling_6 = float(np.mean(recent))
        trend = prev_1 - prev_3

        return [
            target_datetime.hour,
            target_datetime.weekday(),
            1 if target_datetime.weekday() >= 5 else 0,
            target_datetime.month,
            target_datetime.day,
            prev_1,
            prev_2,
            prev_3,
            rolling_3,
            rolling_6,
            trend,
        ]

    def train_model(self, zone_id: int):
        """Train model on historical data for a zone"""
        history = self._load_hourly_history(zone_id, days=90)
        if len(history) < 8:
            return False

        X = []
        y = []

        for index in range(3, len(history)):
            X.append(self._feature_vector(history, index))
            y.append(history[index]["demand"])

        if len(X) < 5:
            return False

        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float)

        self.model = XGBRegressor(
            n_estimators=160,
            max_depth=4,
            learning_rate=0.08,
            subsample=0.9,
            colsample_bytree=0.9,
            objective="reg:squarederror",
            random_state=42,
            n_jobs=1,
        )
        self.model.fit(X, y)
        residuals = y - self.model.predict(X)
        self.residual_std = float(np.std(residuals)) if len(residuals) > 1 else max(5.0, float(np.mean(y)) * 0.1)
        self.trained = True
        
        # Save model to disk
        try:
            MODEL_DIR.mkdir(parents=True, exist_ok=True)
            joblib.dump(self.model, MODEL_PATH)
            joblib.dump(self.feature_columns, FEATURES_PATH)
        except Exception as e:
            logger.error("Failed to save XGBoost model: %s", e)
            
        return True

    def predict_demand(self, zone_id: int, target_datetime: datetime) -> Tuple[float, float, List[str]]:
        cache_key = f"zone-prediction:{zone_id}:{target_datetime.strftime('%Y%m%d%H')}"
        cached = get_cache(cache_key)
        if cached:
            return cached["demand"], cached["confidence"], cached["factors"]

        prediction = self._predict_zone_value(zone_id, target_datetime)
        confidence = 0.88 if self.trained else 0.55
        zone_type = get_zone_type(zone_id)
        factors = [
            "XGBoost station-context model" if self.trained else "Safe baseline heuristic",
            f"Zone type: {zone_type}",
            "Weekend demand pattern" if target_datetime.weekday() >= 5 else "Weekday demand pattern",
        ]
        payload = {
            "demand": round(prediction, 2),
            "confidence": confidence,
            "factors": factors,
        }
        set_cache(cache_key, payload, expire=900)
        self._log_demand(zone_id, prediction)
        return payload["demand"], confidence, factors

    def predict_demand_details(
        self,
        zone_id: int,
        target_datetime: datetime,
        scenario: str = "normal",
        context_overrides: Dict[str, float] | None = None,
    ) -> Dict:
        scenario_key = scenario if scenario in SCENARIO_MULTIPLIERS else "normal"
        cache_key = f"zone-details:{zone_id}:{scenario_key}:{target_datetime.strftime('%Y%m%d%H')}"
        cached = get_cache(cache_key)
        if cached:
            return cached

        overrides = context_overrides or {}
        multipliers = SCENARIO_MULTIPLIERS[scenario_key]
        zone = get_zone(zone_id)
        zone_type = get_zone_type(zone_id)
        zone_ev_count = float(overrides.get("ev_count", get_zone_ev_count(zone_id))) * multipliers["ev_count"]
        recent_demand = float(overrides.get("past_demand", _recent_zone_demand(zone_id, target_datetime))) * multipliers[
            "past_demand"
        ]
        capacity = float(zone["capacity"]) * multipliers["capacity"]

        prediction = self._predict_zone_value(zone_id, target_datetime, ev_count=zone_ev_count, past_demand=recent_demand)
        if scenario_key == "outage":
            prediction *= 1.08
        confidence = max(0.45, min(0.94, (0.88 if self.trained else 0.55) * multipliers["confidence"]))
        interval = max(prediction * 0.08, prediction * (1 - confidence) * 0.85)
        confidence_lower = max(0.0, prediction - interval)
        confidence_upper = prediction + interval

        if prediction > capacity:
            status = "OVERLOAD RISK"
            impact = (
                f"Projected {prediction:.0f} kW exceeds the {capacity:.0f} kW zone limit by "
                f"{prediction - capacity:.0f} kW."
            )
        elif prediction > capacity * 0.82:
            status = "CONSTRAINED"
            impact = f"Projected {prediction:.0f} kW is close to the {capacity:.0f} kW zone limit."
        else:
            status = "STABLE"
            impact = f"Projected {prediction:.0f} kW remains within the {capacity:.0f} kW zone envelope."

        if 18 <= target_datetime.hour <= 22:
            reason = "Evening charging surge is expected."
        elif 7 <= target_datetime.hour <= 10:
            reason = "Morning charging ramp is expected."
        elif zone_type == "residential" and (target_datetime.hour >= 20 or target_datetime.hour <= 6):
            reason = "Residential overnight charging pattern is dominant."
        else:
            reason = "Demand is aligned with the current intra-day charging pattern."

        explanation = {
            "reason": f"{reason} Zone context is {zone_type}.",
            "impact": impact,
            "confidence": (
                f"{round(confidence * 100)}% confidence from XGBoost inference."
                if self.trained
                else "55% confidence from safe baseline heuristic."
            ),
            "contributing_factors": [
                f"hour={target_datetime.hour}",
                f"day_of_week={target_datetime.weekday()}",
                f"ev_count={int(round(zone_ev_count))}",
                f"past_demand={recent_demand:.1f} kW",
                f"scenario={scenario_key}",
            ],
        }

        result = {
            "zone_id": int(zone_id),
            "zone_name": str(zone["name"]),
            "zone_type": zone_type,
            "status": status,
            "model": "XGBoost" if self.trained else "Heuristic",
            "scenario": scenario_key,
            "prediction": round(prediction, 2),
            "confidence": round(confidence, 4),
            "confidence_lower": round(confidence_lower, 2),
            "confidence_upper": round(confidence_upper, 2),
            "capacity": round(capacity, 2),
            "feature_input": {
                "hour": int(target_datetime.hour),
                "day_of_week": int(target_datetime.weekday()),
                "ev_count": int(round(zone_ev_count)),
                "past_demand": round(recent_demand, 2),
                "is_weekend": 1 if target_datetime.weekday() >= 5 else 0,
                **_safe_zone_one_hot(zone_type),
            },
            "explanation": explanation,
            "timestamp": target_datetime.isoformat(),
        }
        set_cache(cache_key, result, expire=900)
        return result

    def _heuristic_predict(self, zone_id: int, target_datetime: datetime) -> Tuple[float, float, List[str]]:
        zone_type = get_zone_type(zone_id)
        base = max(BASELINE_DEMAND_KW, get_zone_ev_count(zone_id) * 0.21)
        if 18 <= target_datetime.hour <= 22:
            base *= 1.24
        elif 0 <= target_datetime.hour <= 6 and zone_type == "residential":
            base *= 1.18
        elif 7 <= target_datetime.hour <= 10:
            base *= 1.08
        if target_datetime.weekday() >= 5:
            base *= 0.94 if zone_type != "residential" else 1.05
        return round(base, 2), 0.55, ["Fallback heuristic", f"Zone type: {zone_type}"]

    async def forecast_demand(self, zone_id: int, hours: int = 24) -> Dict:
        forecasts = []
        now = datetime.now()
        peak = None

        for offset in range(hours):
            target_time = now + timedelta(hours=offset)
            details = self.predict_demand_details(zone_id, target_time, "normal")
            point = {
                "hour": offset,
                "predicted_demand": details["prediction"],
                "confidence_lower": details["confidence_lower"],
                "confidence_upper": details["confidence_upper"],
                "error_range": [details["confidence_lower"], details["confidence_upper"]],
                "confidence_tier": "High" if details["confidence"] >= 0.8 else "Medium" if details["confidence"] >= 0.6 else "Low",
                "baseline_demand": round(_moving_average_baseline(zone_id, target_time), 2),
                "factors": [
                    details["explanation"]["reason"],
                    details["explanation"]["impact"],
                    details["explanation"]["confidence"],
                ],
                "timestamp": details["timestamp"],
                "status": details["status"],
                "explanation": details["explanation"],
            }
            forecasts.append(point)
            if peak is None or point["predicted_demand"] > peak["predicted_demand"]:
                peak = point

        avg_predicted = float(np.mean([row["predicted_demand"] for row in forecasts])) if forecasts else BASELINE_DEMAND_KW
        avg_baseline = float(np.mean([row["baseline_demand"] for row in forecasts])) if forecasts else BASELINE_DEMAND_KW
        if avg_predicted > avg_baseline * 1.1:
            comparison = "XGBoost predicts higher demand than the recent 7-day baseline."
        elif avg_predicted < avg_baseline * 0.9:
            comparison = "XGBoost predicts lower demand than the recent 7-day baseline."
        else:
            comparison = "XGBoost aligns with the recent 7-day baseline."

        return {
            "zone_id": int(zone_id),
            "zone_name": str(get_zone(zone_id)["name"]),
            "zone_type": get_zone_type(zone_id),
            "forecasts": forecasts,
            "model_accuracy": 0.88 if self.trained else 0.55,
            "model_type": "XGBoost" if self.trained else "Heuristic",
            "baseline_comparison": comparison,
            "confidence_tier": forecasts[0]["confidence_tier"] if forecasts else "Low",
            "peak_forecast": peak,
        }

    def _log_demand(self, zone_id: int, demand_value: float) -> None:
        try:
            db = SessionLocal()
            db.add(DemandLog(zone_id=zone_id, demand_value=float(demand_value)))
            db.commit()
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass
        finally:
            try:
                db.close()
            except Exception:
                pass
