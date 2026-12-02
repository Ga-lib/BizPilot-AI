-- Tighten RLS policies and avoid duplicate permissive policies.
-- This is additive and preserves the existing tenant access model.

drop policy if exists "users create organizations" on public.organizations;
create policy "users create organizations" on public.organizations
  for insert to authenticated
  with check (created_by = (select auth.uid()));

drop policy if exists "creator adds initial owner" on public.organization_members;
drop policy if exists "members view memberships" on public.organization_members;
drop policy if exists "admins manage memberships" on public.organization_members;
create policy "members view memberships" on public.organization_members
  for select to authenticated
  using (private.is_org_member(organization_id));
create policy "authorized membership insert" on public.organization_members
  for insert to authenticated
  with check (
    private.is_org_admin(organization_id)
    or (
      user_id = (select auth.uid())
      and role = 'owner'
      and private.is_org_creator(organization_id)
    )
  );
create policy "admins update memberships" on public.organization_members
  for update to authenticated
  using (private.is_org_admin(organization_id))
  with check (private.is_org_admin(organization_id));
create policy "admins delete memberships" on public.organization_members
  for delete to authenticated
  using (private.is_org_admin(organization_id));

-- Replace FOR ALL policies so read policies do not overlap admin write policies.
drop policy if exists "admins write customers" on public.customers;
create policy "admins insert customers" on public.customers
  for insert to authenticated with check (private.is_org_admin(organization_id));
create policy "admins update customers" on public.customers
  for update to authenticated using (private.is_org_admin(organization_id))
  with check (private.is_org_admin(organization_id));
create policy "admins delete customers" on public.customers
  for delete to authenticated using (private.is_org_admin(organization_id));

drop policy if exists "admins write subscriptions" on public.subscriptions;
create policy "admins insert subscriptions" on public.subscriptions
  for insert to authenticated with check (private.is_org_admin(organization_id));
create policy "admins update subscriptions" on public.subscriptions
  for update to authenticated using (private.is_org_admin(organization_id))
  with check (private.is_org_admin(organization_id));
create policy "admins delete subscriptions" on public.subscriptions
  for delete to authenticated using (private.is_org_admin(organization_id));

drop policy if exists "admins write invoices" on public.invoices;
create policy "admins insert invoices" on public.invoices
  for insert to authenticated with check (private.is_org_admin(organization_id));
create policy "admins update invoices" on public.invoices
  for update to authenticated using (private.is_org_admin(organization_id))
  with check (private.is_org_admin(organization_id));
create policy "admins delete invoices" on public.invoices
  for delete to authenticated using (private.is_org_admin(organization_id));

drop policy if exists "admins write usage" on public.usage_events;
create policy "admins insert usage" on public.usage_events
  for insert to authenticated with check (private.is_org_admin(organization_id));
create policy "admins update usage" on public.usage_events
  for update to authenticated using (private.is_org_admin(organization_id))
  with check (private.is_org_admin(organization_id));
create policy "admins delete usage" on public.usage_events
  for delete to authenticated using (private.is_org_admin(organization_id));
