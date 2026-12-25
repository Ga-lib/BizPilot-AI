-- Safe to run more than once. The API applies it on its first database use.
create table if not exists users (
  id uuid primary key,
  email text not null unique,
  password_hash text not null,
  created_at timestamptz not null default now()
);

-- Only a SHA-256 digest of each session token is stored.
create table if not exists sessions (
  token_hash text primary key,
  user_id uuid not null references users(id) on delete cascade,
  expires_at timestamptz not null
);
create index if not exists sessions_user_idx on sessions(user_id);

create table if not exists organizations (
  id uuid primary key,
  name text not null check (char_length(btrim(name)) between 1 and 120),
  created_by uuid not null references users(id) on delete cascade,
  created_at timestamptz not null default now()
);
create index if not exists organizations_creator_idx on organizations(created_by);

create table if not exists organization_members (
  organization_id uuid not null references organizations(id) on delete cascade,
  user_id uuid not null references users(id) on delete cascade,
  role text not null check (role in ('owner', 'admin', 'analyst', 'viewer')),
  created_at timestamptz not null default now(),
  primary key (organization_id, user_id)
);
create index if not exists organization_members_user_idx on organization_members(user_id);

create table if not exists data_imports (
  id uuid primary key,
  organization_id uuid not null references organizations(id) on delete cascade,
  created_by uuid not null references users(id) on delete cascade,
  filename text not null,
  file_size_bytes integer not null,
  row_count integer not null,
  content_gzip bytea not null,
  created_at timestamptz not null default clock_timestamp()
);
create index if not exists data_imports_latest_idx
  on data_imports(organization_id, created_at desc);

create table if not exists rate_limits (
  key text primary key,
  window_started timestamptz not null default now(),
  hits integer not null default 1
);
