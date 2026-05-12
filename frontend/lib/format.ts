/** Small formatting helpers shared across pages. */

export function daysSince(isoDate: string | null | undefined, now: Date = new Date()): number | null {
  if (!isoDate) return null;
  const then = new Date(isoDate + 'T00:00:00');
  if (Number.isNaN(then.getTime())) return null;
  const ms = now.getTime() - then.getTime();
  return Math.max(0, Math.floor(ms / 86_400_000));
}

export function photoUrl(filename: string | null | undefined): string | null {
  if (!filename) return null;
  return `/api/photos/${encodeURIComponent(filename)}`;
}

export function prettyDate(iso: string, locale: 'en' | 'zh' = 'en'): string {
  const d = new Date(iso + 'T00:00:00');
  if (Number.isNaN(d.getTime())) return iso;
  if (locale === 'zh') {
    return `${d.getFullYear()} 年 ${d.getMonth() + 1} 月 ${d.getDate()} 日`;
  }
  return d.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' });
}
