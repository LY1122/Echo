import './globals.css';
import type { Metadata, Viewport } from 'next';
import BottomNav from '@/components/BottomNav';

export const metadata: Metadata = {
  title: 'Echo · Pawever',
  description: '一个温柔的 agentic AI 宠物记忆陪伴助手',
};

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  maximumScale: 1,
  themeColor: '#faf7f2',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh">
      <body>
        <main className="max-w-md mx-auto min-h-screen safe-bottom px-4 pt-6">{children}</main>
        <BottomNav />
      </body>
    </html>
  );
}
