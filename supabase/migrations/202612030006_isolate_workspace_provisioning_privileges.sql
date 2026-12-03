-- Keep the public RPC as SECURITY INVOKER and move the narrowly scoped
-- privileged insert into the non-exposed private schema.
create or replace function private.create_workspace(workspace_name text)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  new_org_id uuid;
  current_user_id uuid := (select auth.uid());
  clean_name text := btrim(workspace_name);
begin
  if current_user_id is null then
    raise exception 'Authentication required';
  end if;

  if clean_name is null or char_length(clean_name) < 1 or char_length(clean_name) > 120 then
    raise exception 'Workspace name must contain 1 to 120 characters';
  end if;

  insert into public.organizations (name, created_by)
  values (clean_name, current_user_id)
  returning id into new_org_id;

  insert into public.organization_members (organization_id, user_id, role)
  values (new_org_id, current_user_id, 'owner');

  return new_org_id;
end;
$$;

revoke all on function private.create_workspace(text) from public, anon;
grant execute on function private.create_workspace(text) to authenticated;

create or replace function public.create_workspace(workspace_name text)
returns uuid
language sql
security invoker
set search_path = ''
as $$
  select private.create_workspace(workspace_name);
$$;

revoke all on function public.create_workspace(text) from public, anon;
grant execute on function public.create_workspace(text) to authenticated;
