import os

from dotenv import load_dotenv

load_dotenv()

ML_MODEL_BASE_URL: str = os.getenv(
    "ML_MODEL_BASE_URL",
    "https://nutricare-new-ml-model.onrender.com",
).strip().rstrip("/")

ML_API_KEY: str | None = os.getenv("ML_API_KEY", "").strip() or None
ML_RESEARCH_INFERENCE_ENABLED: bool = (
    os.getenv("ML_RESEARCH_INFERENCE_ENABLED", "false").strip().lower() == "true"
)
ML_SYNTHETIC_FOOD_RESEARCH_ENABLED: bool = (
    os.getenv("ML_SYNTHETIC_FOOD_RESEARCH_ENABLED", "true").strip().lower() == "true"
)
FOOD_RECOMMENDATION_MODEL_PATH: str = os.getenv(
    "FOOD_RECOMMENDATION_MODEL_PATH",
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "deployments",
        "model1_food",
        "food_recommendation_model.joblib",
    ),
)

AI_CONNECT_TIMEOUT_SECONDS: float = float(os.getenv("AI_CONNECT_TIMEOUT_SECONDS", "10.0"))
AI_READ_TIMEOUT_SECONDS: float = float(os.getenv("AI_READ_TIMEOUT_SECONDS", "25.0"))
AI_STATUS_CACHE_TTL_SECONDS: float = float(os.getenv("AI_STATUS_CACHE_TTL_SECONDS", "15.0"))
