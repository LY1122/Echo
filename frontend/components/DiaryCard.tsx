'use client';

import type { DiaryEntry } from '@/lib/api';
import { useT, pickStr } from '@/lib/i18n';
import { photoUrl, prettyDate } from '@/lib/format';
import { translateTag } from '@/lib/tag-translations';

/**
 * Re-usable card that renders a single diary entry, including a small
 * photo grid when extra_photos is present.
 */
export default function DiaryCard({ entry }: { entry: DiaryEntry }) {
  const { locale } = useT();
  const main = photoUrl(entry.photo_path);
  const extras = (entry.extra_photos || []).map(photoUrl).filter(Boolean) as string[];
  const allPhotos = main ? [main, ...extras] : extras;
  const isMulti = allPhotos.length > 1;

  return (
    <article className="card space-y-3">
      <div className="flex items-center">
        <span className="text-xs text-muted">{prettyDate(entry.date, locale)}</span>
      </div>

      {/* photo(s) */}
      {allPhotos.length === 1 && (
        <img
          src={allPhotos[0]}
          alt=""
          loading="lazy"
          className="w-full max-h-72 object-cover rounded-xl ring-1 ring-soft"
        />
      )}
      {isMulti && (
        <div
          className={
            allPhotos.length === 2
              ? 'grid grid-cols-2 gap-1.5'
              : 'grid grid-cols-3 gap-1.5'
          }
        >
          {allPhotos.slice(0, 3).map((src) => (
            <img
              key={src}
              src={src}
              alt=""
              loading="lazy"
              className="w-full h-32 object-cover rounded-lg ring-1 ring-soft"
            />
          ))}
        </div>
      )}

      <p className="text-sm leading-relaxed whitespace-pre-wrap text-ink/90">
        {pickStr(entry.text, entry.text_en, locale)}
      </p>

      {/* Auto-extracted tags. Stored in Chinese (LLM extracted from zh text);
          for EN locale we run them through a static translation dict so users
          get a clean English surface without paying for a re-extraction. */}
      {(entry.activities.length > 0 || entry.emotions.length > 0) && (
        <div className="flex flex-wrap gap-1.5">
          {entry.activities.slice(0, 4).map((a) => (
            <span key={a} className="tag">
              {locale === 'en' ? translateTag(a, 'activity') : a}
            </span>
          ))}
          {entry.emotions.slice(0, 4).map((m) => (
            <span key={m} className="tag bg-accent/10 text-accent">
              {locale === 'en' ? translateTag(m, 'emotion') : m}
            </span>
          ))}
        </div>
      )}
    </article>
  );
}
