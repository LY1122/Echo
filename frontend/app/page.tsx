'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { api, type PetProfile } from '@/lib/api';
import { useT, localizedName, pickList, pickStr } from '@/lib/i18n';
import { daysSince, photoUrl } from '@/lib/format';
import { BookHeart, MessageCircle, Sun, Sparkles, Users } from 'lucide-react';

export default function HomePage() {
  const { t, locale } = useT();
  const [profile, setProfile] = useState<PetProfile | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getProfile()
      .then(setProfile)
      .catch((e) => setError(String(e)));
  }, []);

  const displayName = profile ? localizedName(profile, locale) : '';
  const dsl = daysSince(profile?.passed_away);
  const hero = photoUrl(profile?.hero_photo);
  const avatar = photoUrl(profile?.profile_photo);

  return (
    <div className="space-y-5">
      {/* ---- Hero ---- */}
      <header className="relative overflow-hidden rounded-3xl border border-soft shadow-sm">
        {hero && (
          <div
            className="absolute inset-0 bg-cover bg-center opacity-70"
            style={{ backgroundImage: `url(${hero})` }}
            aria-hidden
          />
        )}
        <div className="absolute inset-0 bg-gradient-to-b from-white/40 via-white/55 to-white/85" aria-hidden />
        <div className="relative px-5 py-6 space-y-2">
          <p className="text-[10px] uppercase tracking-[0.25em] text-muted">
            {t('brand.echo')} · {t('brand.echo_subtitle')}
          </p>
          <h1 className="font-serif text-3xl text-ink/90 leading-snug">
            {profile
              ? t('home.greeting_family', { name: displayName })
              : t('home.greeting_fallback')}
          </h1>
          <p className="text-sm text-ink/70 max-w-xs">{t('brand.tagline')}</p>
          {dsl !== null && (
            <p className="pt-2 text-xs text-accent/90 font-medium">
              {t('home.days_since', { name: displayName, n: dsl })}
            </p>
          )}
        </div>
      </header>

      {/* ---- Error ---- */}
      {error && (
        <div className="card text-sm text-red-700 bg-red-50 border-red-100">
          <p className="font-medium">{t('home.error_backend')}</p>
          <p className="mt-1 text-xs text-red-700/80">{t('home.error_backend_hint')}</p>
          <p className="mt-2 text-[10px] font-mono break-all opacity-70">{error}</p>
        </div>
      )}

      {/* ---- Profile card ---- */}
      {profile && (() => {
        const activities = pickList(profile.favorite_activities, profile.favorite_activities_en, locale);
        const foods = pickList(profile.favorite_foods, profile.favorite_foods_en, locale);
        const tags = pickList(profile.personality_tags, profile.personality_tags_en, locale);
        const breed = pickStr(profile.breed, profile.breed_en, locale);
        // separators: zh uses 、; en uses ,
        const listSep = locale === 'zh' ? '、' : ', ';
        return (
          <section className="card space-y-3">
            <div className="flex items-center gap-3">
              {avatar && (
                <img
                  src={avatar}
                  alt={displayName}
                  className="w-14 h-14 rounded-full object-cover ring-2 ring-soft"
                />
              )}
              <div className="flex-1 min-w-0">
                <h2 className="font-serif text-xl leading-tight">
                  {displayName}
                  {profile.nickname && locale === 'zh' && (
                    <span className="ml-2 text-sm text-muted">({profile.nickname})</span>
                  )}
                </h2>
                <p className="text-xs text-muted truncate">
                  {breed || t('home.profile_card_breed_unknown')}
                </p>
              </div>
            </div>

            <div className="text-sm text-ink/80 space-y-1.5">
              {activities.length > 0 && (
                <p>
                  <span className="text-muted">{t('home.profile_loved_activities')} · </span>
                  {activities.slice(0, 3).join(listSep)}
                </p>
              )}
              {foods.length > 0 && (
                <p>
                  <span className="text-muted">{t('home.profile_loved_foods')} · </span>
                  {foods.slice(0, 5).join(listSep)}
                </p>
              )}
            </div>

            {tags.length > 0 && (
              <div className="pt-1 space-y-1.5">
                <p className="text-xs text-muted">{t('home.profile_personality')}</p>
                <div className="flex flex-wrap gap-1.5">
                  {tags.map((tg) => (
                    <span key={tg} className="tag">{tg}</span>
                  ))}
                </div>
              </div>
            )}
          </section>
        );
      })()}

      {/* ---- Quick actions ---- */}
      <section className="grid grid-cols-2 gap-3">
        <Link href="/today" className="card flex flex-col gap-2 hover:shadow-md transition">
          <Sun size={22} className="text-accent" />
          <p className="font-medium">{t('home.todays_memory')}</p>
          <p className="text-xs text-muted">{t('home.todays_memory_sub')}</p>
        </Link>
        <Link href="/diary" className="card flex flex-col gap-2 hover:shadow-md transition">
          <BookHeart size={22} className="text-accent" />
          <p className="font-medium">{t('home.write_diary')}</p>
          <p className="text-xs text-muted">{t('home.write_diary_sub')}</p>
        </Link>
        <Link href="/ask" className="card flex flex-col gap-2 hover:shadow-md transition">
          <MessageCircle size={22} className="text-accent" />
          <p className="font-medium">{t('home.ask_anything')}</p>
          <p className="text-xs text-muted">{t('home.ask_anything_sub')}</p>
        </Link>
        <Link href="/companion" className="card flex flex-col gap-2 hover:shadow-md transition">
          <Sparkles size={22} className="text-accent" />
          <p className="font-medium">{t('nav.companion')}</p>
          <p className="text-xs text-muted">{t('companion.subtitle')}</p>
        </Link>
      </section>

      <Link
        href="/community"
        className="block card hover:shadow-md transition"
      >
        <div className="flex items-center gap-3">
          <Users size={22} className="text-accent" />
          <div className="flex-1">
            <p className="font-medium">{t('nav.community')}</p>
            <p className="text-xs text-muted">{t('community.subtitle')}</p>
          </div>
        </div>
      </Link>

      <p className="text-center text-[11px] text-muted pt-2 pb-2 flex items-center justify-center gap-1">
        <Sparkles size={11} /> {t('home.powered_by')}
      </p>
    </div>
  );
}
