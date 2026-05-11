'use client';

import { useState } from 'react';
import { api, type MemoryNarrative } from '@/lib/api';
import { Loader2, Sun, Sparkles } from 'lucide-react';

export default function TodayPage() {
  const [narrative, setNarrative] = useState<MemoryNarrative | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const generate = async () => {
    setLoading(true); setError(null); setNarrative(null);
    try {
      const n = await api.generateToday();
      setNarrative(n);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <header>
        <h1 className="font-serif text-2xl">今天的回忆</h1>
        <p className="text-xs text-muted">由 Echo 在所有日记中挑选并讲述</p>
      </header>

      {!narrative && !loading && (
        <button onClick={generate} className="btn-primary w-full justify-center py-3">
          <Sparkles size={16} className="mr-2" />
          生成今天的回忆
        </button>
      )}

      {loading && (
        <div className="card flex flex-col items-center gap-2 py-12">
          <Loader2 size={28} className="animate-spin text-accent" />
          <p className="text-sm text-muted">Echo 正在拼装一段属于今天的回忆…</p>
        </div>
      )}

      {error && <p className="text-sm text-red-700">{error}</p>}

      {narrative && (
        <article className="space-y-4">
          <section className="card space-y-3 bg-soft/40 border-accent/20">
            <div className="flex items-center justify-between text-xs text-muted">
              <span className="flex items-center gap-1">
                <Sun size={12} />{narrative.context.date} · {narrative.context.weather.summary}
              </span>
              <span>第 {narrative.context.days_since_loss} 天</span>
            </div>
            <p className="font-serif text-base leading-loose whitespace-pre-wrap">
              {narrative.narrative}
            </p>
            {narrative.grounding_entities.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {narrative.grounding_entities.map((e) => (
                  <span key={e} className="tag bg-accent/10 text-accent">{e}</span>
                ))}
              </div>
            )}
          </section>

          <section className="card text-xs text-muted space-y-2">
            <p className="font-medium text-ink">Behind the scenes</p>
            <p><span className="text-muted">回忆角度 · </span>{narrative.context.plan.angle}</p>
            <p><span className="text-muted">检索查询 · </span>{narrative.context.plan.retrieval_query}</p>
            <p><span className="text-muted">召回数 · </span>{narrative.context.retrieval_summary.n_vector_candidates} → 最终 {narrative.context.retrieval_summary.n_final}</p>
            <p><span className="text-muted">引用日记 · </span>{narrative.referenced_diary_ids.join(', ') || '—'}</p>
          </section>

          <button onClick={generate} className="btn-ghost w-full justify-center">再生成一段</button>
        </article>
      )}
    </div>
  );
}
