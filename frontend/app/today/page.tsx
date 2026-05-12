'use client';

import { useState } from 'react';
import { api, type MemoryNarrative } from '@/lib/api';
import { Loader2, Sun, Sparkles } from 'lucide-react';
import { useT } from '@/lib/i18n';

export default function TodayPage() {
  const { t, locale } = useT();
  const [narrative, setNarrative] = useState<MemoryNarrative | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const generate = async () => {
    setLoading(true);
    setError(null);
    setNarrative(null);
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
        <h1 className="font-serif text-2xl">{t('today.title')}</h1>
        <p className="text-xs text-muted">{t('today.subtitle')}</p>
      </header>

      {!narrative && !loading && (
        <button onClick={generate} className="btn-primary w-full justify-center py-3">
          <Sparkles size={16} className="mr-2" />
          {t('today.generate')}
        </button>
      )}

      {loading && (
        <div className="card flex flex-col items-center gap-2 py-12">
          <Loader2 size={28} className="animate-spin text-accent" />
          <p className="text-sm text-muted">{t('today.generating')}</p>
        </div>
      )}

      {error && <p className="text-sm text-red-700">{error}</p>}

      {narrative && (
        <article className="space-y-4">
          <section className="card space-y-3 bg-soft/40 border-accent/20">
            <div className="flex items-center justify-between text-xs text-muted">
              <span className="flex items-center gap-1">
                <Sun size={12} />
                {narrative.context.date} · {narrative.context.weather.summary}
              </span>
              {narrative.context.days_since_loss > 0 && (
                <span>
                  {locale === 'zh'
                    ? `第 ${narrative.context.days_since_loss} 天`
                    : `Day ${narrative.context.days_since_loss}`}
                </span>
              )}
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
            <p><span className="text-muted">Angle · </span>{narrative.context.plan.angle}</p>
            <p><span className="text-muted">Query · </span>{narrative.context.plan.retrieval_query}</p>
            <p>
              <span className="text-muted">Recall · </span>
              {narrative.context.retrieval_summary.n_vector_candidates} →{' '}
              {narrative.context.retrieval_summary.n_final}
            </p>
            <p>
              <span className="text-muted">{t('today.referenced')} · </span>
              {narrative.referenced_diary_ids.join(', ') || '—'}
            </p>
          </section>

          <button onClick={generate} className="btn-ghost w-full justify-center">
            {t('today.regenerate')}
          </button>
        </article>
      )}
    </div>
  );
}
