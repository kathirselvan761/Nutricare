-- Part Complete E2E Migration: Nutritional Recommendation Engine & Doctor Rejection Support
-- Safe to run in Supabase SQL Editor. Preserves all existing tables and records.

ALTER TABLE doctors
    ADD COLUMN IF NOT EXISTS rejection_reason TEXT NULL;

CREATE TABLE IF NOT EXISTS nutritional_foods (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    food_code VARCHAR(60) NOT NULL UNIQUE,
    food_name VARCHAR(200) NOT NULL,
    food_category VARCHAR(60) NOT NULL,
    meal_categories TEXT[] NOT NULL,
    cuisine VARCHAR(80) NOT NULL,
    serving_size VARCHAR(100) NOT NULL,
    calories DOUBLE PRECISION NOT NULL CHECK (calories >= 0),
    protein_g DOUBLE PRECISION NOT NULL CHECK (protein_g >= 0),
    carbs_g DOUBLE PRECISION NOT NULL CHECK (carbs_g >= 0),
    fat_g DOUBLE PRECISION NOT NULL CHECK (fat_g >= 0),
    fibre_g DOUBLE PRECISION NOT NULL CHECK (fibre_g >= 0),
    sugar_g DOUBLE PRECISION NULL CHECK (sugar_g IS NULL OR sugar_g >= 0),
    sodium_mg DOUBLE PRECISION NULL CHECK (sodium_mg IS NULL OR sodium_mg >= 0),
    micronutrients JSONB NULL,
    ingredients TEXT[] NOT NULL,
    allergens TEXT[] NOT NULL,
    dietary_category VARCHAR(40) NOT NULL,
    restrictions_supported TEXT[] NOT NULL,
    data_source VARCHAR(150) NOT NULL,
    source_reference VARCHAR(250) NOT NULL,
    verification_status VARCHAR(40) NOT NULL DEFAULT 'verified',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_nutritional_foods_diet_cat
    ON nutritional_foods(dietary_category);

CREATE INDEX IF NOT EXISTS idx_nutritional_foods_cuisine
    ON nutritional_foods(cuisine);

CREATE TABLE IF NOT EXISTS nutritional_analyses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    requested_by_user_id UUID NULL REFERENCES users(id) ON DELETE SET NULL,
    engine_version VARCHAR(40) NOT NULL,
    data_completeness VARCHAR(30) NOT NULL,
    missing_fields TEXT[] NOT NULL DEFAULT '{}',
    bmi DOUBLE PRECISION NULL,
    excluded_categories TEXT[] NOT NULL DEFAULT '{}',
    summary JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_nutritional_analyses_patient_created
    ON nutritional_analyses(patient_id, created_at DESC);

CREATE TABLE IF NOT EXISTS nutritional_suggestions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id UUID NOT NULL REFERENCES nutritional_analyses(id) ON DELETE CASCADE,
    patient_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    engine_version VARCHAR(40) NOT NULL,
    overall_review_status VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_nutritional_suggestions_patient_created
    ON nutritional_suggestions(patient_id, created_at DESC);

CREATE TABLE IF NOT EXISTS nutritional_suggestion_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    suggestion_id UUID NOT NULL REFERENCES nutritional_suggestions(id) ON DELETE CASCADE,
    food_id UUID NOT NULL REFERENCES nutritional_foods(id) ON DELETE CASCADE,
    meal_category VARCHAR(40) NOT NULL,
    score DOUBLE PRECISION NOT NULL,
    review_status VARCHAR(50) NOT NULL,
    explanation TEXT NOT NULL,
    limitations TEXT NULL,
    data_source VARCHAR(150) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_nutritional_suggestion_items_sug_meal
    ON nutritional_suggestion_items(suggestion_id, meal_category);

ALTER TABLE doctor_dietary_recommendations
    ADD COLUMN IF NOT EXISTS source_analysis_id UUID NULL REFERENCES nutritional_analyses(id) ON DELETE SET NULL;
