'use client';

import { useEffect, useState } from 'react';
import { api, type DiaryEntry, type RetrievalResult } from '@/lib/api';
import { Loader2, Search } from 'lucide-react';
import { useT } from '@/lib/i18n';
import DiaryCard from '@/components/DiaryCard';

const SUGGESTIONS_ZH = [
  '蛋蛋最喜欢什么?',
  '讲一个蛋蛋在狗公园的故事',
  '蛋蛋和球球之间的故事',
  '蛋蛋有什么特别的小习惯?',
  '妈妈不在家的时候蛋蛋怎么样?',
];

const SUGGESTIONS_EN = [
  "What were Maggie's favorite foods?",
  'Did Maggie like fruit?',
  "How was Maggie's 5th birthday?",
  'What did Maggie do at Lake Powell?',
  'Tell me a story from the dog park',
];

export default function AskPage() {
  const { t, locale } = useT();
  const [query, setQuery] = useState('');
  const [result, setResult] = useState<RetrievalResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [diaryById, setDiaryById] = useState<Record<string, DiaryEntry>>({});

  const suggestions = locale === 'zh' ? SUGGESTIONS_ZH : SUGGESTIONS_EN;

  // Pre-fetch the diary list so retrieval results can render via DiaryCard
  // (which already handles locale-aware text + photo grids + translated tags).
  // The /api/query response only carries the embed-able composed text;
  // for display we want the canonical entry instead.
  useEffect(() => {
    let cancelled = false;
    api
      .listDiaries()
      .then((entries) => {
        if (cancelled) return;
        const m: Record<string, DiaryEntry> = {};
        for (const e of entries) m[e.diary_id] = e;
        setDiaryById(m);
      })
      .catch(() => {
        // Non-fatal — fall back to raw chunk text if diaries can't be fetched.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const submit = async (q?: string) => {
    const target = (q ?? query).trim();
    if (!target) return;
    // Immediately reflect the question in the input so chip taps feel like
    // "typing it for you" — the user sees what they're about to ask while
    // the request is in flight.
    setQuery(target);
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const r = await api.query(target);
      setResult(r);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <header>
        <h1 className="font-serif text-2xl">{t('ask.title')}</h1>
        <p className="text-xs text-muted">{t('ask.subtitle')}</p>
      </header>

      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={t('ask.placeholder')}
          className="flex-1 rounded-full border border-soft px-4 py-2 bg-white text-sm"
        />
        <button type="submit" disabled={loading} className="btn-primary disabled:opacity-50">
          {loading ? <Loader2 size={16} className="animate-spin" /> : <Search size={16} />}
        </button>
      </form>

      {!result && !loading && (
        <div className="space-y-2">
          <p className="text-xs text-muted">·</p>
          <div className="flex flex-wrap gap-2">
            {suggestions.map((s) => (
              <button
                key={s}
                onClick={() => submit(s)}
                className="tag hover:bg-soft/70 cursor-pointer"
              >
                {s}
              </button>
            ))}
          </div>
        </div>
      )}

      {loading && (
        <p className="text-sm text-muted flex items-center gap-2">
          <Loader2 size={14} className="animate-spin" />
          {t('ask.searching')}
        </p>
      )}

      {error && <p className="text-sm text-red-700">{error}</p>}

      {result && (
        <div className="space-y-4">
          <section className="card">
            <p className="text-xs text-muted mb-1">{t('ask.subqueries')}</p>
            <div className="flex flex-wrap gap-1.5">
              {result.sub_queries.map((q) => (
                <span key={q} className="tag">{q}</span>
              ))}
            </div>
          </section>

          <section>
            <h2 className="text-sm font-medium mb-2 text-muted">
              {t('ask.results')} (top {result.final.length})
            </h2>
            {result.final.length === 0 ? (
              <p className="text-sm text-muted">{t('ask.no_results')}</p>
            ) : (
              <div className="space-y-4">
                {result.final.map((c, i) => {
                  const entry = diaryById[c.diary_id];
                  const rerankReason = (c.metadata as any).rerank_reason as string | undefined;
                  return (
                    <div key={c.chunk_id} className="relative pt-2">
                      <span className="absolute -top-1 left-3 z-10 tag bg-accent text-white shadow-sm">
                        #{i + 1}
                      </span>
                      {entry ? (
                        <DiaryCard entry={entry} />
                      ) : (
                        <article className="card text-sm border-accent/30">
                          <p className="text-xs text-muted mb-1">
                            {String((c.metadata as any).date || '')}
                          </p>
                          <p className="text-ink whitespace-pre-wrap">{c.text}</p>
                        </article>
                      )}
                      {rerankReason && (
                        <p className="text-xs text-muted mt-1.5 px-3 italic">
                          · {rerankReason}
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </section>

          <details className="card text-xs text-muted">
            <summary className="cursor-pointer">Behind the scenes</summary>
            <ul className="space-y-2 mt-2">
              {result.vector_candidates.slice(0, 5).map((c, i) => (
                <li key={c.chunk_id}>
                  <span>#{i + 1} · score {c.score.toFixed(3)} · </span>
                  <span className="opacity-70">{c.text.slice(0, 80)}…</span>
                </li>
              ))}
            </ul>
          </details>
        </div>
      )}
    </div>
  );
}
