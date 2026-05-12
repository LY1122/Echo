import './globals.css';
import type { Metadata, Viewport } from 'next';
import BottomNav from '@/components/BottomNav';
import AppHeader from '@/components/AppHeader';
import { LocaleProvider } from '@/lib/i18n';

export const metadata: Metadata = {
  title: 'Echo · Pet Memorial Companion',
  description: 'A gentle agentic AI pet memorial companion.',
};

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  maximumScale: 1,
  themeColor: '#faf7f2',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <LocaleProvider>
          <main className="max-w-md mx-auto min-h-screen safe-bottom px-4">
            <AppHeader />
            <div className="pt-2 pb-4">{children}</div>
          </main>
          <BottomNav />
        </LocaleProvider>
      </body>
    </html>
  );
}
