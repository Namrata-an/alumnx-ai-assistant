CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS conversations (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    visitor_id  uuid NOT NULL,
    title       text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
-- The user rates the whole chat once, not every reply.
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS feedback text CHECK (feedback IN ('happy', 'neutral', 'not_happy'));
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS feedback_comment text NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS conversations_visitor ON conversations (visitor_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS messages (
    id               bigserial PRIMARY KEY,
    conversation_id  uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role             text NOT NULL CHECK (role IN ('user', 'assistant')),
    content          text NOT NULL,
    jobs             jsonb NOT NULL DEFAULT '[]',
    created_at       timestamptz NOT NULL DEFAULT now(),
    -- The two columns below are used on assistant messages only.
    category         text,
    ai_sentiment     text CHECK (ai_sentiment IN ('happy', 'neutral', 'not_happy'))
);
-- False when the assistant did not have the information. Set together with category.
ALTER TABLE messages ADD COLUMN IF NOT EXISTS answered boolean;
-- One short sentence by the AI on why the user likely feels this way.
ALTER TABLE messages ADD COLUMN IF NOT EXISTS ai_reason text NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS messages_conversation ON messages (conversation_id, id);

-- One row per model call. message_id is the assistant reply the call belongs to.
CREATE TABLE IF NOT EXISTS llm_calls (
    id               bigserial PRIMARY KEY,
    conversation_id  uuid REFERENCES conversations(id) ON DELETE SET NULL,
    message_id       bigint REFERENCES messages(id) ON DELETE SET NULL,
    stage            text NOT NULL,
    model            text NOT NULL,
    input_tokens     integer NOT NULL,
    output_tokens    integer NOT NULL,
    cost_usd         double precision NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS llm_calls_message ON llm_calls (message_id);

-- Only text with personal details removed is stored. The original file never is.
CREATE TABLE IF NOT EXISTS resumes (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id  uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    clean_text       text NOT NULL,
    profile          jsonb,
    created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS chunks (
    hash       text PRIMARY KEY,
    heading    text NOT NULL,
    content    text NOT NULL,
    embedding  vector(768),
    search     tsvector GENERATED ALWAYS AS (to_tsvector('english', heading || ' ' || content)) STORED
);
