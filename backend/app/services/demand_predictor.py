from xgboost import XGBRegressor
import numpy as np
from datetime import datetime, timedelta
from sqlalchemy import extract
from app.database import SessionLocal
from app.models import ChargingSession, Zone, DemandLog
from app.utils.cache import get_cache, set_cache
from typing import Tuple, List, Dict
from collections import defaultdict
import asyncio

class DemandPredictor:
    def __init__(self):
        self.model = None
        self.trained = False
        self.residual_std = 10.0

    def _load_hourly_history(self, zone_id: int, days: int = 60, until: datetime | None = None) -> List[Dict]:
        db = SessionLocal()
        try:
            end_date = until or datetime.now()
            start_date = end_date - timedelta(days=days)

            sessions = db.query(ChargingSession.start_time, ChargingSession.energy_used).join(
                ChargingSession.station
            ).filter(
                ChargingSession.start_time >= start_date,
                ChargingSession.start_time <= end_date,
                ChargingSession.station.has(zone_id=zone_id)
            ).all()

            hourly_map = defaultdict(float)
            for start_time, energy_used in sessions:
                hour = start_time.replace(minute=0, second=0, microsecond=0)
                hourly_map[hour] += float(energy_used or 0)

            return [
                {"timestamp": hour, "demand": demand}
                for hour, demand in sorted(hourly_map.items(), key=lambda item: item[0])
            ]
        finally:
            db.expunge_all()
            db.close()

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
        return True

    def predict_demand(self, zone_id: int, target_datetime: datetime) -> Tuple[float, float, List[str]]:
        """Predict demand with confidence and factors"""
        cache_key = f"demand_{zone_id}_{target_datetime.isoformat()}"
        cached = get_cache(cache_key)
        if cached:
            return cached['demand'], cached['confidence'], cached['factors']

        # Try to train model if not trained
        if not self.trained:
            self.train_model(zone_id)

        if self.trained:
            history = self._load_hourly_history(zone_id, days=30, until=target_datetime)
            if len(history) >= 3:
                feature_row = np.asarray([self._future_feature_vector(history, target_datetime)], dtype=float)
                prediction = max(0.0, float(self.model.predict(feature_row)[0]))
                confidence = max(0.55, min(0.95, 1.0 - (self.residual_std / max(prediction, 1.0))))
                factors = [
                    "xgboost forecast",
                    f"hour={target_datetime.hour}",
                    "evening peak pattern" if 18 <= target_datetime.hour <= 22 else "off-peak pattern",
                    "historical load history",
                ]
            else:
                prediction = 30.0
                confidence = 0.55
                factors = ["insufficient recent history", "fallback baseline"]
        else:
            # Heuristic fallback
            base_demand = 30
            hour_factor = 1 + 0.5 * (1 if 18 <= target_datetime.hour <= 22 else 0)  # evening peak
            weekday_factor = 1.2 if target_datetime.weekday() < 5 else 0.8
            prediction = base_demand * hour_factor * weekday_factor
            confidence = 0.5
            factors = ["heuristic estimation", "evening peak" if hour_factor > 1 else "off-peak"]

        result = {
            'demand': float(prediction),
            'confidence': confidence,
            'factors': factors
        }
        set_cache(cache_key, result, 1800)  # Cache for 30 min

        # Log the prediction when an event loop is available; otherwise execute synchronously.
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._log_demand(zone_id, prediction))
        except RuntimeError:
            try:
                asyncio.run(self._log_demand(zone_id, prediction))
            except Exception:
                pass

        return prediction, confidence, factors

    async def forecast_demand(self, zone_id: int, hours: int = 24) -> Dict:
        """Generate hourly forecast with confidence intervals"""
        forecasts = []
        base_time = datetime.now()

        for h in range(hours):
            target_time = base_time + timedelta(hours=h)

            # Get prediction
            demand, confidence, factors = self.predict_demand(zone_id, target_time)

            # Calculate confidence interval (simplified)
            std_dev = demand * (1 - confidence) * 0.5
            confidence_lower = max(0, demand - 1.96 * std_dev)
            confidence_upper = demand + 1.96 * std_dev

            # Calculate moving average baseline
            baseline = self._calculate_moving_average_baseline(zone_id, target_time)

            if confidence > 0.8:
                tier = "High"
            elif confidence >= 0.6:
                tier = "Medium"
            else:
                tier = "Low"

            forecasts.append({
                'hour': h,
                'predicted_demand': demand,
                'confidence_lower': confidence_lower,
                'confidence_upper': confidence_upper,
                'error_range': [demand * 0.9, demand * 1.1],
                'confidence_tier': tier,
                'baseline_demand': baseline
            })

        # Calculate model accuracy (simplified)
        model_accuracy = confidence if self.trained else 0.5

        # Compare with baseline
        avg_predicted = np.mean([f['predicted_demand'] for f in forecasts])
        avg_baseline = np.mean([f['baseline_demand'] for f in forecasts])

        if avg_predicted > avg_baseline * 1.1:
            comparison = "Model predicts higher demand than baseline"
        elif avg_predicted < avg_baseline * 0.9:
            comparison = "Model predicts lower demand than baseline"
        else:
            comparison = "Model aligns with baseline"

        # Convert numpy types to native Python types for JSON serialization
        def _to_native(x):
            try:
                return float(x)
            except:
                return x

        for f in forecasts:
            f['predicted_demand'] = _to_native(f['predicted_demand'])
            f['confidence_lower'] = _to_native(f['confidence_lower'])
            f['confidence_upper'] = _to_native(f['confidence_upper'])
            f['baseline_demand'] = _to_native(f['baseline_demand'])
            f['error_range'] = [_to_native(f['error_range'][0]), _to_native(f['error_range'][1])]

        return {
            'zone_id': int(zone_id),
            'forecasts': forecasts,
            'model_accuracy': float(model_accuracy),
            'baseline_comparison': comparison
        }

    def _calculate_moving_average_baseline(self, zone_id: int, target_time: datetime) -> float:
        """Calculate 7-day moving average baseline"""
        db = SessionLocal()
        try:
            # Get data from same hour over last 7 days
            start_date = target_time - timedelta(days=7)
            end_date = target_time

            logs = db.query(DemandLog).filter(
                DemandLog.zone_id == zone_id,
                DemandLog.timestamp >= start_date,
                DemandLog.timestamp <= end_date,
                extract("hour", DemandLog.timestamp) == target_time.hour
            ).all()

            if logs:
                return np.mean([log.demand_value for log in logs])
            else:
                # Fallback to heuristic
                return 30 * (1.5 if 18 <= target_time.hour <= 22 else 1.0)

        finally:
            db.expunge_all()
            db.close()

    async def _log_demand(self, zone_id: int, demand_value: float):
        """Log demand value to database"""
        try:
            db = SessionLocal()
            log_entry = DemandLog(
                zone_id=zone_id,
                demand_value=demand_value
            )
            db.add(log_entry)
            db.commit()
        except Exception as e:
            print(f"Error logging demand: {e}")
        finally:
            db.expunge_all()
            db.close()