'use client';

/**
 * Companion tab.
 *
 * Shows an idealized "scene" of the pet, picked automatically based on the
 * user's wall-clock time:
 *   - 05–10 morning   -> bedroom    (curled up by the window)
 *   - 10–17 day       -> lawn       (running)
 *   - 17–20 evening   -> seaside    (chasing seagulls at sunset)
 *   - 20–05 night     -> livingroom (playing with her favorite toy)
 *
 * The user can override by tapping a scene button. Double-tapping the pet
 * surface releases floating heart emojis and produces a tiny "love" pulse
 * (slight scale-up). All state is local; no backend dependency yet — the AI
 * avatar tile is wired up to load `/api/photos/<scene>.jpg` if present, with
 * a graceful soft-illustration fallback when it's not.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Sparkles } from 'lucide-react';
import { api, type PetProfile } from '@/lib/api';
import { useT, localizedName } from '@/lib/i18n';
import { photoUrl } from '@/lib/format';
import { cn } from '@/lib/utils';

type Scene = 'bedroom' | 'lawn' | 'seaside' | 'livingroom';

const SCENES: Scene[] = ['bedroom', 'lawn', 'seaside', 'livingroom'];

// scene → tailwind gradient pair (warm + soft, healing-tone palette)
// Used as a backdrop AND as fallback when no scene image is available yet.
const SCENE_GRADIENT: Record<Scene, string> = {
  bedroom: 'from-amber-100 via-rose-100 to-orange-50',
  lawn: 'from-emerald-100 via-lime-100 to-amber-50',
  seaside: 'from-sky-200 via-orange-100 to-rose-100',
  livingroom: 'from-indigo-200 via-violet-100 to-amber-50',
};

const SCENE_EMOJI: Record<Scene, string> = {
  bedroom: '🛏️',
  lawn: '🌿',
  seaside: '🌊',
  livingroom: '🛋️',
};

// Each scene maps to a placeholder file under data/seed/photos/.
// If the file is missing, the <img> onError falls back to gradient-only mode.
const SCENE_IMAGE: Record<Scene, string> = {
  bedroom: 'scene_bedroom.jpg',
  lawn: 'scene_lawn.jpg',
  seaside: 'scene_seaside.jpg',
  livingroom: 'scene_livingroom.jpg',
};

function pickSceneByHour(hour: number): Scene {
  if (hour >= 5 && hour < 10) return 'bedroom';
  if (hour >= 10 && hour < 17) return 'lawn';
  if (hour >= 17 && hour < 20) return 'seaside';
  return 'livingroom';
}

function quoteKey(scene: Scene): string {
  if (scene === 'bedroom') return 'companion.morning_quote';
  if (scene === 'lawn') return 'companion.day_quote';
  if (scene === 'seaside') return 'companion.evening_quote';
  return 'companion.night_quote';
}

type Heart = { id: number; x: number; emoji: string };

const HEART_EMOJIS = ['❤️', '💕', '✨', '💖', '🌷'];

export default function CompanionPage() {
  const { t, locale } = useT();
  const [profile, setProfile] = useState<PetProfile | null>(null);
  const [scene, setScene] = useState<Scene>(() => pickSceneByHour(new Date().getHours()));
  const [overrode, setOverrode] = useState(false);
  const [hearts, setHearts] = useState<Heart[]>([]);
  const [pulse, setPulse] = useState(false);
  const heartIdRef = useRef(0);
  const lastTapRef = useRef(0);

  useEffect(() => {
    api.getProfile().then(setProfile).catch(() => undefined);
  }, []);

  // refresh suggested scene every 5 min if user hasn't overridden
  useEffect(() => {
    if (overrode) return;
    const id = setInterval(() => {
      setScene(pickSceneByHour(new Date().getHours()));
    }, 5 * 60 * 1000);
    return () => clearInterval(id);
  }, [overrode]);

  const handleTap = useCallback(() => {
    const now = Date.now();
    if (now - lastTapRef.current < 300) {
      // double-tap → burst of hearts + pulse
      lastTapRef.current = 0;
      setPulse(true);
      setTimeout(() => setPulse(false), 600);
      const newHearts: Heart[] = Array.from({ length: 6 }).map(() => {
        heartIdRef.current += 1;
        return {
          id: heartIdRef.current,
          x: 20 + Math.random() * 60,
          emoji: HEART_EMOJIS[Math.floor(Math.random() * HEART_EMOJIS.length)],
        };
      });
      setHearts((prev) => [...prev, ...newHearts]);
      // clean up these hearts after the animation finishes
      const cleanupIds = new Set(newHearts.map((h) => h.id));
      setTimeout(() => {
        setHearts((prev) => prev.filter((h) => !cleanupIds.has(h.id)));
      }, 1800);
    } else {
      lastTapRef.current = now;
    }
  }, []);

  const displayName = profile ? localizedName(profile, locale) : '';
  const avatar = photoUrl(profile?.profile_photo);
  const gradient = SCENE_GRADIENT[scene];
  const sceneSrc = photoUrl(SCENE_IMAGE[scene]);

  // Track which scenes have a working image (vs. missing → gradient fallback).
  // Starts optimistic; switches off on the first <img> error.
  const [sceneAvailable, setSceneAvailable] = useState<Record<Scene, boolean>>({
    bedroom: true,
    lawn: true,
    seaside: true,
    livingroom: true,
  });
  const hasSceneImage = sceneAvailable[scene];

  return (
    <div className="space-y-5">
      <header>
        <h1 className="font-serif text-2xl">{t('companion.title')}</h1>
        <p className="text-xs text-muted">{t('companion.subtitle')}</p>
      </header>

      {/* scene canvas */}
      <section
        onClick={handleTap}
        className={cn(
          'relative overflow-hidden rounded-3xl border border-soft shadow-sm bg-gradient-to-b transition-all duration-700 select-none cursor-pointer',
          gradient,
          pulse && 'scale-[1.015]',
        )}
        style={{ aspectRatio: '4 / 5' }}
        aria-label={t('companion.tap_hint')}
      >
        {/* scene image as backdrop (covers the canvas).  Hidden if the file
            is missing — we just fall through to the gradient + avatar. */}
        {hasSceneImage && sceneSrc && (
          <img
            src={sceneSrc}
            alt=""
            className={cn(
              'absolute inset-0 w-full h-full object-cover transition-transform duration-700',
              pulse && 'scale-105',
            )}
            onError={() =>
              setSceneAvailable((prev) => ({ ...prev, [scene]: false }))
            }
          />
        )}

        {/* soft gradient overlay so text + portrait stay readable on any image */}
        {hasSceneImage && (
          <div
            className="absolute inset-0 bg-gradient-to-b from-black/0 via-black/0 to-black/35 pointer-events-none"
            aria-hidden
          />
        )}

        {/* floating hearts overlay */}
        <div className="pointer-events-none absolute inset-0 overflow-hidden">
          {hearts.map((h) => (
            <span
              key={h.id}
              className="absolute bottom-12 text-3xl animate-heart-float"
              style={{ left: `${h.x}%` }}
            >
              {h.emoji}
            </span>
          ))}
        </div>

        {/* scene emoji big chip top-right */}
        <div className="absolute top-3 right-3 text-3xl select-none drop-shadow-sm">
          {SCENE_EMOJI[scene]}
        </div>

        {/* centerpiece — only show portrait when there's no scene image yet
            (when a scene image exists, IT IS the portrait — the AI avatar
            of the pet in that scene). */}
        {!hasSceneImage && (
          <div className="absolute inset-0 flex flex-col items-center justify-center px-6">
            {avatar ? (
              <div
                className={cn(
                  'rounded-full overflow-hidden ring-4 ring-white/80 shadow-lg w-48 h-48 transition-transform duration-700',
                  pulse && 'scale-110',
                )}
              >
                <img src={avatar} alt={displayName} className="w-full h-full object-cover" />
              </div>
            ) : (
              <div className="w-40 h-40 rounded-full bg-white/70 grid place-items-center text-5xl shadow-lg">
                🐕
              </div>
            )}
          </div>
        )}

        {/* mood quote — bottom-anchored so it works for both image + gradient modes */}
        <div className="absolute bottom-0 inset-x-0 p-5 pt-10">
          <p
            className={cn(
              'font-serif text-lg text-center max-w-xs mx-auto leading-relaxed',
              hasSceneImage ? 'text-white drop-shadow' : 'text-ink/90',
            )}
          >
            {t(quoteKey(scene), { name: displayName })}
          </p>
          <p
            className={cn(
              'mt-3 text-center text-[11px]',
              hasSceneImage ? 'text-white/80' : 'text-ink/60',
            )}
          >
            {t('companion.tap_hint')}
          </p>
        </div>
      </section>

      {/* scene picker */}
      <section>
        <div className="grid grid-cols-4 gap-2">
          {SCENES.map((s) => {
            const active = s === scene;
            return (
              <button
                key={s}
                onClick={() => {
                  setScene(s);
                  setOverrode(true);
                }}
                className={cn(
                  'rounded-2xl px-2 py-3 text-xs flex flex-col items-center gap-1 border transition',
                  active
                    ? 'border-accent/60 bg-accent/10 text-accent font-medium shadow-sm'
                    : 'border-soft bg-white text-muted hover:text-ink',
                )}
              >
                <span className="text-xl">{SCENE_EMOJI[s]}</span>
                <span>{t(`companion.scene.${s}`)}</span>
              </button>
            );
          })}
        </div>
        {overrode && (
          <button
            onClick={() => {
              setOverrode(false);
              setScene(pickSceneByHour(new Date().getHours()));
            }}
            className="mt-2 text-[11px] text-muted underline-offset-2 hover:underline"
          >
            ↻ auto
          </button>
        )}
      </section>

      {/* status hint about scene coverage */}
      {(() => {
        const ready = SCENES.filter((s) => sceneAvailable[s]).length;
        if (ready === SCENES.length) return null;
        return (
          <p className="text-center text-[11px] text-muted pt-2 pb-2 flex items-center justify-center gap-1">
            <Sparkles size={11} />
            {locale === 'zh'
              ? `${ready}/${SCENES.length} 场景已就位,其余生成中…`
              : `${ready}/${SCENES.length} scenes ready · more being generated…`}
          </p>
        );
      })()}
    </div>
  );
}
