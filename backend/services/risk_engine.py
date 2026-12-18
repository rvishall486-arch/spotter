"""Weather and truck-load risk calculation engine."""

from dataclasses import dataclass
from typing import Optional

RISK_ORDER = {
    "LOW": 1,
    "MODERATE": 2,
    "HIGH": 3,
    "SEVERE": 4,
    "NO_TRAVEL": 5,
    "UNAVAILABLE": 0,
}

RISK_LABELS = {
    "LOW": "Low",
    "MODERATE": "Moderate",
    "HIGH": "High",
    "SEVERE": "Severe",
    "NO_TRAVEL": "No Travel",
    "UNAVAILABLE": "Forecast Unavailable",
}


@dataclass(frozen=True)
class RiskAssessment:
    risk_level: str
    risk_score: float
    explanation: str
    wind_risk: str
    rain_risk: str
    snow_risk: str
    load_rule_applied: Optional[str] = None


def classify_wind_risk(wind_mph: float) -> str:
    """Classify wind speed (mph) according to exact threshold rules."""
    if wind_mph >= 55.0:
        return "NO_TRAVEL"
    if wind_mph >= 45.0:
        return "SEVERE"
    if wind_mph >= 35.0:
        return "HIGH"
    if wind_mph >= 25.0:
        return "MODERATE"
    return "LOW"


def classify_rain_risk(rain_in_hr: float) -> str:
    """Classify rainfall intensity (inches/hour) according to exact threshold rules."""
    if rain_in_hr > 1.00:
        return "NO_TRAVEL"
    if rain_in_hr >= 0.50:
        return "SEVERE"
    if rain_in_hr >= 0.25:
        return "HIGH"
    if rain_in_hr >= 0.10:
        return "MODERATE"
    return "LOW"


def classify_snow_risk(snow_in_hr: float) -> str:
    """Classify snowfall intensity (inches/hour) according to exact threshold rules."""
    if snow_in_hr > 3.0:
        return "NO_TRAVEL"
    if snow_in_hr >= 2.0:
        return "SEVERE"
    if snow_in_hr >= 1.0:
        return "HIGH"
    if snow_in_hr >= 0.5:
        return "MODERATE"
    return "LOW"


def evaluate_checkpoint_risk(
    wind_speed: Optional[float],
    rain_intensity: Optional[float],
    snow_intensity: Optional[float],
    load_weight: int,
    forecast_available: bool = True,
    forecast_note: str = "",
) -> RiskAssessment:
    """
    Evaluate combined weather + truck load risk at a checkpoint.

    Base risk is the maximum of wind, rain, and snow risk classifications.
    Load-specific rules are applied afterward and may escalate risk:
      - Rule 1: wind >= 55 mph -> NO_TRAVEL for every load.
      - Rule 2: 45 <= wind < 55 mph and load_weight > 30,000 lb -> NO_TRAVEL.
      - Rule 3: 35 <= wind < 45 mph and load_weight > 40,000 lb -> SEVERE.
    """
    if not forecast_available or wind_speed is None or rain_intensity is None or snow_intensity is None:
        note = forecast_note or "Weather forecast provider could not supply data for the estimated arrival time."
        return RiskAssessment(
            risk_level="UNAVAILABLE",
            risk_score=0.0,
            explanation=f"Forecast unavailable: {note}",
            wind_risk="UNAVAILABLE",
            rain_risk="UNAVAILABLE",
            snow_risk="UNAVAILABLE",
            load_rule_applied=None,
        )

    wind_val = max(0.0, float(wind_speed))
    rain_val = max(0.0, float(rain_intensity))
    snow_val = max(0.0, float(snow_intensity))
    weight = int(load_weight)

    wind_risk = classify_wind_risk(wind_val)
    rain_risk = classify_rain_risk(rain_val)
    snow_risk = classify_snow_risk(snow_val)

    base_risk = max((wind_risk, rain_risk, snow_risk), key=lambda level: RISK_ORDER[level])
    final_risk = base_risk
    load_rule_applied: Optional[str] = None
    load_reason: Optional[str] = None

    # Load-specific rules evaluated after base weather risk
    if wind_val >= 55.0:
        final_risk = "NO_TRAVEL"
        load_rule_applied = "RULE_1_WIND_55_PLUS"
        load_reason = (
            f"No travel: Wind speed is {wind_val:.1f} mph (>= 55 mph threshold applies to all loads)."
        )
    elif 45.0 <= wind_val < 55.0 and weight > 30000:
        if RISK_ORDER["NO_TRAVEL"] > RISK_ORDER[final_risk]:
            final_risk = "NO_TRAVEL"
        load_rule_applied = "RULE_2_WIND_45_54_HEAVY_LOAD"
        load_reason = (
            f"No travel: Wind speed is {wind_val:.1f} mph and truck load is {weight:,} lb "
            f"(exceeds 30,000 lb limit for 45-54 mph winds)."
        )
    elif 35.0 <= wind_val < 45.0 and weight > 40000:
        if RISK_ORDER["SEVERE"] > RISK_ORDER[final_risk]:
            final_risk = "SEVERE"
        load_rule_applied = "RULE_3_WIND_35_44_HEAVY_LOAD"
        load_reason = (
            f"Severe risk: Wind speed is {wind_val:.1f} mph and truck load is {weight:,} lb "
            f"(exceeds 40,000 lb threshold for 35-44 mph winds)."
        )

    explanation = _build_explanation(
        final_risk=final_risk,
        wind_val=wind_val,
        rain_val=rain_val,
        snow_val=snow_val,
        wind_risk=wind_risk,
        rain_risk=rain_risk,
        snow_risk=snow_risk,
        weight=weight,
        load_reason=load_reason,
    )

    return RiskAssessment(
        risk_level=final_risk,
        risk_score=float(RISK_ORDER[final_risk]),
        explanation=explanation,
        wind_risk=wind_risk,
        rain_risk=rain_risk,
        snow_risk=snow_risk,
        load_rule_applied=load_rule_applied,
    )


def _build_explanation(
    *,
    final_risk: str,
    wind_val: float,
    rain_val: float,
    snow_val: float,
    wind_risk: str,
    rain_risk: str,
    snow_risk: str,
    weight: int,
    load_reason: Optional[str],
) -> str:
    drivers = []
    if RISK_ORDER[wind_risk] == RISK_ORDER[final_risk] or wind_risk != "LOW":
        drivers.append(f"wind {wind_val:.1f} mph ({RISK_LABELS[wind_risk]})")
    if RISK_ORDER[rain_risk] == RISK_ORDER[final_risk] or rain_risk != "LOW":
        drivers.append(f"rain {rain_val:.2f} in/hr ({RISK_LABELS[rain_risk]})")
    if RISK_ORDER[snow_risk] == RISK_ORDER[final_risk] or snow_risk != "LOW":
        drivers.append(f"snow {snow_val:.2f} in/hr ({RISK_LABELS[snow_risk]})")

    if load_reason:
        other_severe = [
            name
            for name, lvl in (("rainfall", rain_risk), ("snowfall", snow_risk))
            if RISK_ORDER[lvl] >= RISK_ORDER[final_risk]
        ]
        if other_severe and final_risk == "NO_TRAVEL" and "Severe risk:" in load_reason:
            return (
                f"No travel: Combined hazard with {', '.join(other_severe)} "
                f"(rain {rain_val:.2f} in/hr, snow {snow_val:.2f} in/hr) and "
                f"wind {wind_val:.1f} mph with {weight:,} lb load."
            )
        if not other_severe:
            return load_reason
        return f"{load_reason} Additional conditions: {', '.join(drivers)}."

    label = RISK_LABELS[final_risk]
    if final_risk == "LOW":
        return (
            f"Low risk: Wind is {wind_val:.1f} mph, rain is {rain_val:.2f} in/hr, "
            f"and snow is {snow_val:.2f} in/hr for {weight:,} lb load."
        )

    return f"{label} risk: Driven by {', '.join(drivers)} with truck load {weight:,} lb."
