create extension if not exists pgcrypto;

insert into storage.buckets (id, name, public)
values ('travel-exports', 'travel-exports', true)
on conflict (id) do update
set public = excluded.public;

create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create table if not exists public.auth_users (
  id uuid primary key default gen_random_uuid(),
  username text not null unique,
  password_hash text not null,
  nickname text,
  avatar_url text,
  disabled boolean not null default false,
  last_login_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.auth_sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.auth_users(id) on delete cascade,
  token_hash text not null unique,
  expires_at timestamptz not null,
  revoked_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.profiles (
  id uuid primary key,
  nickname text,
  avatar_url text,
  gender text,
  age_range text,
  home_city text,
  default_departure_city text,
  preferences jsonb not null default '[]'::jsonb,
  dietary_restrictions jsonb not null default '[]'::jsonb,
  budget_habit text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.travel_companions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  name text not null,
  relation text,
  preferences jsonb not null default '[]'::jsonb,
  restrictions jsonb not null default '[]'::jsonb,
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.trips (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null,
  title text not null,
  destination text not null,
  departure_city text,
  start_date date not null,
  end_date date not null,
  traveler_count integer not null default 1 check (traveler_count > 0),
  budget_total numeric(12, 2),
  status text not null default 'draft' check (status in ('draft','planning','active','completed','archived')),
  style_tags jsonb not null default '[]'::jsonb,
  pace text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check (end_date >= start_date)
);

create table if not exists public.itinerary_days (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  date date not null,
  day_index integer not null check (day_index > 0),
  summary text,
  estimated_cost numeric(12, 2),
  estimated_distance numeric(10, 2),
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (trip_id, day_index)
);

create table if not exists public.itinerary_items (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  day_id uuid not null references public.itinerary_days(id) on delete cascade,
  title text not null,
  type text not null default 'other',
  address text,
  latitude double precision,
  longitude double precision,
  start_time time,
  end_time time,
  estimated_duration integer,
  estimated_cost numeric(12, 2),
  transport_to_next jsonb,
  source text not null default 'manual',
  notes text,
  tags jsonb not null default '[]'::jsonb,
  sort_order integer not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.expenses (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  user_id uuid not null,
  amount numeric(12, 2) not null check (amount > 0),
  currency text not null default 'CNY',
  category text not null default 'other',
  paid_by uuid,
  participants jsonb not null default '[]'::jsonb,
  split_rule text not null default 'equal',
  split_detail jsonb,
  occurred_at timestamptz not null default now(),
  note text,
  source text not null default 'manual',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.imported_contents (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  platform text not null,
  source_url text,
  raw_text text,
  extracted_places jsonb not null default '[]'::jsonb,
  extracted_tips jsonb not null default '[]'::jsonb,
  credibility_notes jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.agent_memories (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  memory_type text not null,
  content jsonb not null,
  confidence numeric(4, 3) not null default 0.7 check (confidence >= 0 and confidence <= 1),
  source text not null default 'user',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.trip_collaborators (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  user_id text,
  role text not null default 'member' check (role in ('member','manager','owner')),
  permission text not null default 'view' check (permission in ('view','comment','expense','edit','admin')),
  invited_at timestamptz not null default now(),
  accepted_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.trip_versions (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  version_number integer not null,
  title text not null,
  reason text,
  snapshot jsonb not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (trip_id, version_number)
);

create table if not exists public.trip_comments (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  user_id uuid not null,
  body text not null,
  target_type text,
  target_id uuid,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.share_links (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  token text not null unique,
  permission text not null default 'view',
  expires_at timestamptz,
  created_by uuid not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.sync_events (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  user_id uuid not null,
  entity_type text not null,
  entity_id uuid not null,
  operation text not null check (operation in ('create','update','delete')),
  payload jsonb not null,
  client_event_id text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.export_jobs (
  id uuid primary key default gen_random_uuid(),
  trip_id uuid not null references public.trips(id) on delete cascade,
  user_id uuid not null,
  export_type text not null,
  status text not null default 'running' check (status in ('running','completed','failed')),
  title text,
  file_url text,
  content text,
  error text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create or replace function public.trip_has_access(target_trip_id uuid)
returns boolean
language sql
security definer
set search_path = public
as $$
  select exists (
    select 1 from public.trips t where t.id = target_trip_id and t.owner_id = auth.uid()
  ) or exists (
    select 1 from public.trip_collaborators c
    where c.trip_id = target_trip_id
      and c.user_id = auth.uid()
      and c.permission in ('view','comment','expense','edit','admin')
  );
$$;

create or replace function public.trip_can_edit(target_trip_id uuid)
returns boolean
language sql
security definer
set search_path = public
as $$
  select exists (
    select 1 from public.trips t where t.id = target_trip_id and t.owner_id = auth.uid()
  ) or exists (
    select 1 from public.trip_collaborators c
    where c.trip_id = target_trip_id
      and c.user_id = auth.uid()
      and c.permission in ('edit','admin')
  );
$$;

create or replace function public.trip_can_record_expense(target_trip_id uuid)
returns boolean
language sql
security definer
set search_path = public
as $$
  select exists (
    select 1 from public.trips t where t.id = target_trip_id and t.owner_id = auth.uid()
  ) or exists (
    select 1 from public.trip_collaborators c
    where c.trip_id = target_trip_id
      and c.user_id = auth.uid()
      and c.permission in ('expense','edit','admin')
  );
$$;

do $$
declare
  table_name text;
begin
  foreach table_name in array array[
    'auth_users','auth_sessions','profiles','travel_companions','trips',
    'itinerary_days','itinerary_items','expenses','imported_contents',
    'agent_memories','trip_collaborators','trip_versions','trip_comments',
    'share_links','sync_events','export_jobs'
  ]
  loop
    execute format('alter table public.%I enable row level security', table_name);
    execute format('drop trigger if exists set_%I_updated_at on public.%I', table_name, table_name);
    execute format(
      'create trigger set_%I_updated_at before update on public.%I for each row execute function public.set_updated_at()',
      table_name,
      table_name
    );
  end loop;
end $$;

drop policy if exists auth_users_no_direct_access on public.auth_users;
create policy auth_users_no_direct_access on public.auth_users
for all using (false) with check (false);

drop policy if exists auth_sessions_no_direct_access on public.auth_sessions;
create policy auth_sessions_no_direct_access on public.auth_sessions
for all using (false) with check (false);

drop policy if exists profiles_owner_all on public.profiles;
create policy profiles_owner_all on public.profiles
for all using (id = auth.uid()) with check (id = auth.uid());

drop policy if exists companions_owner_all on public.travel_companions;
create policy companions_owner_all on public.travel_companions
for all using (user_id = auth.uid()) with check (user_id = auth.uid());

drop policy if exists memories_owner_all on public.agent_memories;
create policy memories_owner_all on public.agent_memories
for all using (user_id = auth.uid()) with check (user_id = auth.uid());

drop policy if exists trips_select_access on public.trips;
create policy trips_select_access on public.trips
for select using (owner_id = auth.uid() or public.trip_has_access(id));

drop policy if exists trips_owner_insert on public.trips;
create policy trips_owner_insert on public.trips
for insert with check (owner_id = auth.uid());

drop policy if exists trips_owner_or_editor_update on public.trips;
create policy trips_owner_or_editor_update on public.trips
for update using (owner_id = auth.uid() or public.trip_can_edit(id))
with check (owner_id = auth.uid() or public.trip_can_edit(id));

drop policy if exists trip_child_select_access on public.itinerary_days;
create policy trip_child_select_access on public.itinerary_days
for select using (public.trip_has_access(trip_id));

drop policy if exists trip_child_write_edit on public.itinerary_days;
create policy trip_child_write_edit on public.itinerary_days
for all using (public.trip_can_edit(trip_id)) with check (public.trip_can_edit(trip_id));

drop policy if exists item_select_access on public.itinerary_items;
create policy item_select_access on public.itinerary_items
for select using (public.trip_has_access(trip_id));

drop policy if exists item_write_edit on public.itinerary_items;
create policy item_write_edit on public.itinerary_items
for all using (public.trip_can_edit(trip_id)) with check (public.trip_can_edit(trip_id));

drop policy if exists expenses_select_access on public.expenses;
create policy expenses_select_access on public.expenses
for select using (public.trip_has_access(trip_id));

drop policy if exists expenses_write_allowed on public.expenses;
create policy expenses_write_allowed on public.expenses
for all using (public.trip_can_record_expense(trip_id)) with check (public.trip_can_record_expense(trip_id));

drop policy if exists imports_select_access on public.imported_contents;
create policy imports_select_access on public.imported_contents
for select using (public.trip_has_access(trip_id));

drop policy if exists imports_write_edit on public.imported_contents;
create policy imports_write_edit on public.imported_contents
for all using (public.trip_can_edit(trip_id)) with check (public.trip_can_edit(trip_id));

drop policy if exists collaborators_select_access on public.trip_collaborators;
create policy collaborators_select_access on public.trip_collaborators
for select using (public.trip_has_access(trip_id));

drop policy if exists collaborators_admin_write on public.trip_collaborators;
create policy collaborators_admin_write on public.trip_collaborators
for all using (public.trip_can_edit(trip_id)) with check (public.trip_can_edit(trip_id));

drop policy if exists versions_select_access on public.trip_versions;
create policy versions_select_access on public.trip_versions
for select using (public.trip_has_access(trip_id));

drop policy if exists versions_write_edit on public.trip_versions;
create policy versions_write_edit on public.trip_versions
for all using (public.trip_can_edit(trip_id)) with check (public.trip_can_edit(trip_id));

drop policy if exists comments_select_access on public.trip_comments;
create policy comments_select_access on public.trip_comments
for select using (public.trip_has_access(trip_id));

drop policy if exists comments_insert_access on public.trip_comments;
create policy comments_insert_access on public.trip_comments
for insert with check (public.trip_has_access(trip_id) and user_id = auth.uid());

drop policy if exists share_links_admin_all on public.share_links;
create policy share_links_admin_all on public.share_links
for all using (public.trip_can_edit(trip_id)) with check (public.trip_can_edit(trip_id));

drop policy if exists sync_events_select_access on public.sync_events;
create policy sync_events_select_access on public.sync_events
for select using (public.trip_has_access(trip_id));

drop policy if exists sync_events_insert_edit on public.sync_events;
create policy sync_events_insert_edit on public.sync_events
for insert with check (public.trip_can_edit(trip_id) and user_id = auth.uid());

drop policy if exists export_jobs_owner_all on public.export_jobs;
create policy export_jobs_owner_all on public.export_jobs
for all using (user_id = auth.uid() and public.trip_has_access(trip_id))
with check (user_id = auth.uid() and public.trip_has_access(trip_id));

create index if not exists idx_trips_owner on public.trips(owner_id);
create index if not exists idx_auth_users_username on public.auth_users(username);
create index if not exists idx_auth_sessions_token_hash on public.auth_sessions(token_hash);
create index if not exists idx_auth_sessions_user on public.auth_sessions(user_id);
create index if not exists idx_itinerary_days_trip on public.itinerary_days(trip_id);
create index if not exists idx_itinerary_items_trip_day on public.itinerary_items(trip_id, day_id);
create index if not exists idx_expenses_trip on public.expenses(trip_id);
create index if not exists idx_collaborators_trip_user on public.trip_collaborators(trip_id, user_id);
create index if not exists idx_sync_events_trip_created on public.sync_events(trip_id, created_at);
