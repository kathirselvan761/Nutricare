"""
NutriCare AI - STEP 20 Authenticated Session History & Conversational Chat Routes.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from chatbot.gemini_service import GeminiService
from chatbot.intents.intent_classifier import IntentClassifier
from chatbot.multilingual.response_policy import MultilingualResponsePolicy
from chatbot.nutrition.meal_planner import DailyMealPlanner
from chatbot.nutrition.ncd_knowledge import NcdKnowledgeBase
from chatbot.nutrition.nutrition_schemas import DailyMealPlanRequest
from chatbot.safety_engine import MedicalSafetyEngine
from chatbot.security.auth import AuthenticatedPrincipal, get_current_principal
from chatbot.sessions.session_schemas import (
    ChatMessageAppendRequest,
    ChatMessageTurnResult,
    ChatSessionCreate,
    ChatSessionDetail,
    ChatSessionInfo,
)
from chatbot.sessions.session_store import SessionNotFoundOrForbiddenError, SqliteChatSessionStore


router = APIRouter(
    prefix="/sessions",
    tags=["Chatbot Sessions & History"],
)

_default_store: SqliteChatSessionStore | None = None
_default_classifier = IntentClassifier()


def get_session_store() -> SqliteChatSessionStore:
    global _default_store
    if _default_store is None:
        _default_store = SqliteChatSessionStore()
    return _default_store


def get_session_gemini() -> Any:
    return GeminiService()


_TOPIC_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ckd", ("ckd", "kidney", "renal", "சிறுநீரக")),
    ("masld", ("masld", "nafld", "fatty liver", "liver fat", "கல்லீரல்")),
    ("diabetes", ("diabetes", "prediabetes", "hba1c", "blood sugar", "glucose", "sarkkarai", "sakkarai", "sugar", "சர்க்கரை", "நீரிழிவு")),
    ("hypertension", ("hypertension", "blood pressure", "high bp", "bp ", " bp", "systolic", "iratha azhutham", "rattha azhutham", "இரத்த அழுத்தம்")),
    ("dietary_fiber", ("dietary fiber", "dietary fibre", "fiber", "fibre", "நார்ச்சத்து", "nar chathu", "narchathu")),
    ("cholesterol", ("cholesterol", "ldl", "hdl", "triglycerides", "koluppu", "கொழுப்பு")),
    ("anemia", ("anemia", "anaemia", "hemoglobin", "இரத்த சோகை")),
    ("thyroid", ("thyroid", "hypothyroid", "hyperthyroid", "தைராய்டு")),
    ("pcos", ("pcos", "pcod")),
    ("obesity", ("obesity", "overweight", "bmi", "உடல் எடை")),
)

_LOCALIZED_TOPIC_SUMMARIES: dict[str, dict[str, str]] = {
    "diabetes": {
        "tamil": (
            "சர்க்கரை நோய் (Type 2 Diabetes) கல்வி தகவல்:\n"
            "- இரத்த சர்க்கரை அளவை சமநிலையில் வைக்க நார்ச்சத்து நிறைந்த காய்கறிகள் (கீரை, புடலங்காய், பாகற்காய்), முழு பருப்பு வகைகள் மற்றும் அளவான முழு தானியங்கள் உதவுகின்றன.\n"
            "- இனிப்பு பானங்கள், அதிக சர்க்கரை மற்றும் மெருகூட்டப்பட்ட வெள்ளை அரிசியின் அதிக அளவை குறைக்கவும் (WHO இலவச சர்க்கரை < 10%).\n"
            "- தனிப்பட்ட உணவு மற்றும் மருந்து/இன்சுலின் அளவுகளுக்கு உங்கள் மருத்துவரை அணுகவும்."
        ),
        "tanglish": (
            "Diabetes (Sarkkarai Noi) Educational Info:\n"
            "- Blood sugar balance-kku high-fiber vegetables (keerai, gourds), paruppu/sundal, matrum alavana whole millets (ragi, thinai) help pannum.\n"
            "- Sweet drinks, excess sugar, matrum periya white rice portion-ai kuraikka vendum (WHO free sugars < 10%).\n"
            "- Exact diet matrum tablet/insulin dose-kku ungal doctor-ai consult pannunga."
        ),
    },
    "hypertension": {
        "tamil": (
            "உயர் இரத்த அழுத்தம் (Hypertension / BP) கல்வி தகவல்:\n"
            "- தினசரி உப்பு அளவை 5 கிராமுக்கு (< 2 கிராம் சோடியம்) குறைவாக வைத்திருக்க WHO அறிவுறுத்துகிறது.\n"
            "- ஊறுகாய், அப்பளம், அதிக உப்பு நிறைந்த சிப்ஸ் மற்றும் பதப்படுத்தப்பட்ட உணவுகளை குறைத்து, புதிய காய்கறிகள் மற்றும் பழங்களை சேர்க்கவும்.\n"
            "- இரத்த அழுத்த பரிசோதனை மற்றும் மருந்து ஆலோசனைக்கு மருத்துவரை அணுகவும்."
        ),
        "tanglish": (
            "Hypertension / High BP Educational Info:\n"
            "- WHO guidance-padi daily uppu (salt) 5g-kku (< 2g sodium) kuraivaaga edukka vendum.\n"
            "- Oorugai (pickle), appalam, salted snacks matrum packaged foods-ai kuraithu fresh fruits & vegetables saapdalam.\n"
            "- Exact BP target matrum medicine decisions-kku doctor advice thevai."
        ),
    },
    "dietary_fiber": {
        "english": (
            "Dietary Fiber Education:\n"
            "- Dietary fiber is the indigestible plant carbohydrate found in vegetables, fruits, pulses/lentils, whole grains, and millets.\n"
            "- WHO healthy diet guidance encourages at least 400 g of fruits and vegetables daily along with legumes and whole grains (e.g., sambar, sundal, keerai, ragi) to support digestive regularity, satiety, and steadier blood glucose and lipid patterns.\n"
            "Note: Increase fiber gradually with adequate water unless clinically restricted (such as specific kidney/GI stages)."
        ),
        "tamil": (
            "நார்ச்சத்து (Dietary Fiber) கல்வி தகவல்:\n"
            "- நார்ச்சத்து என்பது காய்கறிகள், பழங்கள், பருப்பு வகைகள், கீரைகள் மற்றும் முழு தானியங்களில் (ராகி, தினை, சாம்பார், சுண்டல்) உள்ள தாவர ஊட்டச்சத்து ஆகும்.\n"
            "- இது செரிமானத்தை சீராக்கவும், இரத்த சர்க்கரை மற்றும் கொழுப்பை கட்டுக்குள் வைக்கவும் உதவுகிறது (WHO தினசரி >= 400g பழங்கள்/காய்கறிகள்).\n"
            "- மருத்துவ கட்டுப்பாடு இல்லாத நிலையில் போதுமான தண்ணீருடன் மெதுவாக நார்ச்சத்தை சேர்க்கலாம்."
        ),
        "tanglish": (
            "Dietary Fiber (Naarchathu) Educational Info:\n"
            "- Fiber enbadhu vegetables, fruits, paruppu/sundal, keerai matrum whole grains/millets (ragi, thinai)-la irukkum plant nutrient.\n"
            "- Idhu digestion-kku help pannum, blood sugar & cholesterol balance-ai support pannum (WHO daily >= 400g fruits & vegetables).\n"
            "- Adequate thanni kudithu, doctor restriction illaatti fiber-ai step-by-step saapdalam."
        ),
    },
    "masld": {
        "tamil": (
            "கொழுப்பு கல்லீரல் (MASLD / Fatty Liver) கல்வி தகவல்:\n"
            "- மதுபானம், சர்க்கரை பானங்கள் மற்றும் அதிக வறுத்த/கொழுப்பு உணவுகளை தவிர்க்கவும்; நார்ச்சத்து காய்கறிகள், பருப்பு மற்றும் அளவான உடற்பயிற்சி உதவும்.\n"
            "- கல்லீரல் பரிசோதனைகளுக்கு (LFT/fibrosis) உங்கள் மருத்துவரை அணுகவும்."
        ),
        "tanglish": (
            "MASLD / Fatty Liver Educational Info:\n"
            "- Alcohol, sugary drinks, matrum deep-fried / high-fat foods-ai avoid pannunga; vegetables, paruppu, matrum regular walking help pannum.\n"
            "- Exact liver stage matrum lab evaluation-kku doctor-ai paarunga."
        ),
    },
}


def _match_topic(message: str) -> str | None:
    padded = f" {message.casefold()} "
    for topic, tokens in _TOPIC_KEYWORDS:
        if any(tok in padded or tok in message.casefold() for tok in tokens):
            return topic
    return None


def _format_educational_guide_answer(message: str, lang: str) -> str | None:
    """Provide grounded NCD or dietary fiber guidance cleanly across English, Tamil, and Tanglish."""
    topic = _match_topic(message)
    if topic is None:
        return None
    localized_entry = _LOCALIZED_TOPIC_SUMMARIES.get(topic, {})
    if lang in localized_entry:
        return localized_entry[lang]
    if topic == "dietary_fiber":
        return localized_entry["english"]
    guide = NcdKnowledgeBase.get_guide(topic)
    if guide is not None:
        return (
            f"{guide.display_name}:\n- "
            + "\n- ".join(guide.core_educational_points)
            + f"\nNote: {guide.missing_numeric_guidance_note}"
        )
    return None


@router.post("", response_model=ChatSessionInfo, status_code=201)
def create_chat_session(
    body: ChatSessionCreate,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    store: SqliteChatSessionStore = Depends(get_session_store),
) -> ChatSessionInfo:
    return store.create_session(
        owner_user_id=principal.user_id,
        title=body.title,
        language=body.language,
    )


@router.get("", response_model=list[ChatSessionInfo])
def list_chat_sessions(
    limit: int = 50,
    offset: int = 0,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    store: SqliteChatSessionStore = Depends(get_session_store),
) -> list[ChatSessionInfo]:
    bounded_limit = max(1, min(limit, 100))
    return store.list_sessions(owner_user_id=principal.user_id, limit=bounded_limit, offset=max(0, offset))


@router.get("/{session_id}", response_model=ChatSessionDetail)
def get_chat_session(
    session_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    store: SqliteChatSessionStore = Depends(get_session_store),
) -> ChatSessionDetail:
    try:
        return store.get_session(session_id=session_id, owner_user_id=principal.user_id)
    except SessionNotFoundOrForbiddenError:
        raise HTTPException(status_code=404, detail="Session not found.") from None


@router.delete("/{session_id}")
def delete_chat_session(
    session_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    store: SqliteChatSessionStore = Depends(get_session_store),
) -> dict:
    deleted = store.delete_session(session_id=session_id, owner_user_id=principal.user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"success": True, "deleted": True, "session_id": session_id}


@router.post("/{session_id}/messages", response_model=ChatMessageTurnResult)
def send_session_message(
    session_id: str,
    body: ChatMessageAppendRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    store: SqliteChatSessionStore = Depends(get_session_store),
    gemini: Any = Depends(get_session_gemini),
) -> ChatMessageTurnResult:
    try:
        detail = store.get_session(session_id=session_id, owner_user_id=principal.user_id, limit_messages=10)
    except SessionNotFoundOrForbiddenError:
        raise HTTPException(status_code=404, detail="Session not found.") from None

    target_lang = MultilingualResponsePolicy.resolve_language(body.message, body.language_preference)
    framing = MultilingualResponsePolicy.get_framing(target_lang)

    # 1. Mandatory pre-LLM safety screen
    safety_res = MedicalSafetyEngine.screen_user_input(body.message)
    if not safety_res.safe_to_proceed:
        u_rec, a_rec = store.append_turn(
            session_id=session_id,
            owner_user_id=principal.user_id,
            user_content=body.message,
            assistant_content=safety_res.override_response or framing.refusal_clinical_prescribing,
            detected_language=target_lang,
            intent="emergency_red_flag" if safety_res.is_emergency else "safety_blocked",
            response_type="emergency" if safety_res.is_emergency else "safety_refusal",
            safety_flagged=True,
        )
        return ChatMessageTurnResult(
            session_id=session_id,
            user_message=u_rec,
            assistant_message=a_rec,
            emergency=safety_res.is_emergency,
            intent=u_rec.intent,
            disclaimer=framing.educational_disclaimer,
        )

    # 2. Intent routing + bounded recent history context
    intent_res = _default_classifier.classify(body.message)
    intent_name = intent_res.primary_intent
    route = intent_res.route_target

    if route == "deterministic_greeting":
        reply_text = framing.greeting_reply
        resp_type = "deterministic_greeting"
    elif route == "deterministic_refusal":
        reply_text = (
            framing.refusal_clinical_prescribing
            if intent_name == "unsupported_clinical_prescribing"
            else framing.refusal_out_of_scope
        )
        resp_type = "deterministic_refusal"
    elif route == "meal_planner":
        plan = DailyMealPlanner.build_plan(DailyMealPlanRequest(language=target_lang))
        summary_lines = [f"{s.slot.title()}: {s.suggested_food.english_name} ({s.suggested_food.tanglish_name})" for s in plan.meal_slots]
        reply_text = "Educational Meal Ideas:\n- " + "\n- ".join(summary_lines) + f"\n{plan.data_provenance_notice}"
        resp_type = "meal_suggestion"
    elif route == "ml_research_gateway":
        reply_text = (
            "ML model explanations are isolated in research-only offline mode "
            "(clinical_use_allowed=False). Use the authorized research gateway for model diagnostics."
        )
        resp_type = "ml_research_boundary"
    else:
        guide_txt = _format_educational_guide_answer(body.message, target_lang)
        history_lines = "\n".join(f"{m.role.upper()}: {m.content}" for m in detail.messages[-6:])
        lang_instruction = {
            "tamil": "Reply clearly in Tamil script (தமிழ்) using educational nutrition framing.",
            "tanglish": "Reply clearly in Tanglish (Romanized Tamil mixed with simple English) using educational framing.",
        }.get(target_lang, "Reply clearly in English using educational nutrition framing.")
        prompt = (
            f"Recent Session Context:\n{history_lines}\n\n"
            f"Educational Guide Seed:\n{guide_txt or 'General balanced WHO/nutrition education'}\n\n"
            f"User Question ({target_lang}): {body.message}\n"
            f"{lang_instruction} Do not diagnose diseases, prescribe medications, or set exact dosages:"
        )
        try:
            candidate = gemini.generate_response(prompt)
            post_check = MedicalSafetyEngine.validate_assistant_output(candidate)
            if post_check.safe_to_proceed:
                reply_text = candidate.strip()
                resp_type = "session_educational_guidance"
            else:
                reply_text = post_check.override_response or framing.refusal_clinical_prescribing
                resp_type = "post_safety_override"
        except Exception:
            reply_text = guide_txt or framing.educational_disclaimer
            resp_type = "deterministic_educational_fallback"

    u_rec, a_rec = store.append_turn(
        session_id=session_id,
        owner_user_id=principal.user_id,
        user_content=body.message,
        assistant_content=reply_text,
        detected_language=target_lang,
        intent=intent_name,
        response_type=resp_type,
        safety_flagged=False,
    )
    return ChatMessageTurnResult(
        session_id=session_id,
        user_message=u_rec,
        assistant_message=a_rec,
        emergency=False,
        intent=intent_name,
        disclaimer=framing.educational_disclaimer,
    )
