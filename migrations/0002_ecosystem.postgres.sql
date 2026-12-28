-- MIZAN OS ecosystem integration (pilot): external case linkage + intake metadata.
ALTER TABLE cases ADD COLUMN IF NOT EXISTS external_system TEXT NOT NULL DEFAULT '';
ALTER TABLE cases ADD COLUMN IF NOT EXISTS external_case_id TEXT NOT NULL DEFAULT '';
ALTER TABLE cases ADD COLUMN IF NOT EXISTS case_type TEXT NOT NULL DEFAULT 'general';
ALTER TABLE cases ADD COLUMN IF NOT EXISTS priority TEXT NOT NULL DEFAULT 'normal';
ALTER TABLE cases ADD COLUMN IF NOT EXISTS assigned_to TEXT NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS idx_cases_external ON cases(external_system, external_case_id);
CREATE INDEX IF NOT EXISTS idx_cases_priority ON cases(priority, status);
