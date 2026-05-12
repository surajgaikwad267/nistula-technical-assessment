-- ============================================================
-- NISTULA UNIFIED MESSAGING PLATFORM — DATABASE SCHEMA
-- PostgreSQL
-- ============================================================

-- ─────────────────────────────────────────────
-- TABLE 1: guests
-- One record per guest across ALL channels.
-- Design decision: We use a single canonical guest record
-- and link external platform identifiers in a separate
-- channel_identities table. This lets us recognise the
-- same person whether they message from WhatsApp, Airbnb,
-- or Booking.com — without duplicating guest data.
-- ─────────────────────────────────────────────
CREATE TABLE guests (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name       TEXT NOT NULL,
    email           TEXT UNIQUE,
    phone           TEXT UNIQUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Stores per-platform IDs for the same guest
-- e.g. whatsapp:+919876543210, airbnb:user_abc123
CREATE TABLE guest_channel_identities (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    guest_id    UUID NOT NULL REFERENCES guests(id) ON DELETE CASCADE,
    channel     TEXT NOT NULL,   -- 'whatsapp', 'airbnb', 'booking_com', etc.
    external_id TEXT NOT NULL,   -- platform-specific identifier
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (channel, external_id)
);

-- ─────────────────────────────────────────────
-- TABLE 2: properties
-- Simple reference table for properties.
-- ─────────────────────────────────────────────
CREATE TABLE properties (
    id          TEXT PRIMARY KEY,           -- e.g. 'villa-b1'
    name        TEXT NOT NULL,
    location    TEXT,
    max_guests  INT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ─────────────────────────────────────────────
-- TABLE 3: reservations
-- Links guests to properties for a date range.
-- A guest can have multiple reservations.
-- ─────────────────────────────────────────────
CREATE TABLE reservations (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_ref     TEXT UNIQUE NOT NULL,       -- e.g. 'NIS-2024-0891'
    guest_id        UUID NOT NULL REFERENCES guests(id),
    property_id     TEXT NOT NULL REFERENCES properties(id),
    check_in        DATE NOT NULL,
    check_out       DATE NOT NULL,
    num_guests      INT NOT NULL DEFAULT 1,
    status          TEXT NOT NULL DEFAULT 'confirmed',
    -- status options: 'inquiry', 'confirmed', 'checked_in', 'checked_out', 'cancelled'
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ─────────────────────────────────────────────
-- TABLE 4: conversations
-- Groups related messages into a thread.
-- A conversation belongs to a guest and optionally
-- a reservation. One conversation per channel session.
-- ─────────────────────────────────────────────
CREATE TABLE conversations (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    guest_id        UUID NOT NULL REFERENCES guests(id),
    reservation_id  UUID REFERENCES reservations(id),  -- nullable for pre-booking enquiries
    property_id     TEXT REFERENCES properties(id),
    channel         TEXT NOT NULL,              -- 'whatsapp', 'booking_com', etc.
    status          TEXT NOT NULL DEFAULT 'open',
    -- status options: 'open', 'resolved', 'escalated'
    opened_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at     TIMESTAMPTZ
);

-- ─────────────────────────────────────────────
-- TABLE 5: messages
-- Every message across all channels in one table.
-- Both inbound (guest) and outbound (our reply).
-- ─────────────────────────────────────────────
CREATE TABLE messages (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id     UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    guest_id            UUID NOT NULL REFERENCES guests(id),
    source              TEXT NOT NULL,      -- channel: 'whatsapp', 'booking_com', etc.
    direction           TEXT NOT NULL,      -- 'inbound' (guest) or 'outbound' (us)
    message_text        TEXT NOT NULL,
    timestamp           TIMESTAMPTZ NOT NULL,

    -- AI metadata — only populated for inbound messages
    query_type          TEXT,
    -- query_type options: 'pre_sales_availability', 'pre_sales_pricing',
    -- 'post_sales_checkin', 'special_request', 'complaint', 'general_enquiry'

    ai_confidence_score NUMERIC(4, 3),      -- e.g. 0.912

    -- Tracks what happened to the AI draft
    draft_status        TEXT,
    -- draft_status options:
    --   'ai_drafted'     — AI generated a reply, awaiting review
    --   'agent_edited'   — agent modified the AI draft before sending
    --   'auto_sent'      — sent directly without human review
    --   'agent_sent'     — agent wrote or approved and sent manually
    --   'escalated'      — flagged for manager, not yet replied

    action_taken        TEXT,
    -- action_taken options: 'auto_send', 'agent_review', 'escalate'

    sent_at             TIMESTAMPTZ,        -- when the outbound reply was actually sent
    sent_by             TEXT,               -- 'system' or agent user ID

    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ─────────────────────────────────────────────
-- INDEXES — for query performance
-- ─────────────────────────────────────────────
CREATE INDEX idx_messages_conversation ON messages(conversation_id);
CREATE INDEX idx_messages_guest ON messages(guest_id);
CREATE INDEX idx_messages_query_type ON messages(query_type);
CREATE INDEX idx_messages_draft_status ON messages(draft_status);
CREATE INDEX idx_conversations_guest ON conversations(guest_id);
CREATE INDEX idx_conversations_reservation ON conversations(reservation_id);
CREATE INDEX idx_reservations_guest ON reservations(guest_id);
CREATE INDEX idx_guest_identities_guest ON guest_channel_identities(guest_id);

-- ============================================================
-- DESIGN DECISIONS — Notes
-- ============================================================
--
-- 1. guest_channel_identities (separate table):
--    The hardest design decision was guest identity resolution.
--    A guest on WhatsApp is identified by phone number.
--    The same guest on Airbnb has a platform user ID.
--    On Booking.com they have yet another reference.
--    Merging these into one guests row would require complex
--    matching logic. The solution: a separate lookup table that
--    maps (channel, external_id) → canonical guest_id.
--    When a new message arrives, we look up the channel identity.
--    If found, we link to the existing guest. If not, we create
--    a new guest and a new identity row. This supports future
--    manual merging of duplicate guest records too.
--
-- 2. messages table holds AI metadata directly:
--    Rather than a separate ai_logs table, we store confidence
--    score, query_type, draft_status, and action on the message
--    itself. This makes reporting simpler — one join to get
--    full message history with AI metadata. The tradeoff is
--    nullable columns for outbound messages, which is acceptable.
--
-- 3. conversations link to reservations optionally:
--    Pre-booking enquiries have no reservation yet. Making
--    reservation_id nullable lets us track these conversations
--    from the very first message, and link them to a reservation
--    later once a booking is made.
-- ============================================================
