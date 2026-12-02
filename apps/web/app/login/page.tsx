'use client';

import { FormEvent, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { createClient } from '../../lib/supabase/client';

export default function LoginPage() {
  const router = useRouter();
  const [setupMissing, setSetupMissing] = useState(false);
  useEffect(() => {
    setSetupMissing(new URLSearchParams(window.location.search).get('setup') === 'supabase');
  }, []);
  const [mode, setMode] = useState<'login' | 'signup'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage('');
    setError('');

    try {
      const supabase = createClient();
      if (mode === 'signup') {
        const { data, error: authError } = await supabase.auth.signUp({
          email,
          password,
          options: { emailRedirectTo: `${window.location.origin}/auth/callback` },
        });
        if (authError) throw authError;
        if (!data.session) {
          setMessage('Account created. Check your email to confirm your address, then sign in.');
          return;
        }
      } else {
        const { error: authError } = await supabase.auth.signInWithPassword({ email, password });
        if (authError) throw authError;
      }
      router.replace('/');
      router.refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Authentication failed.');
    } finally {
      setBusy(false);
    }
  }


  return (
    <main className="grid min-h-screen place-items-center px-5 py-10">
      <section className="w-full max-w-md rounded-3xl border border-[#e3eae4] bg-white p-8 shadow-sm">
        <div className="mb-7">
          <div className="mb-4 inline-flex rounded-xl bg-[#176b55] p-3 font-bold text-white">B</div>
          <p className="text-xs font-bold uppercase tracking-widest text-[#176b55]">BizPilot AI</p>
          <h1 className="mt-2 text-2xl font-bold">{mode === 'login' ? 'Welcome back' : 'Create your account'}</h1>
          <p className="mt-2 text-sm text-gray-500">Secure access to your business workspace.</p>
        </div>

        {setupMissing && <p className="mb-4 rounded-xl bg-amber-50 p-3 text-sm text-amber-800">Supabase is not configured for this deployment. Add the BizPilot project URL and publishable key to the frontend environment variables.</p>}
        {message && <p role="status" className="mb-4 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800">{message}</p>}
        {error && <p role="alert" className="mb-4 rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}

        <form onSubmit={submit} className="space-y-4">
          <label className="block text-sm font-medium">Email
            <input required type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} className="mt-2 w-full rounded-xl border border-gray-200 px-4 py-3 outline-none focus:border-[#176b55]" placeholder="you@company.com" />
          </label>
          <label className="block text-sm font-medium">Password
            <input required minLength={8} type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} value={password} onChange={e => setPassword(e.target.value)} className="mt-2 w-full rounded-xl border border-gray-200 px-4 py-3 outline-none focus:border-[#176b55]" placeholder="At least 8 characters" />
          </label>
          <button disabled={busy || setupMissing} className="w-full rounded-xl bg-[#176b55] px-4 py-3 font-semibold text-white disabled:opacity-50">{busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}</button>
        </form>
        <p className="mt-6 text-center text-sm text-gray-500">
          {mode === 'login' ? "Don't have an account?" : 'Already registered?'}{' '}
          <button onClick={() => { setMode(mode === 'login' ? 'signup' : 'login'); setMessage(''); setError(''); }} className="font-semibold text-[#176b55]">{mode === 'login' ? 'Create account' : 'Sign in'}</button>
        </p>
      </section>
    </main>
  );
}
