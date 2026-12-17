-- Part V8 Migration: Doctor-Authored Dietary Recommendations & Meals
-- Safe to run in Supabase SQL Editor. Preserves all existing tables and records.
-- AI predictions (ai_predictions) and doctor-authored recommendations remain strictly separate.

CREATE TABLE IF NOT EXISTS doctor_dietary_recommendations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    doctor_id UUID NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    title VARCHAR(200) NOT NULL,
    summary TEXT NULL,
    dietary_objective VARCHAR(300) NULL,
    start_date DATE NULL,
    end_date DATE NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'SUBMITTED', 'UPDATED')),
    doctor_comments TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    submitted_at TIMESTAMPTZ NULL,
    CHECK (end_date IS NULL OR start_date IS NULL OR end_date >= start_date)
);

CREATE INDEX IF NOT EXISTS idx_doc_rec_patient_created
    ON doctor_dietary_recommendations(patient_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_doc_rec_doctor_patient
    ON doctor_dietary_recommendations(doctor_id, patient_id);

CREATE INDEX IF NOT EXISTS idx_doc_rec_status
    ON doctor_dietary_recommendations(status);

CREATE TABLE IF NOT EXISTS doctor_recommendation_meals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    recommendation_id UUID NOT NULL REFERENCES doctor_dietary_recommendations(id) ON DELETE CASCADE,
    meal_type VARCHAR(40) NOT NULL
        CHECK (meal_type IN ('Breakfast', 'Mid-Morning', 'Lunch', 'Evening Snack', 'Dinner')),
    meal_time VARCHAR(40) NULL,
    food_name VARCHAR(200) NOT NULL,
    quantity DOUBLE PRECISION NULL CHECK (quantity IS NULL OR quantity > 0),
    unit VARCHAR(60) NULL,
    preparation_notes TEXT NULL,
    additional_notes TEXT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_doc_rec_meals_rec_id
    ON doctor_recommendation_meals(recommendation_id, sort_order);
