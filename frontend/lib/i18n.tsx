'use client';

/**
 * Tiny i18n layer.
 *
 * Why hand-rolled (not next-intl): we want a single, swappable seam.
 * Production drops in: route-based locale prefix + lazy-loaded JSON + ICU
 * pluralization — call sites unchanged (still `useT()`).
 *
 * Default = English (target audience is bilingual zh-CN + en-US).
 */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

export type Locale = 'en' | 'zh';
export const SUPPORTED_LOCALES: Locale[] = ['en', 'zh'];
export const DEFAULT_LOCALE: Locale = 'en';

// ---------- dictionary ----------

type Dict = Record<string, string>;

const en: Dict = {
  // brand
  'brand.tagline': 'Let memory return softly.',
  'brand.echo': 'Echo',
  'brand.echo_subtitle': 'Pet Memorial Companion',

  // nav
  'nav.home': 'Home',
  'nav.diary': 'Diary',
  'nav.ask': 'Ask',
  'nav.companion': 'Companion',
  'nav.community': 'Community',
  'nav.today': 'Today',

  // home
  'home.greeting_family': "Hi, {name}'s family",
  'home.greeting_fallback': 'Welcome back',
  'home.days_since': 'Day {n} without {name}',
  'home.todays_memory': "Today's memory",
  'home.todays_memory_sub': 'Let Echo find a moment that belongs to today',
  'home.write_diary': 'Write a diary',
  'home.write_diary_sub': 'Words + photos, gently remembered',
  'home.ask_anything': 'Ask anything',
  'home.ask_anything_sub': '"What did she love most?"',
  'home.all_memories': 'All memories',
  'home.all_memories_sub': 'Browse what has been kept',
  'home.profile_card_breed_unknown': 'Pet',
  'home.profile_personality': 'Personality',
  'home.profile_loved_places': 'Loved going',
  'home.profile_loved_activities': 'Loved doing',
  'home.profile_loved_foods': 'Loved eating',
  'home.profile_skills': 'Knew how to',
  'home.profile_marks': 'Little marks',
  'home.profile_open': 'See full profile',
  'home.error_backend': 'Cannot reach the backend',
  'home.error_backend_hint': 'Make sure uvicorn is running and bootstrap_seed has been run.',
  'home.powered_by': 'Multi-agent · LangGraph · RAG',

  // diary list
  'diary.title': 'Diaries',
  'diary.subtitle': 'Every entry is a tiny shard of memory.',
  'diary.empty': 'No diaries yet. Write the first one.',
  'diary.add_new': 'Write new',
  'diary.activities': 'Activities',
  'diary.emotions': 'Feelings',
  'diary.places': 'Places',
  'diary.loading': 'Loading…',

  // today
  'today.title': "Today's whisper",
  'today.subtitle': 'A small thing brought back, just for today.',
  'today.generate': 'Pull a memory',
  'today.generating': 'Echo is listening to today…',
  'today.weather': 'Weather',
  'today.referenced': 'From these diaries',
  'today.grounded_on': 'Grounded on',
  'today.regenerate': 'Try another angle',

  // ask
  'ask.title': 'Ask',
  'ask.subtitle': 'Ask anything you remember — or forgot.',
  'ask.placeholder': 'e.g. What did she do at the dog park?',
  'ask.send': 'Ask',
  'ask.searching': 'Searching memories…',
  'ask.results': 'Most relevant memories',
  'ask.no_results': 'No memories matched. Try another phrasing.',
  'ask.subqueries': 'Searched as',

  // companion
  'companion.title': 'Companion',
  'companion.subtitle': 'A small window into where she is now.',
  'companion.scene.bedroom': 'Bedroom',
  'companion.scene.lawn': 'Lawn',
  'companion.scene.seaside': 'Seaside',
  'companion.scene.livingroom': 'Living room',
  'companion.tap_hint': 'Double-tap to send love',
  'companion.morning_quote': 'She is curled up by the window, sunlight on her ears.',
  'companion.day_quote': 'She is running, ears flapping, tail like a tiny propeller.',
  'companion.evening_quote': 'She is darting across the beach, chasing the seagulls into the sunset.',
  'companion.night_quote': 'She is chasing her favorite toy across the living room, little hips swinging.',
  'companion.coming_avatar': 'AI portrait is being generated…',

  // community
  'community.title': 'Community',
  'community.subtitle': 'Share, ask, and grieve together — soon.',
  'community.coming_soon': 'Coming soon',
  'community.coming_soon_blurb':
    'A small, warm place where families share photos, health notes, and the everyday joy of living with a pet — and after.',

  // misc
  'common.back': 'Back',
};

const zh: Dict = {
  'brand.tagline': '让记忆轻轻归来。',
  'brand.echo': 'Echo',
  'brand.echo_subtitle': '回响',

  'nav.home': '主页',
  'nav.diary': '日记',
  'nav.ask': '询问',
  'nav.companion': '陪伴',
  'nav.community': '社区',
  'nav.today': '今日',

  'home.greeting_family': '你好,{name} 的家人',
  'home.greeting_fallback': '欢迎回来',
  'home.days_since': '{name} 离开的第 {n} 天',
  'home.todays_memory': '今天的回忆',
  'home.todays_memory_sub': '让 Echo 找一个属于今天的瞬间',
  'home.write_diary': '写一条日记',
  'home.write_diary_sub': '文字 + 照片,会被慢慢记住',
  'home.ask_anything': '问一个问题',
  'home.ask_anything_sub': '"她最喜欢什么?"',
  'home.all_memories': '所有记忆',
  'home.all_memories_sub': '浏览已经留下的日记',
  'home.profile_card_breed_unknown': '宠物',
  'home.profile_personality': '性格',
  'home.profile_loved_places': '爱去',
  'home.profile_loved_activities': '爱做',
  'home.profile_loved_foods': '爱吃',
  'home.profile_skills': '会的小本事',
  'home.profile_marks': '身上的印记',
  'home.profile_open': '查看完整档案',
  'home.error_backend': '后端连接失败',
  'home.error_backend_hint': '请先启动 uvicorn,并跑过 bootstrap_seed。',
  'home.powered_by': 'Multi-agent · LangGraph · RAG',

  'diary.title': '日记',
  'diary.subtitle': '每一条,都是一片小小的记忆碎片。',
  'diary.empty': '还没有日记。写下第一条吧。',
  'diary.add_new': '写新日记',
  'diary.activities': '动作',
  'diary.emotions': '情绪',
  'diary.places': '地点',
  'diary.loading': '加载中…',

  'today.title': '今日小语',
  'today.subtitle': '这一刻,Echo 替你想起一件小事。',
  'today.generate': '取出一段回忆',
  'today.generating': 'Echo 在听今天的样子…',
  'today.weather': '今日天气',
  'today.referenced': '取自这些日记',
  'today.grounded_on': '基于',
  'today.regenerate': '换个角度再说一遍',

  'ask.title': '询问',
  'ask.subtitle': '问任何你记得的,或者忘了的事。',
  'ask.placeholder': '比如:她在狗公园都做什么?',
  'ask.send': '问',
  'ask.searching': '正在翻找记忆…',
  'ask.results': '最相关的几段记忆',
  'ask.no_results': '没找到对应的记忆。换个说法试试。',
  'ask.subqueries': '系统是这样搜的',

  'companion.title': '陪伴',
  'companion.subtitle': '一扇小小的窗,看看她在那边的样子。',
  'companion.scene.bedroom': '卧室',
  'companion.scene.lawn': '草坪',
  'companion.scene.seaside': '海边',
  'companion.scene.livingroom': '客厅',
  'companion.tap_hint': '双击屏幕,送她一个抱抱',
  'companion.morning_quote': '她蜷在窗边,阳光落在耳朵上。',
  'companion.day_quote': '她在跑,耳朵翻飞,小尾巴像螺旋桨。',
  'companion.evening_quote': '她在沙滩上撒欢,追着海鸥跑向夕阳。',
  'companion.night_quote': '她在客厅追着最爱的玩具,小屁股一抖一抖的。',
  'companion.coming_avatar': 'AI 形象正在生成…',

  'community.title': '社区',
  'community.subtitle': '一起分享、提问、互相陪伴 —— 即将上线。',
  'community.coming_soon': '即将上线',
  'community.coming_soon_blurb':
    '一个温柔的小广场。家人之间可以分享照片、记录病情、聊聊日常 —— 也聊聊那个走在前面的小家伙。',

  'common.back': '返回',
};

const DICT: Record<Locale, Dict> = { en, zh };

// ---------- context ----------

type Ctx = {
  locale: Locale;
  setLocale: (l: Locale) => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
};

const I18nContext = createContext<Ctx | null>(null);

const STORAGE_KEY = 'echo.locale';

export function LocaleProvider({ children }: { children: ReactNode }) {
  // SSR-safe: start with default; sync to localStorage on mount.
  const [locale, setLocaleState] = useState<Locale>(DEFAULT_LOCALE);

  useEffect(() => {
    try {
      const saved = (typeof window !== 'undefined'
        ? window.localStorage.getItem(STORAGE_KEY)
        : null) as Locale | null;
      if (saved && SUPPORTED_LOCALES.includes(saved)) {
        setLocaleState(saved);
      }
    } catch {
      // ignore
    }
  }, []);

  const setLocale = useCallback((l: Locale) => {
    setLocaleState(l);
    try {
      window.localStorage.setItem(STORAGE_KEY, l);
      document.documentElement.lang = l === 'zh' ? 'zh' : 'en';
    } catch {
      // ignore
    }
  }, []);

  // keep <html lang> in sync on mount too
  useEffect(() => {
    document.documentElement.lang = locale === 'zh' ? 'zh' : 'en';
  }, [locale]);

  const t = useCallback(
    (key: string, vars?: Record<string, string | number>) => {
      const tpl = DICT[locale][key] ?? DICT.en[key] ?? key;
      if (!vars) return tpl;
      return tpl.replace(/\{(\w+)\}/g, (_, k) => String(vars[k] ?? `{${k}}`));
    },
    [locale],
  );

  const value = useMemo<Ctx>(() => ({ locale, setLocale, t }), [locale, setLocale, t]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useT() {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error('useT must be used inside <LocaleProvider>');
  return ctx;
}

// Helper to choose a display name across locales (e.g. "Maggie" vs "蛋蛋")
export function localizedName(profile: { name: string; name_en?: string | null }, locale: Locale) {
  if (locale === 'en' && profile.name_en) return profile.name_en;
  return profile.name;
}

/**
 * Pick a localized string. In `en` locale, prefer `en` when non-empty;
 * otherwise fall back to the primary (Chinese) value.
 */
export function pickStr(
  primary: string | null | undefined,
  en: string | null | undefined,
  locale: Locale,
): string {
  if (locale === 'en' && en) return en;
  return primary || '';
}

/**
 * Pick a localized list. In `en` locale, prefer `en` when non-empty;
 * otherwise fall back to the primary list.
 */
export function pickList<T>(
  primary: T[] | null | undefined,
  en: T[] | null | undefined,
  locale: Locale,
): T[] {
  if (locale === 'en' && en && en.length > 0) return en;
  return primary || [];
}
