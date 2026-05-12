'use client';

import { useT, type Locale } from '@/lib/i18n';
import { cn } from '@/lib/utils';

/**
 * Compact toggle in the top-right. Two pills (EN / 中). Click to switch.
 * Choice is persisted via the i18n provider (localStorage).
 */
export default function LocaleSwitcher() {
  const { locale, setLocale } = useT();

  const Pill = ({ value, label }: { value: Locale; label: string }) => {
    const active = locale === value;
    return (
      <button
        type="button"
        onClick={() => setLocale(value)}
        aria-pressed={active}
        aria-label={`Switch to ${value}`}
        className={cn(
          'min-w-[2.25rem] px-2 py-1 text-xs font-medium transition rounded-full',
          active
            ? 'bg-accent text-white shadow-sm'
            : 'text-muted hover:text-ink hover:bg-soft/80',
        )}
      >
        {label}
      </button>
    );
  };

  return (
    <div
      className="inline-flex items-center gap-1 rounded-full border border-soft bg-white/70 backdrop-blur px-1 py-1 shadow-sm"
      role="group"
    >
      <Pill value="en" label="EN" />
      <Pill value="zh" label="中" />
    </div>
  );
}
