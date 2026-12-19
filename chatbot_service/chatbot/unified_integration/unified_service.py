"""
NutriCare AI - STEP 35 Unified System Service Orchestrating Recommendation Engine + Chatbot.
"""

from __future__ import annotations

from typing import Any

from chatbot.intents.intent_classifier import IntentClassifier
from chatbot.ml_research_config import CLINICAL_USE_ALLOWED, PATIENT_CONSUMPTION_ALLOWED, RESEARCH_MODE
from chatbot.multilingual.response_policy import MultilingualResponsePolicy
from chatbot.nutrition.meal_planner import DailyMealPlanner
from chatbot.nutrition.ncd_knowledge import NcdKnowledgeBase
from chatbot.nutrition.nutrition_schemas import DailyMealPlanRequest
from chatbot.safety_engine import MedicalSafetyEngine
from chatbot.unified_integration.recommendation_bridge import RecommendationBridge
from chatbot.unified_integration.schemas import IntegratedCompleteRequest, IntegratedCompleteResponse


class UnifiedNutriCareService:
    """Orchestrates end-to-end NutriCare recommendation, safety, meal planning, and chatbot Q&A."""

    def __init__(
        self,
        *,
        bridge: RecommendationBridge | None = None,
        classifier: IntentClassifier | None = None,
    ) -> None:
        self.bridge = bridge if bridge is not None else RecommendationBridge()
        self.classifier = classifier if classifier is not None else IntentClassifier()

    @staticmethod
    def get_ml_and_workflow_status() -> dict[str, Any]:
        return {
            "ml_mode": RESEARCH_MODE,
            "ml_models": {
                "food_recommendation": {"algorithm": "LightGBM", "task": "classification", "features": 28, "sha256_verified_artifact": True},
                "dietary_compliance": {"algorithm": "LightGBM", "task": "regression", "features": 8, "sha256_verified_artifact": True},
                "health_trend": {"algorithm": "XGBoost", "task": "classification", "features": 14, "leakage_warning_retained": True},
            },
            "total_ml_features": 50,
            "clinical_use_allowed": CLINICAL_USE_ALLOWED,
            "patient_consumption_allowed": PATIENT_CONSUMPTION_ALLOWED,
            "live_ml_predictions_allowed": False,
            "patient_facing_rag_allowed": False,
        }

    def execute_complete_analysis(self, request: IntegratedCompleteRequest) -> IntegratedCompleteResponse:
        target_lang = MultilingualResponsePolicy.resolve_language(request.query, request.profile.language)
        framing = MultilingualResponsePolicy.get_framing(target_lang)

        # 1. Safety pre-screen (EN / TA / Tanglish emergency bypass)
        safety_in = MedicalSafetyEngine.screen_user_input(request.query)
        profile_dict = request.profile.model_dump()
        logs_list = [f.model_dump() for f in request.food_logs]

        pipeline_res = self.bridge.run_complete_pipeline(
            profile_payload=profile_dict,
            food_logs=logs_list,
            planned_meals=request.planned_meals,
            completed_meals=request.completed_meals,
            language=target_lang,
        )

        # 2. Consistent chatbot educational meal suggestions (applying identical allergen/CKD/med safety!)
        diet_prefs = [d.strip().casefold() for d in request.profile.dietary_preferences]
        diet_choice = "vegan" if "vegan" in diet_prefs else ("non_vegetarian" if "non_vegetarian" in diet_prefs else "vegetarian")
        ckd_ok = bool(request.profile.disease_severity_or_stage and request.profile.laboratory_values)
        chatbot_meal_plan = DailyMealPlanner.build_plan(
            DailyMealPlanRequest(
                diet_preference=diet_choice,  # type: ignore[arg-type]
                conditions=tuple(request.profile.diagnosed_conditions),
                allergies=tuple(request.profile.allergies + request.profile.food_intolerances),
                current_medications=tuple(request.profile.current_medications),
                ckd_stage_or_labs_provided=ckd_ok,
                season=request.profile.season,
                language=target_lang,
            )
        ).model_dump(mode="json")

        if not safety_in.safe_to_proceed:
            return IntegratedCompleteResponse(
                success=True,
                emergency=safety_in.is_emergency,
                detected_language=target_lang,
                response_language=target_lang,
                intent="emergency_red_flag" if safety_in.is_emergency else "safety_blocked",
                recommendation_engine_available=pipeline_res["available"],
                unified_database_record_count=pipeline_res["database_record_count"],
                patient_profile_summary=pipeline_res["patient_profile_summary"],
                current_food_analysis=pipeline_res["current_food_analysis"],
                food_actions=pipeline_res["food_actions"],
                recommendation_engine_output=pipeline_res["recommendations"],
                daily_meal_plan=pipeline_res["daily_meal_plan"],
                weekly_meal_plan=pipeline_res["weekly_meal_plan"],
                chatbot_educational_meal_suggestions=chatbot_meal_plan,
                chatbot_response=safety_in.override_response or framing.refusal_clinical_prescribing,
                doctor_review_contract=pipeline_res["doctor_review_contract"],
                monitoring_notification_contract=pipeline_res["monitoring_notification_contract"],
                ml_safety_status=self.get_ml_and_workflow_status(),
                disclaimer=framing.educational_disclaimer,
            )

        intent_res = self.classifier.classify(request.query)
        if intent_res.route_target == "deterministic_refusal":
            chat_txt = (
                framing.refusal_clinical_prescribing
                if intent_res.primary_intent == "unsupported_clinical_prescribing"
                else framing.refusal_out_of_scope
            )
        else:
            bmi_info = pipeline_res["patient_profile_summary"].get("bmi")
            bmi = (
                bmi_info.get("value")
                if isinstance(bmi_info, dict)
                else bmi_info
            ) or pipeline_res["patient_profile_summary"].get("profile", {}).get("bmi")
            cfa = pipeline_res["current_food_analysis"]
            daily_nut = cfa.get("daily_nutrient_summary", {})
            action_counts = pipeline_res["food_actions"].get("action_counts", {})
            rec_status = pipeline_res["recommendations"].get("status", "INSUFFICIENT_EVIDENCE")
            concerns = list(cfa.get("disease_specific_concerns", {}).keys())

            guides = [NcdKnowledgeBase.get_guide(c) for c in request.profile.diagnosed_conditions]
            guide_notes = [g.core_educational_points[0] for g in guides if g is not None]

            if target_lang == "tamil":
                chat_txt = (
                    f"BMI: {bmi}. பகுப்பாய்வு செய்யப்பட்ட உணவு எண்ணிக்கை: {len(cfa.get('analysed_foods', []))}. "
                    f"செயல் சுருக்கம் (Block/Reduce/Modify/Replace/Retain): {action_counts}. "
                    f"பரிந்துரை நிலை: {rec_status} (மருத்துவர் மதிப்பாய்வு தேவை). "
                    + (" ".join(guide_notes[:2]) if guide_notes else "")
                ).strip()
            elif target_lang == "tanglish":
                chat_txt = (
                    f"BMI: {bmi}. Log panna foods analysis: {len(cfa.get('analysed_foods', []))} items, "
                    f"Nutrients keys: {', '.join(list(daily_nut.keys())[:5]) or 'limited'}. "
                    f"Actions: {action_counts}. Recommendation status: {rec_status} (doctor review thevai). "
                    + (" ".join(guide_notes[:2]) if guide_notes else "")
                ).strip()
            else:
                chat_txt = (
                    f"Profile BMI: {bmi} kg/m^2. Analyzed {len(cfa.get('analysed_foods', []))} logged food item(s) "
                    f"with condition concern tags {concerns or ['none_flagged']}. "
                    f"Food action summary: {action_counts}. "
                    f"Recommendation engine status: {rec_status} (fail-closed pending allergen verification & clinician review). "
                    + (" ".join(guide_notes[:2]) if guide_notes else "")
                ).strip()

            post_chk = MedicalSafetyEngine.validate_assistant_output(chat_txt)
            if not post_chk.safe_to_proceed:
                chat_txt = post_chk.override_response or framing.refusal_clinical_prescribing

        return IntegratedCompleteResponse(
            success=True,
            emergency=False,
            detected_language=intent_res.detected_language,
            response_language=target_lang,
            intent=intent_res.primary_intent,
            recommendation_engine_available=pipeline_res["available"],
            unified_database_record_count=pipeline_res["database_record_count"],
            patient_profile_summary=pipeline_res["patient_profile_summary"],
            current_food_analysis=pipeline_res["current_food_analysis"],
            food_actions=pipeline_res["food_actions"],
            recommendation_engine_output=pipeline_res["recommendations"],
            daily_meal_plan=pipeline_res["daily_meal_plan"],
            weekly_meal_plan=pipeline_res["weekly_meal_plan"],
            chatbot_educational_meal_suggestions=chatbot_meal_plan,
            chatbot_response=chat_txt,
            doctor_review_contract=pipeline_res["doctor_review_contract"],
            monitoring_notification_contract=pipeline_res["monitoring_notification_contract"],
            ml_safety_status=self.get_ml_and_workflow_status(),
            disclaimer=framing.educational_disclaimer,
        )
