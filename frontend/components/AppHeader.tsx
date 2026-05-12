'use client';

import LocaleSwitcher from './LocaleSwitcher';

/**
 * Top status row. Stays subtle on every page (mini brand on the left, locale
 * switcher on the right).  Avoid putting per-page nav here — that lives on the
 * page itself or in BottomNav.
 */
export default function AppHeader() {
  return (
    <div className="flex items-center justify-between pt-2 pb-1">
      <div className="leading-tight">
        <p className="text-[10px] uppercase tracking-[0.2em] text-muted">Echo</p>
      </div>
      <LocaleSwitcher />
    </div>
  );
}
