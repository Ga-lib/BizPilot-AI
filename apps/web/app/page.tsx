'use client';
import { useEffect, useState } from 'react';
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Activity, ArrowUpRight, BrainCircuit, Download, LayoutDashboard, LogOut, Search, Upload, Users, Wallet, X } from 'lucide-react';
import { createClient } from '../lib/supabase/client';
import { AnalystPanel } from '../components/analyst-panel';

type Data = {
  id?: string; source: string; row_count: number; columns: string[];
  metrics: Record<string, any>; monthly_revenue: { period: string; revenue: number }[];
  dataset_profile?: string; revenue_by_industry?: { name: string; revenue: number }[];
  revenue_by_region?: { name: string; revenue: number }[]; notes?: string[];
  persisted?: boolean; created_at?: string;
};
type RecordItem = Record<string, any> & { record_index: number };
type RecordsResponse = {
  items: RecordItem[]; total: number; page: number; page_size: number;
  facets: { industry: string[]; region: string[]; status: string[] };
  columns: { company?: string; industry?: string; region?: string; status?: string; revenue?: string; employees?: string; last_order?: string };
};
const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
const money = (n: number) => new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(n);
const display = (value: unknown) => value === null || value === undefined || value === '' ? '—' : String(value);

export default function Home() {
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [orgName, setOrgName] = useState('');
  const [orgId, setOrgId] = useState('');
  const [userEmail, setUserEmail] = useState('');
  const [needsWorkspace, setNeedsWorkspace] = useState(false);
  const [workspaceName, setWorkspaceName] = useState('');
  const [workspaceBusy, setWorkspaceBusy] = useState(false);
  const [workspaceError, setWorkspaceError] = useState('');
  const [checkingWorkspace, setCheckingWorkspace] = useState(true);
  const [records, setRecords] = useState<RecordItem[]>([]);
  const [recordsMeta, setRecordsMeta] = useState<RecordsResponse | null>(null);
  const [recordQuery, setRecordQuery] = useState('');
  const [industryFilter, setIndustryFilter] = useState('');
  const [regionFilter, setRegionFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [recordsPage, setRecordsPage] = useState(1);
  const [recordsBusy, setRecordsBusy] = useState(false);
  const [selectedRecord, setSelectedRecord] = useState<RecordItem | null>(null);
  const [detailBusy, setDetailBusy] = useState(false);
  const [reportBusy, setReportBusy] = useState(false);

  async function signOut() {
    const supabase = createClient();
    await supabase.auth.signOut();
    window.location.href = '/login';
  }

  async function loadRecords(organizationId = orgId, page = 1) {
    if (!organizationId) return;
    setRecordsBusy(true);
    try {
      const supabase = createClient();
      const { data: { session } } = await supabase.auth.getSession();
      if (!session?.access_token) throw new Error('Your session expired. Please sign in again.');
      const params = new URLSearchParams({
        organization_id: organizationId, q: recordQuery, industry: industryFilter,
        region: regionFilter, status: statusFilter, page: String(page), page_size: '10',
      });
      const response = await fetch(API + '/api/v1/analytics/records?' + params.toString(), {
        headers: { Authorization: 'Bearer ' + session.access_token },
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not load company records.');
      setRecords(body.items || []);
      setRecordsMeta(body);
      setRecordsPage(page);
    } catch (e) {
      setRecords([]);
      setRecordsMeta(null);
      setError(e instanceof Error ? e.message : 'Could not load company records.');
    } finally {
      setRecordsBusy(false);
    }
  }

  async function load(organizationId = orgId) {
    setBusy(true);
    setError('');
    try {
      const supabase = createClient();
      const { data: { session } } = await supabase.auth.getSession();
      if (organizationId && session?.access_token) {
        const saved = await fetch(API + '/api/v1/analytics/imports/latest?organization_id=' + encodeURIComponent(organizationId), {
          headers: { Authorization: 'Bearer ' + session.access_token },
        });
        if (saved.ok) {
          const body = await saved.json();
          setData(body);
          if (body.dataset_profile === 'company_portfolio') await loadRecords(organizationId, 1);
          else { setRecords([]); setRecordsMeta(null); }
          return;
        }
        if (saved.status !== 404) throw new Error((await saved.json()).detail || 'Could not load saved data.');
      }
      const response = await fetch(API + '/api/v1/analytics/demo');
      if (!response.ok) throw new Error('API unavailable');
      setData(await response.json());
      setRecords([]);
      setRecordsMeta(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Cannot reach the API.');
    } finally {
      setBusy(false);
    }
  }

  async function upload(file?: File) {
    if (!file) return;
    if (!orgId) { setError('Create or select a workspace before importing data.'); return; }
    const supabase = createClient();
    const { data: { session } } = await supabase.auth.getSession();
    if (!session?.access_token) { setError('Your session expired. Please sign in again.'); return; }
    const form = new FormData();
    form.append('file', file);
    form.append('organization_id', orgId);
    setBusy(true);
    setError('');
    try {
      const response = await fetch(API + '/api/v1/analytics/csv', {
        method: 'POST', headers: { Authorization: 'Bearer ' + session.access_token }, body: form,
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Upload failed');
      setData(body);
      if (body.dataset_profile === 'company_portfolio') await loadRecords(orgId, 1);
      else { setRecords([]); setRecordsMeta(null); }
      setSelectedRecord(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Upload failed');
    } finally {
      setBusy(false);
    }
  }

  async function openRecord(recordIndex: number) {
    setDetailBusy(true);
    setSelectedRecord(null);
    try {
      const supabase = createClient();
      const { data: { session } } = await supabase.auth.getSession();
      if (!session?.access_token) throw new Error('Your session expired. Please sign in again.');
      const params = new URLSearchParams({ organization_id: orgId });
      const response = await fetch(API + '/api/v1/analytics/records/' + recordIndex + '?' + params.toString(), {
        headers: { Authorization: 'Bearer ' + session.access_token },
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Could not load company details.');
      setSelectedRecord({ ...body.details, record_index: recordIndex });
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not load company details.');
    } finally {
      setDetailBusy(false);
    }
  }

  async function downloadReport() {
    setReportBusy(true);
    setError('');
    try {
      const supabase = createClient();
      const { data: { session } } = await supabase.auth.getSession();
      if (!session?.access_token) throw new Error('Your session expired. Please sign in again.');
      const params = new URLSearchParams({ organization_id: orgId });
      const response = await fetch(API + '/api/v1/analytics/reports/executive?' + params.toString(), {
        headers: { Authorization: 'Bearer ' + session.access_token },
      });
      if (!response.ok) {
        const body = await response.json();
        throw new Error(body.detail || 'Could not generate the executive report.');
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = 'bizpilot-executive-report.pdf';
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not download the report.');
    } finally {
      setReportBusy(false);
    }
  }

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const supabase = createClient();
      try {
        const { data: { user }, error: userError } = await supabase.auth.getUser();
        if (userError || !user) throw new Error('Your session could not be verified. Please sign in again.');
        if (cancelled) return;
        setUserEmail(user.email || '');
        const { data: membership, error: membershipError } = await supabase.from('organization_members')
          .select('organization_id,role').eq('user_id', user.id).limit(1).maybeSingle();
        if (membershipError) throw membershipError;
        if (!membership) { if (!cancelled) setNeedsWorkspace(true); return; }
        const { data: org, error: orgError } = await supabase.from('organizations')
          .select('name').eq('id', membership.organization_id).single();
        if (orgError) throw orgError;
        if (!cancelled) {
          setOrgName(org.name);
          setOrgId(membership.organization_id);
          void load(membership.organization_id);
        }
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : 'Could not load your workspace.');
      } finally {
        if (!cancelled) setCheckingWorkspace(false);
      }
    })();
    return () => { cancelled = true; };
  }, []);

  async function createWorkspace(e: React.FormEvent) {
    e.preventDefault();
    setWorkspaceError('');
    const name = workspaceName.trim();
    if (!name || name.length > 120) { setWorkspaceError('Enter a workspace name between 1 and 120 characters.'); return; }
    setWorkspaceBusy(true);
    try {
      const supabase = createClient();
      const { data: id, error: rpcError } = await supabase.rpc('create_workspace', { workspace_name: name });
      if (rpcError) throw rpcError;
      if (!id) throw new Error('Workspace creation returned no ID.');
      setOrgName(name);
      setOrgId(id);
      setNeedsWorkspace(false);
      void load(id);
    } catch (e) {
      const details = e as { message?: unknown; hint?: unknown; code?: unknown };
      const parts = [details?.message, details?.hint, details?.code ? `Code: ${details.code}` : null]
        .filter((value): value is string => typeof value === 'string' && value.length > 0);
      setWorkspaceError(parts.join(' — ') || 'Could not create workspace.');
    } finally {
      setWorkspaceBusy(false);
    }
  }

  const metrics = data?.metrics || {};
  const portfolio = data?.dataset_profile === 'company_portfolio';
  const cards = [
    { title: portfolio ? 'Total annual revenue' : 'Latest revenue', value: portfolio ? (metrics.total_revenue != null ? money(metrics.total_revenue) : '—') : (metrics.latest_revenue != null ? money(metrics.latest_revenue) : '—'), sub: portfolio ? (metrics.average_revenue != null ? money(metrics.average_revenue) + ' average per company' : 'Annual revenue') : (metrics.revenue_change_pct != null ? metrics.revenue_change_pct + '% vs previous row' : 'No comparable period'), Icon: Wallet },
    { title: portfolio ? 'Active accounts' : 'Active customers', value: portfolio ? (metrics.active_accounts?.toLocaleString() ?? '—') : (metrics.active_customers?.toLocaleString() || '—'), sub: portfolio ? ((metrics.entity_count ?? data?.row_count ?? 0) + ' companies analyzed') : 'Latest available period', Icon: Users },
    { title: portfolio ? 'Pending renewals' : 'Churn rate', value: portfolio ? (metrics.pending_accounts?.toLocaleString() ?? '—') : (metrics.latest_churn_rate_pct != null ? metrics.latest_churn_rate_pct + '%' : '—'), sub: portfolio ? ((metrics.inactive_accounts ?? 0) + ' inactive accounts') : 'Calculated when columns exist', Icon: Activity },
    { title: portfolio ? 'Total employees' : 'Rows analyzed', value: portfolio ? (metrics.total_employees?.toLocaleString() ?? '—') : (data?.row_count?.toLocaleString() || '—'), sub: portfolio ? ((data?.row_count ?? 0) + ' records analyzed') : (data?.source || 'Waiting for data'), Icon: LayoutDashboard },
  ];

  if (checkingWorkspace) return <main className="grid min-h-screen place-items-center bg-[#f7faf7] p-6"><div className="text-sm text-gray-500">Loading your secure workspace…</div></main>;
  if (needsWorkspace) return <main className="grid min-h-screen place-items-center bg-[#f7faf7] p-6"><form onSubmit={createWorkspace} className="w-full max-w-md rounded-2xl border border-[#e3eae4] bg-white p-8 shadow-sm"><div className="mb-6 flex items-center gap-3"><div className="rounded-xl bg-[#176b55] p-3 text-white"><BrainCircuit /></div><div className="font-bold">BizPilot <span className="text-[#176b55]">AI</span><div className="text-xs font-normal text-gray-400">Workspace setup</div></div></div><h1 className="text-2xl font-bold">Create your workspace</h1><p className="mt-2 text-sm leading-6 text-gray-500">Set up a private space for your company’s business data. Your account will become its owner.</p>{userEmail && <p className="mt-4 rounded-lg bg-[#f4f7f4] px-3 py-2 text-xs text-gray-500">Signed in as {userEmail}</p>}<label className="mt-6 block text-sm font-semibold">Company or workspace name<input value={workspaceName} onChange={e => setWorkspaceName(e.target.value)} maxLength={120} required placeholder="e.g. Acme Analytics" className="mt-2 w-full rounded-xl border border-gray-200 px-4 py-3 text-sm outline-none focus:border-[#176b55]" /></label>{workspaceError && <p className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{workspaceError}</p>}<button disabled={workspaceBusy} className="mt-5 w-full rounded-xl bg-[#176b55] px-4 py-3 text-sm font-semibold text-white disabled:opacity-60">{workspaceBusy ? 'Creating workspace…' : 'Create workspace'}</button><p className="mt-4 text-xs leading-5 text-gray-400">Workspace access is protected by Supabase Row Level Security. Your data is isolated from other organizations.</p></form></main>;

  return <main className="min-h-screen md:flex">
    <aside className="hidden w-64 shrink-0 flex-col border-r border-[#e3eae4] bg-white p-6 md:flex">
      <div className="mb-10 flex items-center gap-3"><div className="rounded-xl bg-[#176b55] p-3 text-white"><BrainCircuit /></div><div className="font-bold">BizPilot <span className="text-[#176b55]">AI</span><div className="text-xs font-normal text-gray-400">Business intelligence</div></div></div>
      <div className="rounded-xl bg-[#eaf4ef] p-3 text-sm font-semibold text-[#176b55]">▦　Overview</div>
      <div className="mt-auto rounded-xl bg-[#f4f7f4] p-4 text-xs leading-5 text-gray-500">Evidence-first analytics. Metrics are calculated from your data, not invented by an AI model.</div>
    </aside>
    <section className="min-w-0 flex-1">
      <header className="flex h-[72px] items-center justify-between border-b border-[#e3eae4] bg-white px-5 md:px-9"><div><b className="text-sm">Workspace overview</b><div className="text-xs text-gray-400">{userEmail || 'Your business at a glance'}</div></div><div className="flex items-center gap-3"><span className="rounded-lg border px-3 py-2 text-xs text-gray-500">{orgName || 'Workspace'}</span><button onClick={signOut} className="flex items-center gap-2 rounded-lg border bg-white px-3 py-2 text-xs font-semibold text-gray-600"><LogOut size={14} /> Sign out</button></div></header>
      <div className="mx-auto max-w-7xl p-5 md:p-9">
        <div className="mb-7 flex flex-wrap items-end justify-between gap-4"><div><div className="mb-2 text-xs font-bold uppercase tracking-widest text-[#176b55]">Dashboard / Overview</div><h1 className="text-3xl font-bold tracking-tight">Good business starts with clarity.</h1><p className="mt-2 text-sm text-gray-500">{portfolio ? 'A clear view of company revenue, account status, and market mix.' : 'A clear view of revenue, customers, and what needs attention.'}</p></div><div className="flex flex-wrap gap-2"><button onClick={() => void load()} className="rounded-xl border bg-white px-4 py-2.5 text-sm font-semibold" disabled={busy}>{busy ? 'Loading…' : 'Reload saved data'}</button>{portfolio && <button onClick={() => void downloadReport()} disabled={reportBusy} className="flex items-center gap-2 rounded-xl border bg-white px-4 py-2.5 text-sm font-semibold disabled:opacity-60"><Download size={16} />{reportBusy ? 'Preparing PDF…' : 'Executive report'}</button>}<label className="flex cursor-pointer items-center gap-2 rounded-xl bg-[#176b55] px-4 py-2.5 text-sm font-semibold text-white"><Upload size={16} /> Upload CSV<input type="file" accept=".csv,text/csv" className="hidden" onChange={e => void upload(e.target.files?.[0])} /></label></div></div>
        {error && <div className="mb-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
        {(data?.notes || []).map((note, index) => <div key={index} className="mb-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">{note}</div>)}
        <div className="mb-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{cards.map(({ title, value, sub, Icon }) => <article key={title} className="rounded-2xl border border-[#e3eae4] bg-white p-5"><div className="mb-5 flex items-center justify-between text-sm text-gray-500">{title}<span className="rounded-lg bg-[#edf5ef] p-2 text-[#176b55]"><Icon size={18} /></span></div><div className="text-2xl font-bold">{value}</div><div className="mt-2 flex items-center gap-1 text-xs text-[#438368]">{title === 'Latest revenue' && <ArrowUpRight size={14} />}{sub}</div></article>)}</div>
        <div className="grid gap-5 xl:grid-cols-[1.6fr_1fr]">
          <section className="rounded-2xl border border-[#e3eae4] bg-white p-5"><h2 className="font-bold">{portfolio ? 'Revenue breakdown' : 'Revenue performance'}</h2><p className="mb-5 mt-1 text-xs text-gray-400">{portfolio ? 'Annual revenue grouped by industry and region' : 'Values detected in your latest saved import or demo dataset'}</p><div className="min-h-[280px]">{data?.monthly_revenue.length ? <ResponsiveContainer width="100%" height={280}><AreaChart data={data.monthly_revenue}><defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#2b8a68" stopOpacity={.22} /><stop offset="100%" stopColor="#2b8a68" stopOpacity={0} /></linearGradient></defs><CartesianGrid stroke="#edf1ed" vertical={false} /><XAxis dataKey="period" tickLine={false} axisLine={false} /><YAxis tickLine={false} axisLine={false} tickFormatter={v => '$' + Number(v) / 1000 + 'k'} /><Tooltip formatter={(v: any) => money(Number(v))} /><Area dataKey="revenue" type="monotone" stroke="#24795c" strokeWidth={2.5} fill="url(#fill)" /></AreaChart></ResponsiveContainer> : portfolio ? <div className="grid gap-5 sm:grid-cols-2"><div><h3 className="mb-3 text-sm font-semibold">By industry</h3>{(metrics.revenue_by_industry || []).map((item: any) => <div key={item.name} className="mb-3"><div className="mb-1 flex justify-between gap-2 text-xs"><span>{item.name}</span><b>{money(item.revenue)}</b></div><div className="h-2 rounded-full bg-[#edf2ee]"><div className="h-2 rounded-full bg-[#24795c]" style={{ width: Math.max(4, (item.revenue / (metrics.total_revenue || 1)) * 100) + '%' }} /></div></div>)}</div><div><h3 className="mb-3 text-sm font-semibold">By region</h3>{(metrics.revenue_by_region || []).map((item: any) => <div key={item.name} className="mb-3"><div className="mb-1 flex justify-between gap-2 text-xs"><span>{item.name}</span><b>{money(item.revenue)}</b></div><div className="h-2 rounded-full bg-[#edf2ee]"><div className="h-2 rounded-full bg-[#24795c]" style={{ width: Math.max(4, (item.revenue / (metrics.total_revenue || 1)) * 100) + '%' }} /></div></div>)}</div></div> : <div className="grid h-[280px] place-items-center text-sm text-gray-400">Upload data with revenue and date columns.</div>}</div></section>
          <section className="rounded-2xl border border-[#e3eae4] bg-white p-5"><div className="mb-4 flex items-center gap-2"><BrainCircuit className="text-[#176b55]" /><h2 className="font-bold">Business signals</h2></div><div className="space-y-3 text-sm leading-6 text-gray-600">{portfolio && metrics.active_accounts != null && <p className="rounded-xl bg-[#f4f7f4] p-4">{metrics.active_accounts} active accounts out of {metrics.entity_count} companies.</p>}{portfolio && metrics.pending_accounts != null && <p className="rounded-xl bg-[#f4f7f4] p-4">{metrics.pending_accounts} accounts are marked pending renewal.</p>}{portfolio && metrics.stale_accounts_90d != null && <p className="rounded-xl bg-[#f4f7f4] p-4">{metrics.stale_accounts_90d} accounts have order dates more than 90 days before the latest order date in this dataset.</p>}{!portfolio && metrics.revenue_change_pct != null && <p className="rounded-xl bg-[#f4f7f4] p-4">Revenue changed by {metrics.revenue_change_pct}% compared with the previous row.</p>}{!portfolio && metrics.active_customers != null && <p className="rounded-xl bg-[#f4f7f4] p-4">{metrics.active_customers} active customers in the latest period.</p>}{metrics.missing_cells > 0 && <p className="rounded-xl bg-amber-50 p-4">{metrics.missing_cells} missing cells found. Check data completeness.</p>}{!data && <p>Loading data…</p>}</div><p className="mt-4 border-t pt-4 text-xs leading-5 text-gray-400">Descriptive signals only. These are not causal explanations or guaranteed forecasts.</p></section>
        </div>

        {data?.persisted && <div className="mt-5"><AnalystPanel organizationId={orgId} /></div>}

        {portfolio && <section className="mt-5 rounded-2xl border border-[#e3eae4] bg-white p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3"><div><h2 className="font-bold">Company records</h2><p className="mt-1 text-xs text-gray-400">Search, filter, and open a company for its complete row-level details.</p></div><span className="text-xs text-gray-500">{recordsMeta ? recordsMeta.total + ' matching companies' : 'Loading records'}</span></div>
          <form onSubmit={e => { e.preventDefault(); void loadRecords(orgId, 1); }} className="mb-4 grid gap-2 md:grid-cols-[2fr_1fr_1fr_1fr_auto]">
            <div className="relative"><Search size={16} className="absolute left-3 top-3 text-gray-400" /><input value={recordQuery} onChange={e => setRecordQuery(e.target.value)} placeholder="Search company or any field…" className="w-full rounded-xl border border-gray-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-[#176b55]" /></div>
            <select value={industryFilter} onChange={e => setIndustryFilter(e.target.value)} className="rounded-xl border border-gray-200 px-3 py-2.5 text-sm"><option value="">All industries</option>{(recordsMeta?.facets.industry || []).map(value => <option key={value}>{value}</option>)}</select>
            <select value={regionFilter} onChange={e => setRegionFilter(e.target.value)} className="rounded-xl border border-gray-200 px-3 py-2.5 text-sm"><option value="">All regions</option>{(recordsMeta?.facets.region || []).map(value => <option key={value}>{value}</option>)}</select>
            <select value={statusFilter} onChange={e => setStatusFilter(e.target.value)} className="rounded-xl border border-gray-200 px-3 py-2.5 text-sm"><option value="">All statuses</option>{(recordsMeta?.facets.status || []).map(value => <option key={value}>{value}</option>)}</select>
            <button disabled={recordsBusy} className="rounded-xl bg-[#176b55] px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60">{recordsBusy ? 'Searching…' : 'Search'}</button>
          </form>
          <div className="overflow-x-auto"><table className="w-full min-w-[700px] text-left text-sm"><thead><tr className="border-b text-xs text-gray-500"><th className="px-3 py-3 font-semibold">Company</th><th className="px-3 py-3 font-semibold">Industry</th><th className="px-3 py-3 font-semibold">Region</th><th className="px-3 py-3 font-semibold">Annual revenue</th><th className="px-3 py-3 font-semibold">Status</th><th className="px-3 py-3 font-semibold">Details</th></tr></thead><tbody>{records.map(item => <tr key={item.record_index} className="border-b last:border-0 hover:bg-[#f8faf8]"><td className="px-3 py-3 font-semibold">{display(item[recordsMeta?.columns.company || 'Company_Name'])}</td><td className="px-3 py-3 text-gray-600">{display(recordsMeta?.columns.industry ? item[recordsMeta.columns.industry] : null)}</td><td className="px-3 py-3 text-gray-600">{display(recordsMeta?.columns.region ? item[recordsMeta.columns.region] : null)}</td><td className="px-3 py-3">{recordsMeta?.columns.revenue && item[recordsMeta.columns.revenue] != null ? money(Number(String(item[recordsMeta.columns.revenue]).replace(/[$,\s]/g, ''))) : '—'}</td><td className="px-3 py-3"><span className="rounded-full bg-[#edf5ef] px-2.5 py-1 text-xs">{display(recordsMeta?.columns.status ? item[recordsMeta.columns.status] : null)}</span></td><td className="px-3 py-3"><button onClick={() => void openRecord(item.record_index)} className="font-semibold text-[#176b55] hover:underline">Open</button></td></tr>)}</tbody></table></div>
          {!records.length && <div className="py-8 text-center text-sm text-gray-400">{recordsBusy ? 'Loading company records…' : 'No companies match these filters.'}</div>}
          <div className="mt-4 flex items-center justify-between border-t pt-4"><span className="text-xs text-gray-500">Page {recordsPage} of {Math.max(1, Math.ceil((recordsMeta?.total || 0) / 10))}</span><div className="flex gap-2"><button disabled={recordsPage <= 1 || recordsBusy} onClick={() => void loadRecords(orgId, recordsPage - 1)} className="rounded-lg border px-3 py-2 text-xs disabled:opacity-40">Previous</button><button disabled={!recordsMeta || recordsPage >= Math.ceil(recordsMeta.total / 10) || recordsBusy} onClick={() => void loadRecords(orgId, recordsPage + 1)} className="rounded-lg border px-3 py-2 text-xs disabled:opacity-40">Next</button></div></div>
        </section>}

        {selectedRecord && <div className="mt-5 rounded-2xl border border-[#b9d5c4] bg-[#f8fbf8] p-5"><div className="mb-4 flex items-center justify-between"><div><p className="text-xs font-bold uppercase tracking-wider text-[#176b55]">Company details</p><h2 className="mt-1 text-xl font-bold">{display(selectedRecord[recordsMeta?.columns.company || 'Company_Name'])}</h2></div><button onClick={() => setSelectedRecord(null)} aria-label="Close company details" className="rounded-lg border bg-white p-2"><X size={16} /></button></div><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{Object.entries(selectedRecord).filter(([key]) => key !== 'record_index').map(([key, value]) => <div key={key} className="rounded-xl border border-[#e3eae4] bg-white p-3"><p className="text-xs text-gray-400">{key.replace(/_/g, ' ')}</p><p className="mt-1 break-words text-sm font-semibold">{display(value)}</p></div>)}</div></div>}
        {detailBusy && <p className="mt-3 text-sm text-gray-500">Loading company details…</p>}

        <div className="mt-5 grid gap-5 lg:grid-cols-2"><section className="rounded-2xl border border-[#e3eae4] bg-white p-5"><h2 className="font-bold">Detected columns</h2><div className="mt-4 flex flex-wrap gap-2">{data?.columns.map(column => <span key={column} className="rounded-lg bg-[#f1f5f2] px-3 py-2 text-xs">{column}</span>)}</div></section><section className="rounded-2xl border border-[#e3eae4] bg-white p-5"><h2 className="font-bold">Data quality</h2><div className="mt-4 flex justify-between text-sm"><span className="text-gray-500">Missing cells</span><b>{metrics.missing_cells ?? '—'}</b></div><p className="mt-3 text-xs text-gray-400">This initial release reports missing values. More validation checks will follow.</p></section></div>
        <footer className="mt-8 border-t pt-5 text-xs text-gray-400">BizPilot AI · MVP foundation · CSV imports are saved privately in your workspace. Demo figures are illustrative.</footer>
      </div>
    </section>
  </main>;
}
