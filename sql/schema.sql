PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS queues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    sla_target_mins REAL NOT NULL CHECK (sla_target_mins > 0)
);

CREATE TABLE IF NOT EXISTS agents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    handle TEXT NOT NULL UNIQUE,
    team TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id TEXT PRIMARY KEY,
    queue_id INTEGER NOT NULL REFERENCES queues(id),
    agent_id INTEGER NOT NULL REFERENCES agents(id),
    category TEXT NOT NULL,
    priority TEXT NOT NULL CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
    created_at TEXT NOT NULL,
    first_response_mins REAL NOT NULL CHECK (first_response_mins >= 0),
    triage_mins REAL NOT NULL CHECK (triage_mins >= 0),
    investigation_mins REAL NOT NULL CHECK (investigation_mins >= 0),
    resolution_mins REAL NOT NULL CHECK (resolution_mins >= 0),
    reopened INTEGER NOT NULL DEFAULT 0 CHECK (reopened IN (0, 1)),
    escalated INTEGER NOT NULL DEFAULT 0 CHECK (escalated IN (0, 1))
);

CREATE INDEX IF NOT EXISTS idx_tickets_queue ON tickets(queue_id);
CREATE INDEX IF NOT EXISTS idx_tickets_agent ON tickets(agent_id);
CREATE INDEX IF NOT EXISTS idx_tickets_category ON tickets(category);
CREATE INDEX IF NOT EXISTS idx_tickets_created ON tickets(created_at);

CREATE VIEW IF NOT EXISTS ticket_cycle_summary AS
SELECT
    t.ticket_id,
    q.name AS queue_name,
    q.sla_target_mins,
    a.handle AS agent_handle,
    a.team AS agent_team,
    t.category,
    t.priority,
    t.created_at,
    t.first_response_mins,
    t.triage_mins,
    t.investigation_mins,
    t.resolution_mins,
    ROUND(t.triage_mins + t.investigation_mins + t.resolution_mins, 2) AS total_cycle_mins,
    CASE
        WHEN (t.triage_mins + t.investigation_mins + t.resolution_mins) > q.sla_target_mins THEN 1
        ELSE 0
    END AS sla_breached,
    t.reopened,
    t.escalated
FROM tickets t
JOIN queues q ON q.id = t.queue_id
JOIN agents a ON a.id = t.agent_id;
