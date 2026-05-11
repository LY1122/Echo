'use client';

import { useState } from 'react';
import { api, type RetrievalResult } from '@/lib/api';
import { Loader2, Search } from 'lucide-react';

const SUGGESTIONS = [
  'Maggie 最喜欢什么？',
  '讲一个 Maggie 在公园的故事',
  'Maggie 生病的时候发生了什么？',
  'Maggie 最后几天的样子',
  'Emma 和 Maggie 的故事',
];

export default function AskPage() {
  const [query, setQuery] = useState('');
  const [result, setResult] = useState<RetrievalResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (q?: string) => {
    const target = (q ?? query).trim();
    if (!target) return;
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await api.query(target);
      setResult(r);
      setQuery(target);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <header>
        <h1 className="font-serif text-2xl">询问</h1>
        <p className="text-xs text-muted">用你的话问，Echo 从所有日记里找答案</p>
      </header>

      <form
        className="flex gap-2"
        onSubmit={(e) => { e.preventDefault(); submit(); }}
      >
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="想知道什么？"
          className="flex-1 rounded-full border border-soft px-4 py-2 bg-white text-sm"
        />
        <button type="submit" disabled={loading} className="btn-primary disabled:opacity-50">
          {loading ? <Loader2 size={16} className="animate-spin" /> : <Search size={16} />}
        </button>
      </form>

      {!result && !loading && (
        <div className="space-y-2">
          <p className="text-xs text-muted">想试试这些？</p>
          <div className="flex flex-wrap gap-2">
            {SUGGESTIONS.map((s) => (
              <button key={s} onClick={() => submit(s)} className="tag hover:bg-soft/70 cursor-pointer">{s}</button>
            ))}
          </div>
        </div>
      )}

      {error && <p className="text-sm text-red-700">{error}</p>}

      {result && (
        <div className="space-y-4">
          <section className="card">
            <p className="text-xs text-muted mb-1">改写后的检索查询（Sub-queries）</p>
            <div className="flex flex-wrap gap-1.5">
              {result.sub_queries.map((q) => (
                <span key={q} className="tag">{q}</span>
              ))}
            </div>
          </section>

          <section>
            <h2 className="text-sm font-medium mb-2 text-muted">向量召回 (top {result.vector_candidates.length})</h2>
            <ul className="space-y-2">
              {result.vector_candidates.slice(0, 6).map((c, i) => (
                <li key={c.chunk_id} className="card text-sm">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs text-muted">#{i + 1} · {String((c.metadata as any).date || '')}</span>
                    <span className="text-xs text-muted">score {c.score.toFixed(3)}</span>
                  </div>
                  <p className="line-clamp-3 text-ink/80">{c.text}</p>
                </li>
              ))}
            </ul>
          </section>

          <section>
            <h2 className="text-sm font-medium mb-2 text-muted">重排后 · 最相关 (top {result.final.length})</h2>
            <ul className="space-y-2">
              {result.final.map((c, i) => (
                <li key={c.chunk_id} className="card text-sm border-accent/30">
                  <div className="flex items-center justify-between mb-1">
                    <span className="tag bg-accent text-white">#{i + 1}</span>
                    <span className="text-xs text-muted">{String((c.metadata as any).date || '')} · {c.diary_id}</span>
                  </div>
                  <p className="text-ink whitespace-pre-wrap">{c.text}</p>
                  {(c.metadata as any).rerank_reason && (
                    <p className="text-xs text-muted mt-2">理由：{String((c.metadata as any).rerank_reason)}</p>
                  )}
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </div>
  );
}
