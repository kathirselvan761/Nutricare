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

AI_CONNECT_TIMEOUT_SECONDS: float = float(os.getenv("AI_CONNECT_TIMEOUT_SECONDS", "10.0"))
AI_READ_TIMEOUT_SECONDS: float = float(os.getenv("AI_READ_TIMEOUT_SECONDS", "25.0"))
AI_STATUS_CACHE_TTL_SECONDS: float = float(os.getenv("AI_STATUS_CACHE_TTL_SECONDS", "15.0"))
