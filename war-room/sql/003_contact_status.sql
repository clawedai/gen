-- Add contact_status column to deals
-- unprocessed = hasn't been emailed yet (show in Unprocessed tab)
-- processed = has been emailed / moved to pipeline

ALTER TABLE deals ADD COLUMN IF NOT EXISTS contact_status TEXT NOT NULL DEFAULT 'unprocessed'
  CHECK (contact_status IN ('unprocessed', 'processed'));

-- Backfill: existing deals that have email activity are processed
UPDATE deals d SET contact_status = 'processed'
WHERE EXISTS (
  SELECT 1 FROM deal_activities da
  WHERE da.deal_id = d.id
  AND da.type IN ('email_sent', 'email_reply', 'linkedin_dm', 'instagram_dm', 'cold_call')
);

-- Existing deals with no activity stay unprocessed
-- (user can manually mark them processed via the UI)

-- Index for fast filtering
CREATE INDEX IF NOT EXISTS idx_deals_contact_status ON deals(contact_status);

SELECT 'contact_status migration ready!' as status;
