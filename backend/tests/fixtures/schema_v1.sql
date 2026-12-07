-- CulturaMatch demo schema (SQLite). Derived from the JSON demo data; NOT for real user data.
-- Tables follow Backend guide section 3. Fit scores live ONLY in results_matching (never on providers).
PRAGMA foreign_keys = ON;

CREATE TABLE services (
  code TEXT PRIMARY KEY,
  label_ar TEXT NOT NULL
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
  city TEXT,
  model_delivery TEXT NOT NULL CHECK (model_delivery IN ('end_to_end','specialist','unknown')),
  price_min_sar REAL,                                     -- NULL = unknown
  available_from_days INTEGER,                            -- NULL = unknown
  lead_time_days INTEGER,                                 -- NULL = unknown
  tags_json TEXT NOT NULL DEFAULT '[]'                    -- JSON list (team addition: provider tags)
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
  delivery TEXT NOT NULL,
  year INTEGER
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
  mode_matching TEXT,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  stop_reason_ar TEXT,
  is_simulated INTEGER NOT NULL DEFAULT 0,
  summary_json TEXT,                                      -- confirmed requirements + notes snapshot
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
