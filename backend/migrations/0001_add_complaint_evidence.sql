ALTER TABLE violations
    ADD COLUMN IF NOT EXISTS license_plate VARCHAR(20),
    ADD COLUMN IF NOT EXISTS evidence_image BYTEA,
    ADD COLUMN IF NOT EXISTS evidence_image_mime_type VARCHAR(32);
