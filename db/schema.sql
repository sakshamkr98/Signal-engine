-- Core table storing every scored signal (including low-scoring "dropped" URLs for deduplication)
CREATE TABLE IF NOT EXISTS items (
    id BIGSERIAL PRIMARY KEY,
    url TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    source TEXT NOT NULL,
    raw_text TEXT,
    published_at TIMESTAMPTZ,
    score INTEGER,
    category TEXT,
    has_code BOOLEAN DEFAULT FALSE,
    one_line_takeaway TEXT,
    why_it_matters TEXT,
    matched_tags TEXT[] DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'digest', -- 'instant' | 'digest' | 'dropped'
    is_read BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Fast index for pulling recent seen URLs and unread items
CREATE INDEX IF NOT EXISTS idx_items_status_created ON items (status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_items_score ON items (score DESC);

-- Feedback table for Milestone 5 (Useful / Noise few-shot prompt tuning)
CREATE TABLE IF NOT EXISTS feedback (
    id BIGSERIAL PRIMARY KEY,
    item_id BIGINT NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    vote TEXT NOT NULL CHECK (vote IN ('useful', 'noise')),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_feedback_vote_created ON feedback (vote, created_at DESC);