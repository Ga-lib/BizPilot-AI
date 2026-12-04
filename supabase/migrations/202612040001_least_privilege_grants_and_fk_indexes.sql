-- Reduce the exposed Data API surface and cover all remaining foreign keys.
-- Existing RLS policies remain the row-level tenant boundary.

-- Anonymous browser requests do not need direct access to application tables.
revoke all privileges on all tables in schema public from anon;

-- Authenticated users retain row-level CRUD where policies allow it, but do
-- not need table-wide truncate, trigger, or reference privileges.
revoke truncate, references, trigger on all tables in schema public from authenticated;

-- Keep future tables created by either migration role least-privileged too.
alter default privileges for role postgres in schema public
  revoke all on tables from anon;
alter default privileges for role postgres in schema public
  revoke truncate, references, trigger on tables from authenticated;
alter default privileges for role supabase_admin in schema public
  revoke all on tables from anon;
alter default privileges for role supabase_admin in schema public
  revoke truncate, references, trigger on tables from authenticated;

-- Cover foreign keys reported by the Supabase performance advisor.
create index if not exists idx_organizations_created_by
  on public.organizations (created_by);
create index if not exists idx_data_imports_created_by
  on public.data_imports (created_by);
create index if not exists idx_invoices_customer_id
  on public.invoices (customer_id);
create index if not exists idx_invoices_subscription_id
  on public.invoices (subscription_id);
create index if not exists idx_subscriptions_customer_id
  on public.subscriptions (customer_id);
create index if not exists idx_usage_events_customer_id
  on public.usage_events (customer_id);
