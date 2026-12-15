"""Risk thresholds and load-based escalation for truck weather conditions."""
RANKS = {"low": 0, "moderate": 1, "high": 2, "severe": 3, "no_travel": 4}
LABELS = {"low": "Low", "moderate": "Moderate", "high": "High", "severe": "Severe", "no_travel": "No Travel"}

def classify(value, thresholds):
    # First boundary is exclusive (the requirement uses <); subsequent band ends are inclusive.
    for index, upper in enumerate(thresholds):
        if value < upper if index == 0 else value <= upper:
            return ("low", "moderate", "high", "severe")[index]
    return "no_travel"

def classify_weather(wind_mph, rain_in_hr, snow_in_hr, load_weight_lb=0):
    wind_speed = max(0, wind_mph)
    wind = ("low" if wind_speed < 25 else "moderate" if wind_speed < 35 else
            "high" if wind_speed < 45 else "severe" if wind_speed < 55 else "no_travel")
    rain = classify(max(0, rain_in_hr), [.10, .25, .50, 1.00])
    snow = classify(max(0, snow_in_hr), [.5, 1.0, 2.0, 3.0])
    risk = max((wind, rain, snow), key=lambda x: RANKS[x])
    reasons = []
    if wind == "no_travel": reasons.append("Wind is at least 55 mph")
    if wind == "severe" and load_weight_lb > 30000:
        risk = "no_travel"; reasons.append("Wind 45–54 mph with load over 30,000 lb")
    elif wind == "high" and load_weight_lb > 40000:
        risk = max((risk, "severe"), key=lambda x: RANKS[x]); reasons.append("Wind 35–44 mph with load over 40,000 lb")
    if rain == "no_travel": reasons.append("Rain exceeds 1.00 in/hr")
    if snow == "no_travel": reasons.append("Snow exceeds 3.00 in/hr")
    if not reasons: reasons.append("Conditions within listed weather thresholds")
    return {"risk_level": risk, "risk_label": LABELS[risk], "risk_rank": RANKS[risk],
            "wind_risk": LABELS[wind], "rain_risk": LABELS[rain], "snow_risk": LABELS[snow], "reasons": reasons}
