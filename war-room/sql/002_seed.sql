-- =====================================================
-- WAR ROOM — Seed Data
-- Creates Speed Agency org, accounts, and projects
-- Run AFTER 001_schema.sql
-- =====================================================

-- Speed Agency org
INSERT INTO orgs (id, name, slug, industry) VALUES
  ('00000000-0000-0000-0000-000000000001', 'Speed Agency', 'speed-agency', 'B2B Sales Intelligence')
ON CONFLICT (slug) DO NOTHING;

-- Instagram account (sp33d4sales)
INSERT INTO accounts (id, org_id, platform, handle, is_active) VALUES
  ('00000000-0000-0000-0000-000000000010',
   '00000000-0000-0000-0000-000000000001',
   'instagram',
   '@sp33d4sales',
   true)
ON CONFLICT DO NOTHING;

-- Email Scraping Project
INSERT INTO projects (id, org_id, name, description, is_active) VALUES
  ('00000000-0000-0000-0000-000000000020',
   '00000000-0000-0000-0000-000000000001',
   'Email Scraping Pipeline',
   'Prospects scraped from Instagram bio links and email discovery. DESP-scored and tiered into H1/H2/H3 ICP.',
   true)
ON CONFLICT DO NOTHING;

SELECT 'Seed data ready!' as status;
