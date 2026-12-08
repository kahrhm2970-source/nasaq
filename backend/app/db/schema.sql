-- Nasaq review schema (SQLite). For synthetic fixtures and reviewed public-source records only;
-- NOT for real user or personal data. Fit scores live ONLY in results_matching (never on providers).
-- Schema version 2: canonical catalog status, per-record provenance, user preference vs agent strategy.
PRAGMA foreign_keys = ON;

CREATE TABLE schema_meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE services (
  code TEXT PRIMARY KEY,
  label_ar TEXT NOT NULL,
  sector TEXT,
  status TEXT NOT NULL DEFAULT 'approved'
    CHECK (status IN ('approved','proposed_extension','legacy_synthetic'))
);

CREATE TABLE projects (
  id TEXT PRIMARY KEY,
  description_ar TEXT NOT NULL,
  project_type TEXT,
  tags_type_project TEXT NOT NULL DEFAULT '[]',          -- JSON list
  city TEXT,
  budget_sar REAL CHECK (budget_sar IS NULL OR budget_sar >= 0),
  deadline_days INTEGER CHECK (deadline_days IS NULL OR deadline_days >= 0),
  start_in_days INTEGER CHECK (start_in_days IS NULL OR start_in_days >= 0),
  start_month TEXT,                                       -- Gregorian YYYY-MM when no day was specified
  mode_matching TEXT CHECK (mode_matching IS NULL OR mode_matching IN ('level_project','level_service')),
                                                          -- legacy fixture field; the agent now records the actual mode per run
  user_delivery_preference TEXT CHECK (user_delivery_preference IS NULL
    OR user_delivery_preference IN ('end_to_end','specialists')),  -- only when the user stated it
  required_provider_type TEXT CHECK (required_provider_type IS NULL
    OR required_provider_type IN ('company','freelancer')),       -- hard constraint, only when stated
  required_provider_type_quote TEXT,                              -- the user's words that state it
  unmapped_requirements_json TEXT NOT NULL DEFAULT '[]',          -- JSON [{text, status}] requests outside the catalog
  clarifying_question TEXT,                                       -- the agent's open question at analysis time
  created_at TEXT NOT NULL
);

CREATE TABLE requirements_project (
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  service_code TEXT NOT NULL REFERENCES services(code),
  origin TEXT NOT NULL DEFAULT 'explicit' CHECK (origin IN ('explicit','inferred')),
  state TEXT NOT NULL DEFAULT 'proposed' CHECK (state IN ('proposed','confirmed','completed','excluded','conditional')),
  note TEXT NOT NULL DEFAULT '',
  evidence_quote TEXT,
  PRIMARY KEY (project_id, service_code)
);

CREATE TABLE providers (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  city TEXT,                                              -- NULL = not established by the source
  model_delivery TEXT NOT NULL CHECK (model_delivery IN ('end_to_end','specialist','unknown')),
  price_min_sar REAL,                                     -- NULL = unknown
  available_from_days INTEGER,                            -- NULL = unknown
  lead_time_days INTEGER,                                 -- NULL = unknown
  tags_json TEXT NOT NULL DEFAULT '[]',                   -- JSON list of project-type tags
  provider_type TEXT CHECK (provider_type IS NULL OR provider_type IN ('company','freelancer')),
  price_status TEXT,                                      -- e.g. quote_required; NULL = not recorded
  availability_status TEXT,                               -- e.g. unknown; NULL = not recorded
  is_synthetic_demo INTEGER NOT NULL DEFAULT 1,
  source_kind TEXT NOT NULL DEFAULT 'synthetic_fixture'
    CHECK (source_kind IN ('synthetic_fixture','public_source')),
  source_url TEXT,
  verification TEXT                                       -- e.g. self_reported; never "verified" without evidence
);

CREATE TABLE services_provider (
  provider_id TEXT NOT NULL REFERENCES providers(id) ON DELETE CASCADE,
  service_code TEXT NOT NULL REFERENCES services(code),
  PRIMARY KEY (provider_id, service_code)
);

CREATE TABLE areas_service_provider (
  provider_id TEXT NOT NULL REFERENCES providers(id) ON DELETE CASCADE,
  city TEXT NOT NULL,
  PRIMARY KEY (provider_id, city)
);

CREATE TABLE types_project_provider (
  provider_id TEXT NOT NULL REFERENCES providers(id) ON DELETE CASCADE,
  project_type TEXT NOT NULL,
  PRIMARY KEY (provider_id, project_type)
);

CREATE TABLE projects_portfolio (
  id TEXT PRIMARY KEY,
  provider_id TEXT NOT NULL REFERENCES providers(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  project_type TEXT NOT NULL,
  delivery TEXT NOT NULL,                                 -- end_to_end | specialist | unknown (not proven)
  year INTEGER,
  scope_ar TEXT,
  is_synthetic_demo INTEGER NOT NULL DEFAULT 1,
  source_url TEXT,
  verification TEXT
);

CREATE TABLE services_portfolio (
  portfolio_id TEXT NOT NULL REFERENCES projects_portfolio(id) ON DELETE CASCADE,
  service_code TEXT NOT NULL REFERENCES services(code),
  PRIMARY KEY (portfolio_id, service_code)
);

CREATE TABLE runs_matching (
  run_id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  status_run TEXT NOT NULL CHECK (status_run IN
    ('running','completed','partial_results','no_suitable_match','needs_input','failed')),
  mode_matching TEXT,                                     -- actual mode used by the agent (NULL if none was reached)
  started_at TEXT NOT NULL,
  finished_at TEXT,
  stop_reason_ar TEXT,
  is_simulated INTEGER NOT NULL DEFAULT 0,
  summary_json TEXT,                                      -- confirmed requirements, strategy, data flags
  error_json TEXT
);

CREATE TABLE events_agent (
  run_id TEXT NOT NULL REFERENCES runs_matching(run_id) ON DELETE CASCADE,
  sequence INTEGER NOT NULL,
  event_type TEXT NOT NULL,
  tool_name TEXT,
  summary_ar TEXT NOT NULL,
  reason_summary_ar TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL,
  is_simulated INTEGER NOT NULL,
  timestamp TEXT NOT NULL,
  PRIMARY KEY (run_id, sequence)
);

CREATE TABLE results_matching (
  run_id TEXT NOT NULL REFERENCES runs_matching(run_id) ON DELETE CASCADE,
  rank_order INTEGER NOT NULL,
  provider_id TEXT NOT NULL REFERENCES providers(id),
  recommendation_type TEXT NOT NULL CHECK (recommendation_type IN ('primary','alternative')),
  target_service_code TEXT REFERENCES services(code),
  technical_fit_score REAL,
  payload_json TEXT NOT NULL,
  PRIMARY KEY (run_id, rank_order)
);

CREATE INDEX idx_services_provider_code ON services_provider(service_code);
CREATE INDEX idx_portfolio_provider ON projects_portfolio(provider_id);
CREATE INDEX idx_events_run ON events_agent(run_id);
