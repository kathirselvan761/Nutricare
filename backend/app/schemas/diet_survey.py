from pydantic import BaseModel, ConfigDict, Field
from typing import Optional
from uuid import UUID


class MealData(BaseModel):
    foods: list[str] = []


class DietSurveyCreate(BaseModel):

    patient_id: Optional[UUID] = None

    food_preference: Optional[str] = None

    allergies: list[str] = []
    dietary_restrictions: list[str] = []

    meals_per_day: Optional[int] = Field(default=None, ge=1, le=10)

    water_intake_ml: Optional[int] = Field(default=None, ge=0)

    breakfast: Optional[MealData] = None
    lunch: Optional[MealData] = None
    dinner: Optional[MealData] = None
    snacks: Optional[MealData] = None

    food_consumption: Optional[dict] = None

    additional_notes: Optional[str] = None


class DietSurveyUpdate(BaseModel):

    patient_id: Optional[UUID] = None

    food_preference: Optional[str] = None

    allergies: Optional[list[str]] = None
    dietary_restrictions: Optional[list[str]] = None

    meals_per_day: Optional[int] = Field(default=None, ge=1, le=10)

    water_intake_ml: Optional[int] = Field(default=None, ge=0)

    breakfast: Optional[MealData] = None
    lunch: Optional[MealData] = None
    dinner: Optional[MealData] = None
    snacks: Optional[MealData] = None

    food_consumption: Optional[dict] = None

    additional_notes: Optional[str] = None


class DietSurveyResponse(BaseModel):

    id: UUID
    patient_id: UUID

    food_preference: Optional[str] = None

    allergies: list[str] = []
    dietary_restrictions: list[str] = []

    meals_per_day: Optional[int] = None
    water_intake_ml: Optional[int] = None

    breakfast: Optional[dict] = None
    lunch: Optional[dict] = None
    dinner: Optional[dict] = None
    snacks: Optional[dict] = None

    food_consumption: Optional[dict] = None

    additional_notes: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)