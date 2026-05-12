'use client';

import { Users, Heart, Stethoscope, Camera } from 'lucide-react';
import { useT } from '@/lib/i18n';

export default function CommunityPage() {
  const { t } = useT();

  return (
    <div className="space-y-5">
      <header>
        <h1 className="font-serif text-2xl">{t('community.title')}</h1>
        <p className="text-xs text-muted">{t('community.subtitle')}</p>
      </header>

      <section className="card relative overflow-hidden">
        {/* decorative gradient circle */}
        <div className="absolute -top-12 -right-12 w-48 h-48 rounded-full bg-gradient-to-br from-amber-100 via-rose-100 to-orange-100 opacity-60" />
        <div className="relative space-y-3">
          <div className="inline-flex items-center gap-2 rounded-full bg-soft/70 px-3 py-1 text-[11px] text-muted">
            <Users size={12} />
            {t('community.coming_soon')}
          </div>
          <p className="font-serif text-lg leading-relaxed text-ink/90">
            {t('community.coming_soon_blurb')}
          </p>
        </div>
      </section>

      {/* preview of what's coming */}
      <section className="grid grid-cols-1 gap-3">
        <div className="card flex items-start gap-3 opacity-90">
          <Camera size={20} className="text-accent mt-0.5" />
          <div>
            <p className="font-medium text-sm">Share photos & moments</p>
            <p className="text-xs text-muted mt-0.5">
              Post a memory — others can leave a quiet 🫧 instead of a like.
            </p>
          </div>
        </div>
        <div className="card flex items-start gap-3 opacity-90">
          <Stethoscope size={20} className="text-accent mt-0.5" />
          <div>
            <p className="font-medium text-sm">Health notes</p>
            <p className="text-xs text-muted mt-0.5">
              Ask other families about IVDD, kidney care, post-op recovery — gently.
            </p>
          </div>
        </div>
        <div className="card flex items-start gap-3 opacity-90">
          <Heart size={20} className="text-accent mt-0.5" />
          <div>
            <p className="font-medium text-sm">A quiet place to grieve</p>
            <p className="text-xs text-muted mt-0.5">
              Light a candle for someone who left. See others'. No likes, no metrics.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
