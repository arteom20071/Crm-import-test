CREATE TABLE IF NOT EXISTS leads (
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    visit_id TEXT,
    PRIMARY KEY (source, external_id)
);

CREATE TABLE IF NOT EXISTS visits (
    visit_id TEXT PRIMARY KEY NOT NULL,
    occurred_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bookings (
    booking_id TEXT PRIMARY KEY NOT NULL,
    lead_source TEXT NOT NULL,
    lead_id TEXT NOT NULL,
    house_nights INTEGER NOT NULL CHECK (house_nights > 0),
    occurred_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id TEXT PRIMARY KEY NOT NULL,
    booking_id TEXT NOT NULL,
    occurred_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cancellations (
    booking_id TEXT PRIMARY KEY NOT NULL,
    occurred_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_leads_date
    ON leads(occurred_at);

CREATE INDEX IF NOT EXISTS idx_payments_booking_date
    ON payments(booking_id, occurred_at);

CREATE VIEW IF NOT EXISTS leads_with_visits AS
SELECT l.source, l.external_id, l.occurred_at, l.visit_id,
       v.occurred_at AS visit_occurred_at
FROM leads l
LEFT JOIN visits v ON v.visit_id = l.visit_id;
