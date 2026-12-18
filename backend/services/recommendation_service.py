"""Deterministic route recommendation and route risk aggregation service."""

from typing import Any, Dict, List, Optional, Tuple

from services.risk_engine import RISK_ORDER

NO_SAFE_ROUTE_WARNING = (
    "All available routes contain unsafe weather conditions. "
    "No safe route can currently be recommended."
)


def summarize_route_risk(checkpoints: List[Dict[str, Any]], total_distance: float) -> Dict[str, Any]:
    """
    Aggregate checkpoint risk metrics into route-level risk mileages and scores.
    """
    low_miles = 0.0
    moderate_miles = 0.0
    high_miles = 0.0
    severe_miles = 0.0
    no_travel_miles = 0.0
    unavailable_miles = 0.0

    no_travel_count = 0
    unavailable_count = 0
    known_scores: List[float] = []
    highest_risk = "LOW"

    for cp in checkpoints:
        level = cp["risk_level"]
        seg = float(cp.get("segment_miles", 0.0))

        if level == "LOW":
            low_miles += seg
        elif level == "MODERATE":
            moderate_miles += seg
        elif level == "HIGH":
            high_miles += seg
        elif level == "SEVERE":
            severe_miles += seg
        elif level == "NO_TRAVEL":
            no_travel_miles += seg
            no_travel_count += 1
        elif level == "UNAVAILABLE":
            unavailable_miles += seg
            unavailable_count += 1

        if level != "UNAVAILABLE":
            known_scores.append(float(cp.get("risk_score", RISK_ORDER.get(level, 1))))
            if RISK_ORDER.get(level, 0) > RISK_ORDER.get(highest_risk, 0):
                highest_risk = level

    if not known_scores:
        overall_risk = "UNAVAILABLE"
        avg_score = 0.0
    else:
        overall_risk = highest_risk
        avg_score = sum(known_scores) / len(known_scores)

    return {
        "overall_risk": overall_risk,
        "average_risk_score": round(avg_score, 3),
        "low_risk_miles": round(low_miles, 2),
        "moderate_risk_miles": round(moderate_miles, 2),
        "high_risk_miles": round(high_miles, 2),
        "severe_risk_miles": round(severe_miles, 2),
        "no_travel_miles": round(no_travel_miles, 2),
        "unavailable_miles": round(unavailable_miles, 2),
        "no_travel_checkpoints": no_travel_count,
        "unavailable_checkpoints": unavailable_count,
        "total_distance": round(total_distance, 2),
    }


def _route_sort_key(route: Dict[str, Any]) -> Tuple[float, float, float, float, int]:
    """
    Lexicographical priority key:
      1. Fewest total miles classified as SEVERE
      2. Fewest total miles classified as HIGH
      3. Lowest average weather risk
      4. Shortest estimated travel time (minutes)
    """
    return (
        round(float(route["severe_risk_miles"]), 4),
        round(float(route["high_risk_miles"]), 4),
        round(float(route["average_risk_score"]), 4),
        round(float(route["duration"]), 4),
        int(route.get("route_index", 99)),
    )


def recommend_routes(routes: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Apply deterministic lexicographical route recommendation across route options.

    Routes with one or more NO_TRAVEL checkpoints are flagged UNSAFE and excluded
    from recommendation. If all routes contain NO_TRAVEL conditions, no route is
    marked recommended and the standard unsafe warning is returned.
    """
    if not routes:
        return {
            "routes": [],
            "recommended_route_index": None,
            "no_safe_route": True,
            "recommendation_summary": "No routes were available to evaluate.",
            "recommendation_warning": NO_SAFE_ROUTE_WARNING,
        }

    eligible: List[Dict[str, Any]] = []
    for route in routes:
        if int(route.get("no_travel_checkpoints", 0)) > 0:
            route["recommendation_status"] = "UNSAFE"
            route["is_recommended"] = False
            route["recommendation_reason"] = (
                f"Unsafe for travel: {route['no_travel_checkpoints']} checkpoint(s) "
                f"triggered NO TRAVEL conditions ({route['no_travel_miles']:.1f} mi)."
            )
        else:
            eligible.append(route)

    if not eligible:
        return {
            "routes": routes,
            "recommended_route_index": None,
            "no_safe_route": True,
            "recommendation_summary": NO_SAFE_ROUTE_WARNING,
            "recommendation_warning": NO_SAFE_ROUTE_WARNING,
        }

    ranked = sorted(eligible, key=_route_sort_key)
    winner = ranked[0]

    for route in eligible:
        if route is winner:
            route["recommendation_status"] = "RECOMMENDED"
            route["is_recommended"] = True
            route["recommendation_reason"] = _build_winner_reason(winner, routes)
        else:
            route["recommendation_status"] = "ALTERNATIVE"
            route["is_recommended"] = False
            route["recommendation_reason"] = _build_alternative_reason(route, winner)

    warning = ""
    if int(winner.get("unavailable_checkpoints", 0)) > 0:
        warning = (
            f"Note: {winner['unavailable_checkpoints']} checkpoint(s) on the recommended route "
            "fall outside the weather forecast horizon and have unavailable forecast data."
        )

    return {
        "routes": routes,
        "recommended_route_index": winner["route_index"],
        "no_safe_route": False,
        "recommendation_summary": winner["recommendation_reason"],
        "recommendation_warning": warning,
    }


def _build_winner_reason(winner: Dict[str, Any], all_routes: List[Dict[str, Any]]) -> str:
    others = [r for r in all_routes if r is not winner]
    unsafe_count = sum(1 for r in others if r.get("no_travel_checkpoints", 0) > 0)

    parts = [
        f"{winner['route_name']} is recommended as the safest route",
        (
            f"with {winner['severe_risk_miles']:.1f} severe-risk miles, "
            f"{winner['high_risk_miles']:.1f} high-risk miles, "
            f"average risk score {winner['average_risk_score']:.2f}, "
            f"and {round(winner['duration'])} min estimated travel time."
        ),
    ]

    if unsafe_count:
        parts.append(f"({unsafe_count} alternative route(s) excluded due to NO TRAVEL conditions.)")
    else:
        faster_unsafe = [
            r for r in others
            if r["duration"] < winner["duration"]
        ]
        if faster_unsafe:
            fastest = min(faster_unsafe, key=lambda r: r["duration"])
            parts.append(
                f"Prioritized over faster {fastest['route_name']} ({round(fastest['duration'])} min) "
                f"due to lower weather risk ({fastest['severe_risk_miles']:.1f} severe / "
                f"{fastest['high_risk_miles']:.1f} high mi, avg score {fastest['average_risk_score']:.2f})."
            )

    return " ".join(parts)


def _build_alternative_reason(route: Dict[str, Any], winner: Dict[str, Any]) -> str:
    if route["severe_risk_miles"] > winner["severe_risk_miles"]:
        return (
            f"Not recommended: Higher severe-risk exposure "
            f"({route['severe_risk_miles']:.1f} mi vs {winner['severe_risk_miles']:.1f} mi)."
        )
    if route["high_risk_miles"] > winner["high_risk_miles"]:
        return (
            f"Not recommended: Higher high-risk exposure "
            f"({route['high_risk_miles']:.1f} mi vs {winner['high_risk_miles']:.1f} mi)."
        )
    if route["average_risk_score"] > winner["average_risk_score"]:
        return (
            f"Not recommended: Higher average weather risk score "
            f"({route['average_risk_score']:.2f} vs {winner['average_risk_score']:.2f})."
        )
    return (
        f"Alternative route: Comparable weather risk, but longer travel time "
        f"({round(route['duration'])} min vs {round(winner['duration'])} min)."
    )
