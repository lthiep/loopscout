alter table public.saved_routes
  add column if not exists generation_id varchar(36) not null default 'legacy',
  add column if not exists distance_quality varchar(16) not null default 'acceptable',
  add column if not exists requested_preferences jsonb not null default '{}'::jsonb,
  add column if not exists applied_preferences jsonb not null default '{}'::jsonb,
  add column if not exists preferences_relaxed boolean not null default false;
