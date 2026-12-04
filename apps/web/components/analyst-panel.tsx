'use client';

import { FormEvent, useState } from 'react';
import { BrainCircuit, LoaderCircle, Send } from 'lucide-react';
import { createClient } from '../lib/supabase/client';

const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

type AnalystResult = {
  question: string;
  supported: boolean;
  intent: string;
  answer: string;
  evidence: {
    source_file: string;
    rows_analyzed: number;
    columns_used: string[];
    calculation: string;
  };
  limitations: string[];
};

const suggestions = [
  'What is the total revenue?',
  'Which company has the highest revenue?',
  'Which industry has the highest revenue?',
  'How many active accounts?',
  'What is the total employee count?',
  'Show monthly revenue trend',
  'Find unusual revenue months',
];

export function AnalystPanel({ organizationId }: { organizationId: string }) {
  const [question, setQuestion] = useState('');
  const [result, setResult] = useState<AnalystResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function ask(event: FormEvent) {
    event.preventDefault();
    const cleanQuestion = question.trim();
    if (cleanQuestion.length < 3) {
      setError('Enter a question with at least three characters.');
      return;
    }
    setBusy(true);
    setError('');
    setResult(null);
    try {
      const supabase = createClient();
      const { data: { session } } = await supabase.auth.getSession();
      if (!session?.access_token) throw new Error('Your session expired. Please sign in again.');
      const response = await fetch(API + '/api/v1/analytics/ask', {
        method: 'POST',
        headers: {
          Authorization: 'Bearer ' + session.access_token,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ organization_id: organizationId, question: cleanQuestion }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'The analyst could not process this question.');
      setResult(body);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'The analyst could not process this question.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-2xl border border-[#d8e7dc] bg-white p-5">
      <div className="mb-2 flex items-center gap-2">
        <span className="rounded-xl bg-[#eaf4ef] p-2 text-[#176b55]"><BrainCircuit size={19} /></span>
        <div>
          <h2 className="font-bold">Business Analyst</h2>
          <p className="text-xs text-gray-400">Ask questions about your latest saved CSV</p>
        </div>
      </div>
      <p className="mb-4 text-sm leading-6 text-gray-500">
        Answers are calculated from your workspace data and include the source columns used.
        Unsupported questions are identified instead of guessed.
      </p>
      <form onSubmit={ask} className="flex flex-col gap-2 sm:flex-row">
        <input
          value={question}
          onChange={event => setQuestion(event.target.value)}
          maxLength={500}
          placeholder="e.g. Which industry has the highest revenue?"
          className="min-w-0 flex-1 rounded-xl border border-gray-200 px-4 py-3 text-sm outline-none focus:border-[#176b55]"
          aria-label="Ask a business question"
        />
        <button
          type="submit"
          disabled={busy || !organizationId}
          className="flex items-center justify-center gap-2 rounded-xl bg-[#176b55] px-5 py-3 text-sm font-semibold text-white disabled:opacity-60"
        >
          {busy ? <LoaderCircle size={16} className="animate-spin" /> : <Send size={16} />}
          {busy ? 'Analyzing…' : 'Ask'}
        </button>
      </form>
      <div className="mt-3 flex flex-wrap gap-2">
        {suggestions.map(item => (
          <button
            type="button"
            key={item}
            onClick={() => setQuestion(item)}
            className="rounded-full border border-[#e3eae4] px-3 py-1.5 text-xs text-gray-600 hover:border-[#176b55] hover:text-[#176b55]"
          >
            {item}
          </button>
        ))}
      </div>
      {error && <p role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {result && (
        <div className="mt-5 rounded-xl border border-[#e3eae4] bg-[#f8fbf8] p-4">
          <div className="mb-2 flex items-center justify-between gap-3">
            <span className="text-xs font-bold uppercase tracking-wider text-[#176b55]">Analyst response</span>
            <span className="rounded-full bg-white px-2.5 py-1 text-[11px] text-gray-500">{result.supported ? 'Calculated from data' : 'Not supported by data'}</span>
          </div>
          <p className="text-sm font-medium leading-7 text-gray-800">{result.answer}</p>
          <div className="mt-4 grid gap-3 border-t border-[#e3eae4] pt-4 sm:grid-cols-2">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-gray-400">Evidence</p>
              <p className="mt-1 text-xs text-gray-600">Source: {result.evidence.source_file}</p>
              <p className="mt-1 text-xs text-gray-600">Rows analyzed: {result.evidence.rows_analyzed.toLocaleString()}</p>
              <p className="mt-1 break-words text-xs text-gray-600">Columns: {result.evidence.columns_used.join(', ') || 'None'}</p>
            </div>
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-gray-400">Calculation</p>
              <p className="mt-1 text-xs leading-5 text-gray-600">{result.evidence.calculation}</p>
            </div>
          </div>
          {result.limitations.length > 0 && (
            <ul className="mt-3 space-y-1 border-t border-[#e3eae4] pt-3 text-xs leading-5 text-gray-500">
              {result.limitations.map((item, index) => <li key={index}>• {item}</li>)}
            </ul>
          )}
        </div>
      )}
      <p className="mt-4 text-[11px] text-gray-400">No external AI API or paid model is used in this first release. Forecasting and causal claims are intentionally excluded.</p>
    </section>
  );
}
