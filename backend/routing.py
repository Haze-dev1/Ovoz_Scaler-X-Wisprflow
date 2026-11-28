"""Deterministic routing policy for synthetic check-ins only."""

from collections.abc import Collection
from enum import StrEnum
from typing import Literal, NamedTuple


class RedSymptom(StrEnum):
    CHEST_PAIN = "chest_pain"
    BREATHLESSNESS = "breathlessness"
    FAINTING = "fainting"
    STROKE_SIGNS = "stroke_signs"


class RoutingResult(NamedTuple):
    severity: Literal["red", "warning", "normal", "incomplete"]
    reasons: tuple[str, ...]


def evaluate_routing(
    *,
    confirmed_bp: tuple[int, int] | None = None,
    confirmed_glucose_mg_dl: int | float | None = None,
    reported_red_symptoms: Collection[RedSymptom] = (),
    missed_dose: bool = False,
    side_effect: bool = False,
    unclear_required_answer: bool = False,
    missing_reading_streak: int = 0,
    completed: bool = False,
) -> RoutingResult:
    """Evaluate validated facts; the streak counts consecutive patient-local dates."""
    red = [symptom.value for symptom in RedSymptom if symptom in reported_red_symptoms]
    warnings = []

    if confirmed_bp is not None:
        systolic, diastolic = confirmed_bp
        if systolic >= 180 or diastolic >= 120:
            red.append("bp_red")
        elif systolic >= 160 or diastolic >= 100:
            warnings.append("bp_warning")

    if confirmed_glucose_mg_dl is not None:
        if confirmed_glucose_mg_dl < 70 or confirmed_glucose_mg_dl > 400:
            red.append("glucose_red")
        elif confirmed_glucose_mg_dl >= 250:
            warnings.append("glucose_warning")

    if missed_dose:
        warnings.append("missed_dose")
    if side_effect:
        warnings.append("side_effect")
    if unclear_required_answer:
        warnings.append("unclear_required_answer")
    if missing_reading_streak >= 2:
        warnings.append("missing_readings")

    if red:
        return RoutingResult("red", (*red, *warnings))
    if warnings:
        return RoutingResult("warning", tuple(warnings))
    return RoutingResult("normal" if completed else "incomplete", ())
