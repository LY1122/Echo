'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { api, type PetProfile } from '@/lib/api';
import { Heart, BookHeart, MessageCircle, Sun, Sparkles } from 'lucide-react';

export default function HomePage() {
  const [profile, setProfile] = useState<PetProfile | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getProfile()
      .then(setProfile)
      .catch((e) => setError(String(e)));
  }, []);

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <p className="text-xs uppercase tracking-widest text-muted">Echo · 回响</p>
        <h1 className="font-serif text-3xl">{profile ? `你好，${profile.name} 的家人` : '欢迎回来'}</h1>
        <p className="text-sm text-muted">把记忆悄悄留下来，在合适的时候归还给你。</p>
      </header>

      {error && (
        <div className="card text-sm text-red-700 bg-red-50 border-red-100">
          后端连接失败：{error}
          <p className="mt-2 text-muted">请先启动后端 (uvicorn) 并跑 bootstrap_seed 脚本。</p>
        </div>
      )}

      {profile && (
        <section className="card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-serif text-xl">{profile.name}</h2>
            <span className="text-xs text-muted">{profile.breed}</span>
          </div>
          <div className="text-sm text-ink/80 space-y-1">
            <p><span className="text-muted">性格 · </span>{profile.personality.join(' / ')}</p>
            <p><span className="text-muted">爱去 · </span>{profile.favorite_places.join('、')}</p>
            <p><span className="text-muted">爱做 · </span>{profile.favorite_activities.join('、')}</p>
          </div>
          <div className="flex flex-wrap gap-1.5 pt-1">
            {profile.physical_marks.slice(0, 3).map((m) => (
              <span key={m} className="tag">{m}</span>
            ))}
          </div>
        </section>
      )}

      <section className="grid grid-cols-2 gap-3">
        <Link href="/today" className="card flex flex-col gap-2 hover:shadow-md transition">
          <Sun size={22} className="text-accent" />
          <p className="font-medium">今天的回忆</p>
          <p className="text-xs text-muted">让 Echo 找一个属于今天的瞬间</p>
        </Link>
        <Link href="/diary" className="card flex flex-col gap-2 hover:shadow-md transition">
          <BookHeart size={22} className="text-accent" />
          <p className="font-medium">写一条日记</p>
          <p className="text-xs text-muted">文字 + 照片，会被慢慢记住</p>
        </Link>
        <Link href="/ask" className="card flex flex-col gap-2 hover:shadow-md transition">
          <MessageCircle size={22} className="text-accent" />
          <p className="font-medium">问一个问题</p>
          <p className="text-xs text-muted">"她最喜欢什么？"</p>
        </Link>
        <Link href="/diary" className="card flex flex-col gap-2 hover:shadow-md transition">
          <Heart size={22} className="text-accent" />
          <p className="font-medium">所有记忆</p>
          <p className="text-xs text-muted">浏览已经留下的日记</p>
        </Link>
      </section>

      <p className="text-center text-xs text-muted pt-4 flex items-center justify-center gap-1">
        <Sparkles size={12} /> Powered by multi-agent + LangGraph
      </p>
    </div>
  );
}
