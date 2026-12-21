CREATE TABLE IF NOT EXISTS visa_registrations (
    id BIGSERIAL PRIMARY KEY,
    first_applyid VARCHAR(64),
    application_code VARCHAR(64) NOT NULL DEFAULT '',
    full_name VARCHAR(255) NOT NULL,
    passport_number VARCHAR(64) NOT NULL,
    visa_type VARCHAR(32) NOT NULL DEFAULT '',
    status VARCHAR(32) NOT NULL DEFAULT 'draft',
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE visa_registrations
    ADD COLUMN IF NOT EXISTS first_applyid VARCHAR(64);

ALTER TABLE visa_registrations
    ADD COLUMN IF NOT EXISTS application_code VARCHAR(64) NOT NULL DEFAULT '';

ALTER TABLE visa_registrations
    DROP CONSTRAINT IF EXISTS visa_registrations_application_code_key;

DROP INDEX IF EXISTS visa_registrations_application_code_key;

CREATE UNIQUE INDEX IF NOT EXISTS uq_visa_registrations_first_applyid
    ON visa_registrations (first_applyid);

CREATE UNIQUE INDEX IF NOT EXISTS uq_visa_registrations_application_code_not_blank
    ON visa_registrations (application_code)
    WHERE application_code <> '';

CREATE INDEX IF NOT EXISTS idx_visa_registrations_passport_number
    ON visa_registrations (passport_number);

CREATE INDEX IF NOT EXISTS idx_visa_registrations_status
    ON visa_registrations (status);

CREATE TABLE IF NOT EXISTS han_approval_jobs (
    id BIGSERIAL PRIMARY KEY,
    han_code VARCHAR(64) NOT NULL UNIQUE,
    source_email VARCHAR(255) NOT NULL DEFAULT '',
    message_id VARCHAR(255) NOT NULL DEFAULT '',
    subject VARCHAR(512) NOT NULL DEFAULT '',
    status VARCHAR(32) NOT NULL DEFAULT 'not_print',
    attachment_paths JSONB NOT NULL DEFAULT '[]'::jsonb,
    application_form_path VARCHAR(512) NOT NULL DEFAULT '',
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT NOT NULL DEFAULT '',
    printed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_han_approval_jobs_status
    ON han_approval_jobs (status);

CREATE INDEX IF NOT EXISTS idx_han_approval_jobs_han_code
    ON han_approval_jobs (han_code);

-- Agencies (đại lý gốc). Shared by both regions: MB = every North record,
-- CHUNG = South records sent without an agency code.
CREATE TABLE IF NOT EXISTS agencies (
    id BIGSERIAL PRIMARY KEY,
    code VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- MB and CHUNG are created per house by init_database (database/connection.py).

-- Old records keep agency_id NULL.
ALTER TABLE visa_registrations
    ADD COLUMN IF NOT EXISTS agency_id BIGINT REFERENCES agencies (id);

CREATE INDEX IF NOT EXISTS idx_visa_registrations_agency_id
    ON visa_registrations (agency_id);

-- skip = TRUE: the South sync ignores the record. Added once: every record
-- already in the table at that moment (old, no agency) is marked skip.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_name = 'visa_registrations' AND column_name = 'skip'
    ) THEN
        ALTER TABLE visa_registrations
            ADD COLUMN skip BOOLEAN NOT NULL DEFAULT FALSE;
        UPDATE visa_registrations SET skip = TRUE;
    END IF;
END $$;

-- full_name in Vietnamese order (family name first). Runs once: the column
-- is the marker; rows saved before it ("VAN AN NGUYEN", given + family) get
-- the last word moved to the front ("NGUYEN VAN AN").
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_name = 'visa_registrations' AND column_name = 'name_vn_order'
    ) THEN
        ALTER TABLE visa_registrations
            ADD COLUMN name_vn_order BOOLEAN NOT NULL DEFAULT TRUE;
        UPDATE visa_registrations
            SET full_name = regexp_replace(btrim(full_name), '^(.+)\s+(\S+)$', '\2 \1')
            WHERE btrim(full_name) ~ '\s';
    END IF;
END $$;

-- VIP registration (is_vip = 1 in the /run curl, from source_prefix "... - vip").
ALTER TABLE visa_registrations
    ADD COLUMN IF NOT EXISTS is_vip BOOLEAN NOT NULL DEFAULT FALSE;

-- Web input form (/web): one account per person (staff code BAO, HANG, LONG, ADMIN).
-- password_hash = "pbkdf2_sha256$<iterations>$<salt hex>$<hash hex>"; api_key is the
-- person's own key, returned at login and sent back as X-Api-Key by the page.
CREATE TABLE IF NOT EXISTS web_users (
    id BIGSERIAL PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    staff_code TEXT NOT NULL,
    api_key TEXT NOT NULL UNIQUE,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Runs started from /web, with the progress steps n8n reports back (POST /web/progress).
-- steps = [{"step": "files_loaded", "label": "...", "message": "...", "at": "<iso>"}, ...]
CREATE TABLE IF NOT EXISTS web_jobs (
    job_id TEXT PRIMARY KEY,
    username TEXT NOT NULL,
    staff_code TEXT NOT NULL,
    house TEXT NOT NULL,
    visa_type TEXT NOT NULL,
    source_prefix TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'running',
    steps JSONB NOT NULL DEFAULT '[]'::jsonb,
    message TEXT NOT NULL DEFAULT '',
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_web_jobs_username_started ON web_jobs (username, started_at DESC);

-- The curl WF-13 built (sent by n8n with the "done" step); the page loads it into the curl tab.
ALTER TABLE web_jobs ADD COLUMN IF NOT EXISTS curl TEXT NOT NULL DEFAULT '';

-- One database for every house (HAI, PHONG, TAI). Each row carries its house;
-- database/crud filters on the instance's house (database/house.py).
-- staff_code / job_id: who started the record (first /run that created it).
ALTER TABLE visa_registrations ADD COLUMN IF NOT EXISTS house TEXT NOT NULL DEFAULT '';
ALTER TABLE visa_registrations ADD COLUMN IF NOT EXISTS staff_code TEXT NOT NULL DEFAULT '';
ALTER TABLE visa_registrations ADD COLUMN IF NOT EXISTS job_id TEXT NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS idx_visa_registrations_house_created ON visa_registrations (house, created_at);
CREATE INDEX IF NOT EXISTS idx_visa_registrations_staff_created ON visa_registrations (staff_code, created_at);

ALTER TABLE han_approval_jobs ADD COLUMN IF NOT EXISTS house TEXT NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS idx_han_approval_jobs_house ON han_approval_jobs (house);

-- Agencies are per house (only the South house really uses them): code is unique per house.
ALTER TABLE agencies ADD COLUMN IF NOT EXISTS house TEXT NOT NULL DEFAULT '';
ALTER TABLE agencies DROP CONSTRAINT IF EXISTS agencies_code_key;
CREATE UNIQUE INDEX IF NOT EXISTS uq_agencies_house_code ON agencies (house, code);

-- When the passport's R2 folder was deleted after approval (sync cleanup, decided
-- from status = 'approved' in this table). NULL = not cleaned yet.
ALTER TABLE visa_registrations ADD COLUMN IF NOT EXISTS r2_deleted_at TIMESTAMPTZ;

-- Curls that ran OK from the /web curl tab: kept 30 days (older rows are deleted on each save / list).
CREATE TABLE IF NOT EXISTS web_curl_history (
    id BIGSERIAL PRIMARY KEY,
    username TEXT NOT NULL,
    staff_code TEXT NOT NULL DEFAULT '',
    house TEXT NOT NULL,
    port TEXT NOT NULL,
    passport_number TEXT NOT NULL DEFAULT '',
    full_name TEXT NOT NULL DEFAULT '',
    visa_type TEXT NOT NULL DEFAULT '',
    body JSONB NOT NULL,
    seconds REAL NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_web_curl_history_created ON web_curl_history (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_web_curl_history_user_created ON web_curl_history (username, created_at DESC);
-- Failed runs are kept too (ok = FALSE, error = what /run said) for ADMIN to look at / run again;
-- timings = seconds of each /run phase (result.timings).
ALTER TABLE web_curl_history ADD COLUMN IF NOT EXISTS ok BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE web_curl_history ADD COLUMN IF NOT EXISTS error TEXT NOT NULL DEFAULT '';
ALTER TABLE web_curl_history ADD COLUMN IF NOT EXISTS timings JSONB NOT NULL DEFAULT '{}'::jsonb;

-- "Ảnh yêu cầu ban đầu": a screenshot of the request (chat message + photos) added on the start
-- form, one per web job, shown on the curl tab when a curl of that job is read. Kept 30 days.
CREATE TABLE IF NOT EXISTS web_request_images (
    job_id TEXT PRIMARY KEY,
    username TEXT NOT NULL DEFAULT '',
    content_type TEXT NOT NULL,
    data BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Start form "Số tháng" / "Nhập cảnh" (not sent to n8n): written over apply_visa_validity /
-- entries_type of the job's curl when it is read on the curl tab. {} = nothing to write.
ALTER TABLE web_jobs ADD COLUMN IF NOT EXISTS curl_overrides JSONB NOT NULL DEFAULT '{}'::jsonb;

-- Bell notices on /web (database/crud/web_notice.py): which record in which notice status
-- (needs_fix, ...) a user has already seen. Rows of records that left that status are dropped.
CREATE TABLE IF NOT EXISTS web_notice_seen (
    username TEXT NOT NULL,
    registration_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (username, registration_id, status)
);

-- Bell push: a record's status changed (sync, /run, any writer) -> NOTIFY web_notice.
-- The /web instance LISTENs and tells the open pages to reload their bell (no polling).
CREATE OR REPLACE FUNCTION web_notice_notify() RETURNS trigger AS $$
BEGIN
    PERFORM pg_notify('web_notice', '');
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_web_notice_status ON visa_registrations;
CREATE TRIGGER trg_web_notice_status
    AFTER INSERT OR DELETE OR UPDATE OF status ON visa_registrations
    FOR EACH STATEMENT EXECUTE FUNCTION web_notice_notify();

-- Bell "change" notices: every status change of a record (sync or any writer), kept 30 days
-- (database/crud/web_notice.py). Written by the trigger below, read by /web/notices.
CREATE TABLE IF NOT EXISTS visa_status_changes (
    id BIGSERIAL PRIMARY KEY,
    registration_id BIGINT NOT NULL,
    before_status TEXT NOT NULL DEFAULT '',
    after_status TEXT NOT NULL DEFAULT '',
    changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_visa_status_changes_changed ON visa_status_changes (changed_at);
CREATE INDEX IF NOT EXISTS idx_visa_status_changes_registration ON visa_status_changes (registration_id);

CREATE OR REPLACE FUNCTION visa_status_change_log() RETURNS trigger AS $$
BEGIN
    INSERT INTO visa_status_changes (registration_id, before_status, after_status)
    VALUES (NEW.id, COALESCE(OLD.status, ''), COALESCE(NEW.status, ''));
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_visa_status_change ON visa_registrations;
CREATE TRIGGER trg_visa_status_change
    AFTER UPDATE OF status ON visa_registrations
    FOR EACH ROW WHEN (OLD.status IS DISTINCT FROM NEW.status)
    EXECUTE FUNCTION visa_status_change_log();

-- Bell: up to which visa_status_changes.id each user has opened the bell.
CREATE TABLE IF NOT EXISTS web_notice_state (
    username TEXT PRIMARY KEY,
    last_change_id BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Nhắc việc (/web, button next to the bell): one row per reminder of a web user. Ticked
-- (done_at set) = shown struck through that day, deleted from the next day (Vietnam time);
-- not ticked = kept and shown until deleted.
CREATE TABLE IF NOT EXISTS web_todos (
    id BIGSERIAL PRIMARY KEY,
    username TEXT NOT NULL,
    text TEXT NOT NULL,
    done_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_web_todos_username ON web_todos (username);
-- who wrote the reminder: the user, or the ADMIN who pushed it to them ('' = the user)
ALTER TABLE web_todos ADD COLUMN IF NOT EXISTS created_by TEXT NOT NULL DEFAULT '';

-- Gắn sao (tab Quản trị, database/crud/web_star.py): each web user stars records for themselves.
-- last_change_id = up to which visa_status_changes.id the popup was seen ("Đã xem"); set to the
-- newest change when starring, so only changes after starring pop up.
CREATE TABLE IF NOT EXISTS web_stars (
    username TEXT NOT NULL,
    registration_id BIGINT NOT NULL,
    last_change_id BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (username, registration_id)
);
CREATE INDEX IF NOT EXISTS idx_web_stars_registration ON web_stars (registration_id);

-- Xoá thư mục R2 (/web, database/crud/web_r2_delete.py): who deleted which folder of which house.
-- Only the 3 newest deletions are kept per passport number (per house + folder when there is none).
CREATE TABLE IF NOT EXISTS web_r2_deletes (
    id BIGSERIAL PRIMARY KEY,
    username TEXT NOT NULL,
    staff_code TEXT NOT NULL DEFAULT '',
    house TEXT NOT NULL,
    prefix TEXT NOT NULL,
    passport_number TEXT NOT NULL DEFAULT '',
    files INTEGER NOT NULL DEFAULT 0,
    bytes BIGINT NOT NULL DEFAULT 0,
    deleted_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_web_r2_deletes_passport ON web_r2_deletes (passport_number);

-- Hong Kong (/run-hk, database/crud/hk_application.py, docs/hk_spec.md 9.3): one row per real run.
-- status: draft (n8n read the customer, no real run yet) / saved (refNo from ImmD, valid 14 days) / error / submitted.
-- payload_json = case JSON (no file bytes).
CREATE TABLE IF NOT EXISTS hk_applications (
    id BIGSERIAL PRIMARY KEY,
    job_id TEXT NOT NULL DEFAULT '',
    house TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL DEFAULT '',
    passport_no TEXT NOT NULL,
    full_name TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    dob TEXT NOT NULL DEFAULT '',
    passport_expiry TEXT NOT NULL DEFAULT '',
    trn TEXT NOT NULL DEFAULT '',
    ern TEXT NOT NULL DEFAULT '',
    ref_no TEXT NOT NULL DEFAULT '',
    save_expired_at TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'saved',
    error TEXT NOT NULL DEFAULT '',
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_hk_applications_passport ON hk_applications (passport_no);
CREATE INDEX IF NOT EXISTS idx_hk_applications_ref ON hk_applications (ref_no);

-- HK classify jobs (docs/hk_spec.md HK-F3): files staged on R2 under prefix, n8n classifies + reads them.
CREATE TABLE IF NOT EXISTS hk_jobs (
    job_id TEXT PRIMARY KEY,
    created_by TEXT NOT NULL DEFAULT '',
    house TEXT NOT NULL DEFAULT '',
    folder TEXT NOT NULL DEFAULT '',
    prefix TEXT NOT NULL DEFAULT '',
    draft_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    uploaded_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    status TEXT NOT NULL DEFAULT 'uploading',
    steps_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    result_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    error TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_hk_jobs_user ON hk_jobs (created_by, created_at DESC);
