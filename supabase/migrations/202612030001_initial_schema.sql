create extension if not exists pgcrypto;
create table if not exists public.organizations (id uuid primary key default gen_random_uuid(), name text not null check (char_length(name) between 1 and 120), created_by uuid not null references auth.users(id) on delete restrict, created_at timestamptz not null default now());
create table if not exists public.organization_members (organization_id uuid not null references public.organizations(id) on delete cascade, user_id uuid not null references auth.users(id) on delete cascade, role text not null default 'member' check (role in ('owner','admin','analyst','viewer','member')), created_at timestamptz not null default now(), primary key (organization_id,user_id));
create table if not exists public.customers (id uuid primary key default gen_random_uuid(), organization_id uuid not null references public.organizations(id) on delete cascade, external_id text, name text not null, email text, plan text, status text not null default 'active' check (status in ('active','trialing','past_due','cancelled','inactive')), created_at timestamptz not null default now(), unique (organization_id,external_id));
create table if not exists public.subscriptions (id uuid primary key default gen_random_uuid(), organization_id uuid not null references public.organizations(id) on delete cascade, customer_id uuid not null references public.customers(id) on delete cascade, external_id text, status text not null, currency text not null default 'USD', amount numeric(14,2) not null check (amount >= 0), interval text not null default 'month' check (interval in ('month','year','week','day')), started_at timestamptz, ended_at timestamptz, created_at timestamptz not null default now(), unique (organization_id,external_id));
create table if not exists public.invoices (id uuid primary key default gen_random_uuid(), organization_id uuid not null references public.organizations(id) on delete cascade, customer_id uuid references public.customers(id) on delete set null, subscription_id uuid references public.subscriptions(id) on delete set null, external_id text, amount numeric(14,2) not null check (amount >= 0), currency text not null default 'USD', status text not null, issued_at timestamptz, paid_at timestamptz, created_at timestamptz not null default now(), unique (organization_id,external_id));
create table if not exists public.usage_events (id uuid primary key default gen_random_uuid(), organization_id uuid not null references public.organizations(id) on delete cascade, customer_id uuid references public.customers(id) on delete set null, event_name text not null, quantity numeric(14,4) not null default 1, occurred_at timestamptz not null, properties jsonb not null default '{}'::jsonb, created_at timestamptz not null default now());
create index if not exists idx_members_user on public.organization_members(user_id);
create index if not exists idx_customers_org on public.customers(organization_id);
create index if not exists idx_subscriptions_org on public.subscriptions(organization_id,status);
create index if not exists idx_invoices_org on public.invoices(organization_id,issued_at);
create index if not exists idx_usage_org on public.usage_events(organization_id,occurred_at desc);
create schema if not exists private;
revoke all on schema private from public;
grant usage on schema private to authenticated;

create or replace function private.is_org_member(target_org uuid)
returns boolean language sql stable security definer set search_path=''
as $$ select auth.uid() is not null and exists(select 1 from public.organization_members m where m.organization_id=target_org and m.user_id=(select auth.uid())); $$;

create or replace function private.is_org_admin(target_org uuid)
returns boolean language sql stable security definer set search_path=''
as $$ select auth.uid() is not null and exists(select 1 from public.organization_members m where m.organization_id=target_org and m.user_id=(select auth.uid()) and m.role in ('owner','admin')); $$;

create or replace function private.is_org_creator(target_org uuid)
returns boolean language sql stable security definer set search_path=''
as $$ select auth.uid() is not null and exists(select 1 from public.organizations o where o.id=target_org and o.created_by=(select auth.uid())); $$;

revoke all on function private.is_org_member(uuid) from public, anon;
revoke all on function private.is_org_admin(uuid) from public, anon;
revoke all on function private.is_org_creator(uuid) from public, anon;
grant execute on function private.is_org_member(uuid) to authenticated;
grant execute on function private.is_org_admin(uuid) to authenticated;
grant execute on function private.is_org_creator(uuid) to authenticated;

alter table public.organizations enable row level security; alter table public.organization_members enable row level security; alter table public.customers enable row level security; alter table public.subscriptions enable row level security; alter table public.invoices enable row level security; alter table public.usage_events enable row level security;
create policy "members view organizations" on public.organizations for select to authenticated using (private.is_org_member(id));
create policy "users create organizations" on public.organizations for insert to authenticated with check (created_by=auth.uid());
create policy "admins update organizations" on public.organizations for update to authenticated using (private.is_org_admin(id)) with check (private.is_org_admin(id));
create policy "members view memberships" on public.organization_members for select to authenticated using (private.is_org_member(organization_id));
create policy "creator adds initial owner" on public.organization_members for insert to authenticated with check (user_id=auth.uid() and role='owner' and private.is_org_creator(organization_id));
create policy "admins manage memberships" on public.organization_members for all to authenticated using (private.is_org_admin(organization_id)) with check (private.is_org_admin(organization_id));
create policy "members read customers" on public.customers for select to authenticated using (private.is_org_member(organization_id));
create policy "admins write customers" on public.customers for all to authenticated using (private.is_org_admin(organization_id)) with check (private.is_org_admin(organization_id));
create policy "members read subscriptions" on public.subscriptions for select to authenticated using (private.is_org_member(organization_id));
create policy "admins write subscriptions" on public.subscriptions for all to authenticated using (private.is_org_admin(organization_id)) with check (private.is_org_admin(organization_id));
create policy "members read invoices" on public.invoices for select to authenticated using (private.is_org_member(organization_id));
create policy "admins write invoices" on public.invoices for all to authenticated using (private.is_org_admin(organization_id)) with check (private.is_org_admin(organization_id));
create policy "members read usage" on public.usage_events for select to authenticated using (private.is_org_member(organization_id));
create policy "admins write usage" on public.usage_events for all to authenticated using (private.is_org_admin(organization_id)) with check (private.is_org_admin(organization_id));

