'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Heart, BookHeart, MessageCircle, Sun } from 'lucide-react';
import { cn } from '@/lib/utils';

const tabs = [
  { href: '/', label: '主页', icon: Heart },
  { href: '/diary', label: '日记', icon: BookHeart },
  { href: '/ask', label: '询问', icon: MessageCircle },
  { href: '/today', label: '今日', icon: Sun },
];

export default function BottomNav() {
  const pathname = usePathname();
  return (
    <nav className="fixed bottom-0 inset-x-0 bg-white border-t border-soft z-50 pb-[env(safe-area-inset-bottom,0px)]">
      <ul className="flex justify-around items-stretch max-w-md mx-auto">
        {tabs.map((t) => {
          const active = pathname === t.href || (t.href !== '/' && pathname.startsWith(t.href));
          const Icon = t.icon;
          return (
            <li key={t.href} className="flex-1">
              <Link
                href={t.href}
                className={cn(
                  'flex flex-col items-center justify-center min-h-[3.5rem] py-2 text-xs',
                  active ? 'text-accent' : 'text-muted hover:text-ink',
                )}
              >
                <Icon size={20} strokeWidth={active ? 2.4 : 1.8} />
                <span className="mt-1">{t.label}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
