from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class ChatbotSessionCreateRequest(BaseModel):
    title: str = Field(default="NutriCare Conversation", min_length=1, max_length=128)
    language: str = Field(default="auto", max_length=32)


class ChatbotMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    language_preference: str = Field(default="auto", max_length=32)


class ChatbotFeedbackRequest(BaseModel):
    session_id: Optional[str] = Field(default=None, max_length=128)
    message_id: Optional[str] = Field(default=None, max_length=128)
    rating: str = Field(min_length=1, max_length=32)
    category: str = Field(default="android_ui", max_length=64)
    comment: str = Field(default="", max_length=1000)


class IntegratedCompleteRequest(BaseModel):
    profile: Dict[str, Any]
    food_logs: list[Dict[str, Any]] = Field(min_length=1, max_length=100)
    query: str = Field(min_length=1, max_length=4000)
    planned_meals: list[Dict[str, Any]] = Field(default_factory=list, max_length=100)
    completed_meals: list[Dict[str, Any]] = Field(default_factory=list, max_length=100)


class ChatbotProxyResponse(BaseModel):
    result: Dict[str, Any]
