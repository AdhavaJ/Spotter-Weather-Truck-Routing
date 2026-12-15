"""
Weather risk classification for a single checkpoint.

Implements the risk table and load-escalation rules supplied in the
assignment brief, exactly as stated (including which boundary is
inclusive vs. exclusive per condition, per the brief's own notation:
wind's "No Travel" tier is written as ">=55 mph" while rain/snow's top
tier is written as a strict "> x" above the Severe band).

RiskLevel is an ordered scale so routes/checkpoints can be compared and
aggregated (max(), sorting, averaging) with plain integers.
"""
from dataclasses import dataclass, field
from enum import IntEnum


class RiskLevel(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        return {
            RiskLevel.LOW: "Low",
            RiskLevel.MODERATE: "Moderate",
            RiskLevel.HIGH: "High",
            RiskLevel.SEVERE: "Severe",
            RiskLevel.NO_TRAVEL: "No Travel",
        }[self]


@dataclass
class RiskAssessment:
    level: RiskLevel
    wind_level: RiskLevel
    rain_level: RiskLevel
    snow_level: RiskLevel
    reasons: list = field(default_factory=list)

    def to_dict(self):
        return {
            "risk_level": self.level.name.lower(),
            "risk_label": self.level.label,
            "risk_rank": int(self.level),
            "wind_risk": self.wind_level.label,
            "rain_risk": self.rain_level.label,
            "snow_risk": self.snow_level.label,
            "reasons": self.reasons,
        }


def _classify_wind(wind_mph: float) -> RiskLevel:
    if wind_mph >= 55:
        return RiskLevel.NO_TRAVEL
    if wind_mph >= 45:
        return RiskLevel.SEVERE
    if wind_mph >= 35:
        return RiskLevel.HIGH
    if wind_mph >= 25:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def _classify_rain(rain_in_hr: float) -> RiskLevel:
    if rain_in_hr > 1.00:
        return RiskLevel.NO_TRAVEL
    if rain_in_hr >= 0.50:
        return RiskLevel.SEVERE
    if rain_in_hr >= 0.25:
        return RiskLevel.HIGH
    if rain_in_hr >= 0.10:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def _classify_snow(snow_in_hr: float) -> RiskLevel:
    if snow_in_hr > 3.0:
        return RiskLevel.NO_TRAVEL
    if snow_in_hr >= 2.0:
        return RiskLevel.SEVERE
    if snow_in_hr >= 1.0:
        return RiskLevel.HIGH
    if snow_in_hr >= 0.5:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def classify_weather_only(wind_mph: float, rain_in_hr: float, snow_in_hr: float) -> RiskLevel:
    """Worst-of-three condition level, with no load-weight escalation. Used for the
    corridor heatmap, which shows ambient weather risk rather than a specific truck's risk."""
    return max(_classify_wind(wind_mph), _classify_rain(rain_in_hr), _classify_snow(snow_in_hr))


def assess_checkpoint_risk(wind_mph: float, rain_in_hr: float, snow_in_hr: float, load_weight_lb: float) -> RiskAssessment:
    """
    Combine the three weather-condition tables (worst condition wins),
    then apply the load-escalation rules on top.
    """
    wind_level = _classify_wind(wind_mph)
    rain_level = _classify_rain(rain_in_hr)
    snow_level = _classify_snow(snow_in_hr)

    level = max(wind_level, rain_level, snow_level)
    reasons = []

    if wind_level == max(wind_level, rain_level, snow_level) and wind_level >= RiskLevel.HIGH:
        reasons.append(f"Wind {wind_mph:.0f} mph -> {wind_level.label}")
    if rain_level >= RiskLevel.HIGH:
        reasons.append(f"Rain {rain_in_hr:.2f} in/hr -> {rain_level.label}")
    if snow_level >= RiskLevel.HIGH:
        reasons.append(f"Snow {snow_in_hr:.2f} in/hr -> {snow_level.label}")

    # --- Load-weight escalation rules (override/escalate on top of the
    # base weather classification) ---
    if wind_mph >= 55:
        level = RiskLevel.NO_TRAVEL
    elif 45 <= wind_mph <= 54 and load_weight_lb > 30000:
        if level < RiskLevel.NO_TRAVEL:
            level = RiskLevel.NO_TRAVEL
            reasons.append(
                f"Load {load_weight_lb:,.0f} lb > 30,000 lb at {wind_mph:.0f} mph wind -> escalated to No Travel"
            )
    elif 35 <= wind_mph <= 44 and load_weight_lb > 40000:
        if level < RiskLevel.SEVERE:
            level = RiskLevel.SEVERE
            reasons.append(
                f"Load {load_weight_lb:,.0f} lb > 40,000 lb at {wind_mph:.0f} mph wind -> escalated to Severe"
            )

    if not reasons:
        reasons.append("Conditions within low-risk thresholds")

    return RiskAssessment(level=level, wind_level=wind_level, rain_level=rain_level, snow_level=snow_level, reasons=reasons)
