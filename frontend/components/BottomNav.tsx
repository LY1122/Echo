'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Heart, BookHeart, MessageCircle, Sparkles, Users } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useT } from '@/lib/i18n';

const TABS = [
  { href: '/', i18n: 'nav.home', icon: Heart },
  { href: '/diary', i18n: 'nav.diary', icon: BookHeart },
  { href: '/ask', i18n: 'nav.ask', icon: MessageCircle },
  { href: '/companion', i18n: 'nav.companion', icon: Sparkles },
  { href: '/community', i18n: 'nav.community', icon: Users },
] as const;

export default function BottomNav() {
  const pathname = usePathname();
  const { t } = useT();

  return (
    <nav className="fixed bottom-0 inset-x-0 z-50 bg-white/85 backdrop-blur border-t border-soft pb-[env(safe-area-inset-bottom,0px)]">
      <ul className="flex justify-around items-stretch max-w-md mx-auto">
        {TABS.map((tab) => {
          const active =
            pathname === tab.href || (tab.href !== '/' && pathname.startsWith(tab.href));
          const Icon = tab.icon;
          return (
            <li key={tab.href} className="flex-1">
              <Link
                href={tab.href}
                className={cn(
                  'flex flex-col items-center justify-center min-h-[3.5rem] py-2 text-[11px]',
                  active ? 'text-accent' : 'text-muted hover:text-ink',
                )}
              >
                <Icon size={20} strokeWidth={active ? 2.4 : 1.8} />
                <span className="mt-1">{t(tab.i18n)}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
