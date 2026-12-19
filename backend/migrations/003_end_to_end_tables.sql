-- STEP 38 Migration: End-to-End Persistence Tables (Forward)
-- Additive migration reusing existing users, doctors, doctor_patient_assignments,
-- health_surveys, diet_surveys, and patient_sessions tables.

BEGIN;

CREATE TABLE IF NOT EXISTS food_logs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id          UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    meal_date           VARCHAR(32) NOT NULL,
    meal_type           VARCHAR(64) NOT NULL,
    food_name           VARCHAR(256) NOT NULL,
    quantity            DOUBLE PRECISION NOT NULL CHECK (quantity > 0),
    quantity_unit       VARCHAR(32) NOT NULL,
    preparation_method  VARCHAR(128) NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_food_logs_patient_date
    ON food_logs (patient_id, meal_date DESC, created_at DESC);

CREATE TABLE IF NOT EXISTS food_analysis_records (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id          UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    food_log_id         UUID NULL REFERENCES food_logs(id) ON DELETE SET NULL,
    query_text          TEXT NULL,
    detected_language   VARCHAR(16) NOT NULL DEFAULT 'english',
    matched_food_id     VARCHAR(128) NULL,
    nutrition_summary   JSONB NOT NULL DEFAULT '{}'::jsonb,
    missing_information JSONB NOT NULL DEFAULT '[]'::jsonb,
    clinical_use_allowed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_food_analysis_patient_time
    ON food_analysis_records (patient_id, created_at DESC);

CREATE TABLE IF NOT EXISTS food_action_suggestions (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id         UUID NOT NULL REFERENCES food_analysis_records(id) ON DELETE CASCADE,
    patient_id          UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    food_name           VARCHAR(256) NOT NULL,
    recommended_action  VARCHAR(32) NOT NULL CHECK (
        recommended_action IN ('RETAIN_CANDIDATE', 'MODIFY_CANDIDATE', 'REDUCE_CANDIDATE', 'REPLACE_CANDIDATE', 'BLOCK_OR_AVOID')
    ),
    review_status       VARCHAR(32) NOT NULL DEFAULT 'REVIEW_REQUIRED',
    reason              TEXT NULL,
    warnings            JSONB NOT NULL DEFAULT '[]'::jsonb,
    modifications       JSONB NOT NULL DEFAULT '[]'::jsonb,
    alternatives        JSONB NOT NULL DEFAULT '[]'::jsonb,
    evidence_status     VARCHAR(64) NOT NULL DEFAULT 'SYNTHETIC_TEST_RULE',
    clinical_use_allowed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_food_actions_analysis
    ON food_action_suggestions (analysis_id);
CREATE INDEX IF NOT EXISTS idx_food_actions_patient
    ON food_action_suggestions (patient_id, created_at DESC);

CREATE TABLE IF NOT EXISTS educational_meal_plans (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id              UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    plan_scope              VARCHAR(16) NOT NULL CHECK (plan_scope IN ('daily', 'weekly')),
    status                  VARCHAR(48) NOT NULL,
    language                VARCHAR(16) NOT NULL DEFAULT 'english',
    source_mode             VARCHAR(48) NOT NULL DEFAULT 'SYNTHETIC_VERIFIED_FIXTURE',
    safety_warnings         JSONB NOT NULL DEFAULT '[]'::jsonb,
    plan_payload            JSONB NOT NULL DEFAULT '{}'::jsonb,
    disclaimer              TEXT NOT NULL,
    clinical_use_allowed    BOOLEAN NOT NULL DEFAULT FALSE,
    patient_release_allowed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_educational_meal_plans_patient
    ON educational_meal_plans (patient_id, created_at DESC);

CREATE TABLE IF NOT EXISTS meal_plan_items (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    meal_plan_id            UUID NOT NULL REFERENCES educational_meal_plans(id) ON DELETE CASCADE,
    day_number              INTEGER NOT NULL DEFAULT 1,
    meal_slot               VARCHAR(32) NOT NULL,
    food_name               VARCHAR(256) NOT NULL,
    food_id                 VARCHAR(128) NULL,
    portion_description     VARCHAR(128) NULL,
    notes                   TEXT NULL,
    allergen_safety_status  VARCHAR(32) NOT NULL DEFAULT 'NOT_ESTABLISHED',
    CONSTRAINT uq_meal_plan_item_slot UNIQUE (meal_plan_id, day_number, meal_slot, food_name)
);
CREATE INDEX IF NOT EXISTS idx_meal_plan_items_plan
    ON meal_plan_items (meal_plan_id, day_number);

CREATE TABLE IF NOT EXISTS dietary_monitoring (
    id                              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id                      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    log_date                        VARCHAR(32) NOT NULL,
    water_intake_ml                 INTEGER NOT NULL DEFAULT 0 CHECK (water_intake_ml >= 0),
    activity_minutes                INTEGER NOT NULL DEFAULT 0 CHECK (activity_minutes >= 0),
    symptoms_notes                  TEXT NULL,
    meal_completion_rate            DOUBLE PRECISION NULL,
    adherence_snapshot              JSONB NOT NULL DEFAULT '{}'::jsonb,
    experimental_ml_predictions_used BOOLEAN NOT NULL DEFAULT FALSE,
    clinical_use_allowed            BOOLEAN NOT NULL DEFAULT FALSE,
    created_at                      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_dietary_monitoring_patient_date UNIQUE (patient_id, log_date)
);
CREATE INDEX IF NOT EXISTS idx_dietary_monitoring_patient
    ON dietary_monitoring (patient_id, log_date DESC);

CREATE TABLE IF NOT EXISTS doctor_review_requests (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id              UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    assigned_doctor_id      UUID NULL REFERENCES doctors(id) ON DELETE SET NULL,
    analysis_id             UUID NULL REFERENCES food_analysis_records(id) ON DELETE SET NULL,
    meal_plan_id            UUID NULL REFERENCES educational_meal_plans(id) ON DELETE SET NULL,
    approval_state          VARCHAR(40) NOT NULL DEFAULT 'PENDING_DOCTOR_REVIEW' CHECK (
        approval_state IN ('PENDING_DOCTOR_REVIEW', 'APPROVED_FOR_EDUCATIONAL_REVIEW', 'REJECTED_BY_DOCTOR', 'MODIFICATION_REQUESTED')
    ),
    patient_release_allowed BOOLEAN NOT NULL DEFAULT FALSE,
    clinical_use_allowed    BOOLEAN NOT NULL DEFAULT FALSE,
    pending_action_count    INTEGER NOT NULL DEFAULT 0,
    blocked_food_count      INTEGER NOT NULL DEFAULT 0,
    checklist               JSONB NOT NULL DEFAULT '[]'::jsonb,
    missing_information     JSONB NOT NULL DEFAULT '[]'::jsonb,
    patient_notes           TEXT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_doctor_review_requests_doctor_state
    ON doctor_review_requests (assigned_doctor_id, approval_state, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_doctor_review_requests_patient
    ON doctor_review_requests (patient_id, created_at DESC);

CREATE TABLE IF NOT EXISTS doctor_review_decisions (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    review_request_id       UUID NOT NULL REFERENCES doctor_review_requests(id) ON DELETE CASCADE,
    doctor_id               UUID NOT NULL REFERENCES doctors(id) ON DELETE RESTRICT,
    decision                VARCHAR(32) NOT NULL CHECK (decision IN ('approve', 'reject', 'request_modification')),
    clinical_notes          TEXT NOT NULL,
    requested_modifications JSONB NOT NULL DEFAULT '[]'::jsonb,
    patient_release_allowed BOOLEAN NOT NULL DEFAULT FALSE,
    clinical_use_allowed    BOOLEAN NOT NULL DEFAULT FALSE,
    decided_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_doctor_review_decision_request UNIQUE (review_request_id)
);
CREATE INDEX IF NOT EXISTS idx_doctor_review_decisions_doctor
    ON doctor_review_decisions (doctor_id, decided_at DESC);

CREATE TABLE IF NOT EXISTS chat_sessions (
    session_id      VARCHAR(64) PRIMARY KEY,
    owner_user_id   UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title           VARCHAR(120) NOT NULL DEFAULT 'NutriCare Conversation',
    language        VARCHAR(16) NOT NULL DEFAULT 'auto',
    is_deleted      BOOLEAN NOT NULL DEFAULT FALSE,
    created_at_utc  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at_utc  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_owner_active
    ON chat_sessions (owner_user_id, is_deleted, updated_at_utc DESC);

CREATE TABLE IF NOT EXISTS chat_messages (
    message_id          VARCHAR(64) PRIMARY KEY,
    session_id          VARCHAR(64) NOT NULL REFERENCES chat_sessions(session_id) ON DELETE CASCADE,
    role                VARCHAR(16) NOT NULL CHECK (role IN ('user', 'assistant')),
    content             TEXT NOT NULL,
    detected_language   VARCHAR(16) NOT NULL DEFAULT 'english',
    intent              VARCHAR(64) NOT NULL DEFAULT 'general_nutrition_hydration',
    response_type       VARCHAR(64) NOT NULL DEFAULT 'educational_guidance',
    safety_flagged      BOOLEAN NOT NULL DEFAULT FALSE,
    source_references   JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at_utc      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_chat_messages_session_time
    ON chat_messages (session_id, created_at_utc ASC);

CREATE TABLE IF NOT EXISTS notifications (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                 UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    notification_type       VARCHAR(48) NOT NULL,
    title                   VARCHAR(160) NOT NULL,
    message                 TEXT NOT NULL,
    lock_screen_safe_summary VARCHAR(160) NOT NULL,
    dedup_key               VARCHAR(128) NULL,
    is_read                 BOOLEAN NOT NULL DEFAULT FALSE,
    is_cancelled            BOOLEAN NOT NULL DEFAULT FALSE,
    scheduled_for           TIMESTAMPTZ NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    read_at                 TIMESTAMPTZ NULL
);
CREATE INDEX IF NOT EXISTS idx_notifications_user_created
    ON notifications (user_id, is_cancelled, created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS ix_notifications_user_dedup_unique
    ON notifications (user_id, dedup_key)
    WHERE dedup_key IS NOT NULL;

CREATE TABLE IF NOT EXISTS notification_preferences (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                 UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    meal_reminders_enabled  BOOLEAN NOT NULL DEFAULT TRUE,
    water_reminders_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    food_log_reminders_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    doctor_updates_enabled  BOOLEAN NOT NULL DEFAULT TRUE,
    quiet_hours_start       VARCHAR(8) NULL,
    quiet_hours_end         VARCHAR(8) NULL,
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS feedback (
    feedback_id     VARCHAR(64) PRIMARY KEY,
    owner_user_id   UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_id      VARCHAR(64) NULL REFERENCES chat_sessions(session_id) ON DELETE SET NULL,
    message_id      VARCHAR(64) NULL REFERENCES chat_messages(message_id) ON DELETE SET NULL,
    rating          VARCHAR(32) NOT NULL CHECK (rating IN ('helpful', 'not_helpful', 'unsafe_concern', 'inaccurate_citation')),
    category        VARCHAR(64) NOT NULL DEFAULT 'general_experience',
    comment         VARCHAR(500) NOT NULL DEFAULT '',
    created_at_utc  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_feedback_owner
    ON feedback (owner_user_id, created_at_utc DESC);

COMMIT;
