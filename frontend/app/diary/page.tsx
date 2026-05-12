'use client';

import { useEffect, useState } from 'react';
import { api, type DiaryEntry } from '@/lib/api';
import { Camera, Loader2, Plus } from 'lucide-react';
import { useT } from '@/lib/i18n';
import DiaryCard from '@/components/DiaryCard';

export default function DiaryPage() {
  const { t } = useT();
  const [entries, setEntries] = useState<DiaryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [composing, setComposing] = useState(false);
  const [text, setText] = useState('');
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [location, setLocation] = useState('');
  const [photo, setPhoto] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitMsg, setSubmitMsg] = useState<string | null>(null);

  const refresh = async () => {
    setLoading(true);
    try {
      const data = await api.listDiaries();
      setEntries(data.sort((a, b) => b.date.localeCompare(a.date)));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { refresh(); }, []);

  const submit = async () => {
    if (!text.trim()) return;
    setSubmitting(true);
    setSubmitMsg(null);
    try {
      const form = new FormData();
      form.set('text', text);
      form.set('diary_date', date);
      if (location) form.set('location', location);
      if (photo) form.set('photo', photo);
      await api.postDiary(form);
      setText('');
      setLocation('');
      setPhoto(null);
      setComposing(false);
      setSubmitMsg('✓');
      await refresh();
    } catch (e) {
      setSubmitMsg(String(e));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-5">
      <header className="flex items-end justify-between">
        <div>
          <h1 className="font-serif text-2xl">{t('diary.title')}</h1>
          <p className="text-xs text-muted">
            {entries.length} {t('diary.title').toLowerCase()}
          </p>
          <p className="text-xs text-muted/80 mt-0.5">{t('diary.subtitle')}</p>
        </div>
        <button onClick={() => setComposing((v) => !v)} className="btn-primary">
          <Plus size={16} className="mr-1" />
          {t('diary.add_new')}
        </button>
      </header>

      {composing && (
        <section className="card space-y-3">
          <input
            type="date"
            value={date}
            onChange={(e) => setDate(e.target.value)}
            className="w-full rounded-xl border border-soft px-3 py-2 bg-bg text-sm"
          />
          <input
            type="text"
            placeholder={t('diary.places')}
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            className="w-full rounded-xl border border-soft px-3 py-2 bg-bg text-sm"
          />
          <textarea
            placeholder="…"
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={6}
            className="w-full rounded-xl border border-soft px-3 py-2 bg-bg text-sm leading-relaxed"
          />
          <label className="btn-ghost cursor-pointer w-full justify-center border border-dashed border-muted/40">
            <Camera size={16} className="mr-2" />
            {photo ? photo.name : '+ photo'}
            <input
              type="file"
              accept="image/*"
              capture="environment"
              className="hidden"
              onChange={(e) => setPhoto(e.target.files?.[0] || null)}
            />
          </label>
          <div className="flex gap-2 pt-1">
            <button
              onClick={submit}
              disabled={submitting || !text.trim()}
              className="btn-primary flex-1 disabled:opacity-50"
            >
              {submitting && <Loader2 size={14} className="animate-spin mr-2" />}
              {t('common.back') /* placeholder save label could be added */}
              Save
            </button>
            <button onClick={() => setComposing(false)} className="btn-ghost">
              {t('common.back')}
            </button>
          </div>
          {submitMsg && <p className="text-xs text-muted">{submitMsg}</p>}
        </section>
      )}

      {loading ? (
        <p className="text-sm text-muted flex items-center gap-2">
          <Loader2 size={14} className="animate-spin" />
          {t('diary.loading')}
        </p>
      ) : entries.length === 0 ? (
        <p className="text-sm text-muted">{t('diary.empty')}</p>
      ) : (
        <div className="space-y-3">
          {entries.map((e) => (
            <DiaryCard key={e.diary_id} entry={e} />
          ))}
        </div>
      )}
    </div>
  );
}
