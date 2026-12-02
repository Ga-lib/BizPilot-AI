-- Tenant-scoped persistent CSV imports. Raw files live in a private Storage bucket.
create table if not exists public.data_imports (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  created_by uuid not null references auth.users(id) on delete restrict,
  filename text not null check (char_length(filename) between 1 and 255),
  storage_path text not null unique,
  file_size_bytes bigint not null check (file_size_bytes between 1 and 10485760),
  row_count integer not null check (row_count > 0),
  columns jsonb not null default '[]'::jsonb,
  metrics jsonb not null default '{}'::jsonb,
  monthly_revenue jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now()
);
create index if not exists idx_data_imports_org_created
  on public.data_imports (organization_id, created_at desc);
alter table public.data_imports enable row level security;
grant select, insert, delete on public.data_imports to authenticated;
create policy "members read organization imports"
  on public.data_imports for select to authenticated
  using (private.is_org_member(organization_id));
create policy "admins create organization imports"
  on public.data_imports for insert to authenticated
  with check (
    created_by = (select auth.uid())
    and private.is_org_admin(organization_id)
  );
create policy "admins delete organization imports"
  on public.data_imports for delete to authenticated
  using (private.is_org_admin(organization_id));

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('bizpilot-imports', 'bizpilot-imports', false, 10485760, array['text/csv','application/vnd.ms-excel'])
on conflict (id) do update
set public = false, file_size_limit = 10485760,
    allowed_mime_types = array['text/csv','application/vnd.ms-excel'];

create policy "organization admins upload BizPilot CSVs"
  on storage.objects for insert to authenticated
  with check (
    bucket_id = 'bizpilot-imports'
    and case
      when split_part(name, '/', 1) ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
      then private.is_org_admin(split_part(name, '/', 1)::uuid)
      else false
    end
  );
create policy "organization members read BizPilot CSVs"
  on storage.objects for select to authenticated
  using (
    bucket_id = 'bizpilot-imports'
    and case
      when split_part(name, '/', 1) ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
      then private.is_org_member(split_part(name, '/', 1)::uuid)
      else false
    end
  );
create policy "organization admins delete BizPilot CSVs"
  on storage.objects for delete to authenticated
  using (
    bucket_id = 'bizpilot-imports'
    and case
      when split_part(name, '/', 1) ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
      then private.is_org_admin(split_part(name, '/', 1)::uuid)
      else false
    end
  );
