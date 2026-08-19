create extension if not exists pgcrypto;

create table if not exists public.saved_routes (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  name varchar(120) not null,
  activity varchar(24) not null check (activity in ('running', 'road_biking')),
  start_label varchar(240),
  start_lat double precision not null,
  start_lon double precision not null,
  requested_distance_m integer not null,
  actual_distance_m integer not null,
  duration_s integer not null,
  ascent_m double precision not null default 0,
  descent_m double precision not null default 0,
  surface_preference varchar(24) not null,
  hill_preference varchar(24) not null,
  geometry jsonb not null,
  handoff_waypoints jsonb not null default '[]'::jsonb,
  instructions jsonb not null default '[]'::jsonb,
  surface_breakdown jsonb not null default '{}'::jsonb,
  fit_score integer not null check (fit_score between 0 and 100),
  fit_reasons jsonb not null default '[]'::jsonb,
  warnings jsonb not null default '[]'::jsonb,
  share_enabled boolean not null default false,
  share_token_hash varchar(64) unique,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists saved_routes_user_created_idx
  on public.saved_routes (user_id, created_at desc);

alter table public.saved_routes enable row level security;

create policy "Owners can read saved routes"
  on public.saved_routes for select
  using (auth.uid() = user_id);

create policy "Owners can create saved routes"
  on public.saved_routes for insert
  with check (auth.uid() = user_id);

create policy "Owners can update saved routes"
  on public.saved_routes for update
  using (auth.uid() = user_id)
  with check (auth.uid() = user_id);

create policy "Owners can delete saved routes"
  on public.saved_routes for delete
  using (auth.uid() = user_id);
