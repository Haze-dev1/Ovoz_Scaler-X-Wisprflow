import unittest

from backend.routing import RedSymptom, RoutingResult, evaluate_routing


class RoutingTests(unittest.TestCase):
    def test_confirmed_bp_boundary_matrix(self):
        for bp, severity in (
            ((159, 99), "normal"),
            ((160, 80), "warning"),
            ((120, 100), "warning"),
            ((179, 119), "warning"),
            ((180, 80), "red"),
            ((120, 120), "red"),
            ((190, 110), "red"),
        ):
            with self.subTest(bp=bp):
                reasons = () if severity == "normal" else (f"bp_{severity}",)
                self.assertEqual(
                    evaluate_routing(confirmed_bp=bp, completed=True),
                    RoutingResult(severity, reasons),
                )

    def test_confirmed_glucose_boundary_matrix(self):
        for glucose, severity in (
            (69, "red"), (70, "normal"), (249, "normal"),
            (250, "warning"), (400, "warning"), (401, "red"),
        ):
            with self.subTest(glucose=glucose):
                reasons = () if severity == "normal" else (f"glucose_{severity}",)
                self.assertEqual(
                    evaluate_routing(confirmed_glucose_mg_dl=glucose, completed=True),
                    RoutingResult(severity, reasons),
                )

    def test_each_explicit_red_symptom_is_actionable_without_readings_or_completion(self):
        for symptom, reason in (
            (RedSymptom.CHEST_PAIN, "chest_pain"),
            (RedSymptom.BREATHLESSNESS, "breathlessness"),
            (RedSymptom.FAINTING, "fainting"),
            (RedSymptom.STROKE_SIGNS, "stroke_signs"),
        ):
            with self.subTest(symptom=symptom):
                self.assertEqual(
                    evaluate_routing(reported_red_symptoms=(symptom,)),
                    RoutingResult("red", (reason,)),
                )

    def test_red_outranks_warnings_without_discarding_other_reasons(self):
        symptoms = (RedSymptom.CHEST_PAIN, RedSymptom.FAINTING, RedSymptom.FAINTING)
        for reports in (symptoms, tuple(reversed(symptoms))):
            with self.subTest(reports=reports):
                self.assertEqual(
                    evaluate_routing(
                        confirmed_bp=(179, 119),
                        confirmed_glucose_mg_dl=401,
                        reported_red_symptoms=reports,
                        missed_dose=True,
                        side_effect=True,
                        unclear_required_answer=True,
                        missing_reading_streak=2,
                    ),
                    RoutingResult("red", (
                        "chest_pain", "fainting", "glucose_red", "bp_warning",
                        "missed_dose", "side_effect", "unclear_required_answer",
                        "missing_readings",
                    )),
                )

    def test_each_non_reading_warning_can_route_by_itself(self):
        for inputs, reason in (
            ({"missed_dose": True}, "missed_dose"),
            ({"side_effect": True}, "side_effect"),
            ({"unclear_required_answer": True}, "unclear_required_answer"),
            ({"missing_reading_streak": 2}, "missing_readings"),
            ({"missing_reading_streak": 3}, "missing_readings"),
        ):
            with self.subTest(inputs=inputs):
                self.assertEqual(
                    evaluate_routing(**inputs), RoutingResult("warning", (reason,)),
                )

    def test_missing_confirmed_numbers_do_not_trigger_numeric_rules(self):
        # Candidates are excluded by the caller, not passed as confirmed facts.
        self.assertEqual(
            evaluate_routing(completed=True, missing_reading_streak=1),
            RoutingResult("normal", ()),
        )
        self.assertEqual(
            evaluate_routing(completed=True, unclear_required_answer=True),
            RoutingResult("warning", ("unclear_required_answer",)),
        )

    def test_partial_without_reasons_is_not_normal(self):
        self.assertEqual(
            evaluate_routing(confirmed_bp=(120, 80)), RoutingResult("incomplete", ()),
        )
