'use client';

import { FormEvent, useState } from 'react';
import { useRouter } from 'next/navigation';
import { authenticate } from '../../lib/session';

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<'login' | 'signup'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');

    try {
      await authenticate(mode, email, password);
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

        {error && <p role="alert" className="mb-4 rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}

        <form onSubmit={submit} className="space-y-4">
          <label className="block text-sm font-medium">Email
            <input required type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} className="mt-2 w-full rounded-xl border border-gray-200 px-4 py-3 outline-none focus:border-[#176b55]" placeholder="you@company.com" />
          </label>
          <label className="block text-sm font-medium">Password
            <input required minLength={8} type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} value={password} onChange={e => setPassword(e.target.value)} className="mt-2 w-full rounded-xl border border-gray-200 px-4 py-3 outline-none focus:border-[#176b55]" placeholder="At least 8 characters" />
          </label>
          <button disabled={busy} className="w-full rounded-xl bg-[#176b55] px-4 py-3 font-semibold text-white disabled:opacity-50">{busy ? 'Connecting… the first visit can take a minute' : mode === 'login' ? 'Sign in' : 'Create account'}</button>
        </form>
        <p className="mt-6 text-center text-sm text-gray-500">
          {mode === 'login' ? "Don't have an account?" : 'Already registered?'}{' '}
          <button onClick={() => { setMode(mode === 'login' ? 'signup' : 'login'); setError(''); }} className="font-semibold text-[#176b55]">{mode === 'login' ? 'Create account' : 'Sign in'}</button>
        </p>
      </section>
    </main>
  );
}
