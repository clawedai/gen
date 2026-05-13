-- =====================================================
-- WAR ROOM — Multi-tenant CRM Schema
-- Hierarchy: Org → Account → Project → Deal
-- =====================================================

-- ── ORGS ──────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS orgs (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  name        TEXT NOT NULL,
  slug        TEXT UNIQUE NOT NULL,
  industry    TEXT,
  website     TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ── ACCOUNTS ───────────────────────────────────────────────────────────────
-- Email, Instagram, LinkedIn, etc. used for scraping/outreach
CREATE TABLE IF NOT EXISTS accounts (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  org_id      UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
  platform    TEXT NOT NULL CHECK (platform IN ('instagram', 'linkedin', 'email', 'twitter', 'apollo', 'other')),
  handle      TEXT,         -- @username or email address
  cookie_json JSONB,        -- session cookies for scraping
  is_active   BOOLEAN NOT NULL DEFAULT true,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ── PROJECTS ─────────────────────────────────────────────────────────────
-- A campaign or client engagement inside an org
CREATE TABLE IF NOT EXISTS projects (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  org_id      UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
  name        TEXT NOT NULL,
  description TEXT,
  icp_h1      TEXT,  -- H1 ICP description
  icp_h2      TEXT,  -- H2 ICP description
  icp_h3      TEXT,  -- H3 ICP description
  is_active   BOOLEAN NOT NULL DEFAULT true,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ── DEALS ────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS deals (
  id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  org_id              UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
  project_id           UUID REFERENCES projects(id) ON DELETE SET NULL,
  account_id          UUID REFERENCES accounts(id) ON DELETE SET NULL,

  -- Prospect info
  company_name         TEXT NOT NULL,
  contact_name         TEXT,
  contact_email        TEXT,
  instagram_handle     TEXT,
  domain              TEXT,
  linkedin_url         TEXT,
  phone               TEXT,

  -- Deal info
  deal_value_gbp      INTEGER NOT NULL DEFAULT 0,
  icp_tier            TEXT NOT NULL CHECK (icp_tier IN ('H1','H2','H3')) DEFAULT 'H3',
  stage               TEXT NOT NULL CHECK (stage IN ('New','Working','Nurture','Opportunity','Negotiation','Booked')) DEFAULT 'New',
  stage_changed_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),

  -- Scoring
  desp_score           REAL DEFAULT 0,
  int_score           REAL DEFAULT 0,
  combined_score      REAL DEFAULT 0,

  -- Source
  source              TEXT DEFAULT 'manual',
  scraped_at          TIMESTAMPTZ,

  -- Tracking
  days_in_stage       INTEGER NOT NULL DEFAULT 0,
  last_activity_at    TIMESTAMPTZ,
  next_action         TEXT,
  notes              TEXT,

  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ── DEAL ACTIVITIES ───────────────────────────────────────────────────────
-- Email sent, call made, stage moved, note added
CREATE TABLE IF NOT EXISTS deal_activities (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  deal_id     UUID NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
  type        TEXT NOT NULL CHECK (type IN ('email_sent','email_reply','call','linkedin_dm','instagram_dm','stage_change','note','meeting_booked')),
  description TEXT,
  metadata    JSONB DEFAULT '{}',
  created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ── SEQUENCES ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS sequences (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  org_id      UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
  project_id  UUID REFERENCES projects(id) ON DELETE SET NULL,
  name        TEXT NOT NULL,
  channel     TEXT NOT NULL CHECK (channel IN ('email','instagram','linkedin','facebook','reddit','cold_call','multi')),
  status      TEXT NOT NULL CHECK (status IN ('draft','active','paused','completed')) DEFAULT 'draft',
  icp_target  TEXT CHECK (icp_target IN ('H1','H2','H3','all')) DEFAULT 'all',
  created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ── SEQUENCE STEPS ────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS sequence_steps (
  id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  sequence_id     UUID NOT NULL REFERENCES sequences(id) ON DELETE CASCADE,
  step_order      INTEGER NOT NULL,
  step_type       TEXT NOT NULL CHECK (step_type IN ('email','wait','linkedin_dm','instagram_dm','facebook_dm','reddit','cold_call','sms')),
  subject         TEXT,        -- for email
  body            TEXT,
  delay_days      INTEGER DEFAULT 0,
  delay_hours     INTEGER DEFAULT 0,
  is_active       BOOLEAN NOT NULL DEFAULT true,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ── SEQUENCE ENROLLMENTS ─────────────────────────────────────────────────
-- Which deals are enrolled in which sequence
CREATE TABLE IF NOT EXISTS sequence_enrollments (
  id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  sequence_id     UUID NOT NULL REFERENCES sequences(id) ON DELETE CASCADE,
  deal_id         UUID NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
  current_step    INTEGER NOT NULL DEFAULT 1,
  status          TEXT NOT NULL CHECK (status IN ('active','completed','bounced','stopped')) DEFAULT 'active',
  enrolled_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  completed_at    TIMESTAMPTZ,
  UNIQUE(sequence_id, deal_id)
);

-- ── SCRIPTS ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS scripts (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  org_id      UUID NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
  name        TEXT NOT NULL,
  category    TEXT NOT NULL CHECK (category IN ('cold_email','follow_up','linkedin','instagram','facebook','reddit','discovery_call','cold_call','objection_handling')),
  body        TEXT NOT NULL,
  subject     TEXT,           -- for email scripts
  channel     TEXT,
  tags        TEXT[] DEFAULT '{}',
  is_active   BOOLEAN NOT NULL DEFAULT true,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ── AUTO-UPDATE TRIGGERS ──────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION update_stage_changed()
RETURNS TRIGGER AS $$
BEGIN
  IF OLD.stage IS DISTINCT FROM NEW.stage THEN
    NEW.stage_changed_at = NOW();
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply triggers
FOR tbl IN ARRAY['accounts','projects','deals','sequences','scripts'] LOOP
  EXECUTE format('DROP TRIGGER IF EXISTS update_%s_updated_at ON %s', tbl, tbl);
  EXECUTE format('CREATE TRIGGER update_%s_updated_at BEFORE UPDATE ON %s FOR EACH ROW EXECUTE FUNCTION update_updated_at()', tbl, tbl);
END LOOP;

DROP TRIGGER IF EXISTS update_deals_stage_changed ON deals;
CREATE TRIGGER update_deals_stage_changed
  BEFORE UPDATE ON deals
  FOR EACH ROW EXECUTE FUNCTION update_stage_changed();

-- ── INDEXES ────────────────────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_accounts_org_id        ON accounts(org_id);
CREATE INDEX IF NOT EXISTS idx_projects_org_id         ON projects(org_id);
CREATE INDEX IF NOT EXISTS idx_deals_org_id            ON deals(org_id);
CREATE INDEX IF NOT EXISTS idx_deals_project_id         ON deals(project_id);
CREATE INDEX IF NOT EXISTS idx_deals_icp_tier          ON deals(icp_tier);
CREATE INDEX IF NOT EXISTS idx_deals_stage             ON deals(stage);
CREATE INDEX IF NOT EXISTS idx_deals_created_at        ON deals(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_deals_instagram_handle   ON deals(instagram_handle);
CREATE INDEX IF NOT EXISTS idx_deal_activities_deal_id ON deal_activities(deal_id);
CREATE INDEX IF NOT EXISTS idx_seq_enrollments_seq_id  ON sequence_enrollments(sequence_id);
CREATE INDEX IF NOT EXISTS idx_seq_enrollments_deal_id ON sequence_enrollments(deal_id);

-- ── RLS ───────────────────────────────────────────────────────────────────
ALTER TABLE orgs              ENABLE ROW LEVEL SECURITY;
ALTER TABLE accounts          ENABLE ROW LEVEL SECURITY;
ALTER TABLE projects         ENABLE ROW LEVEL SECURITY;
ALTER TABLE deals            ENABLE ROW LEVEL SECURITY;
ALTER TABLE deal_activities  ENABLE ROW LEVEL SECURITY;
ALTER TABLE sequences        ENABLE ROW LEVEL SECURITY;
ALTER TABLE sequence_steps   ENABLE ROW LEVEL SECURITY;
ALTER TABLE sequence_enrollments ENABLE ROW LEVEL SECURITY;
ALTER TABLE scripts          ENABLE ROW LEVEL SECURITY;

-- Allow full access for now (add auth filtering later per org)
FOR tbl IN ARRAY['orgs','accounts','projects','deals','deal_activities','sequences','sequence_steps','sequence_enrollments','scripts'] LOOP
  EXECUTE format('DROP POLICY IF EXISTS allow_all_%s ON %s', tbl, tbl);
  EXECUTE format('CREATE POLICY allow_all_%s ON %s FOR ALL USING (true) WITH CHECK (true)', tbl, tbl);
END LOOP;

-- Grant
GRANT ALL ON ALL TABLES IN SCHEMA public TO authenticated, anon;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO authenticated, anon;

SELECT 'War Room schema ready!' as status;
