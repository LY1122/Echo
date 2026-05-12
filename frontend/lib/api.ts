/**
 * Backend client. Goes through Next.js rewrite (/api/* → backend) so that
 * the browser never has to know the backend URL directly. Production drops
 * this in favor of a server-side fetcher with auth header forwarding.
 */

export type PetProfile = {
  user_id: string;
  pet_id: string;
  name: string;
  name_en?: string | null;
  nickname?: string | null;
  species: string;
  breed?: string;
  breed_en?: string | null;
  birthday?: string;
  passed_away?: string;
  profile_photo?: string | null;
  hero_photo?: string | null;
  personality: string[];
  personality_en?: string[];
  personality_tags?: string[];
  personality_tags_en?: string[];
  habits: string[];
  habits_en?: string[];
  physical_marks: string[];
  physical_marks_en?: string[];
  favorite_places: string[];
  favorite_places_en?: string[];
  favorite_activities: string[];
  favorite_activities_en?: string[];
  favorite_foods: string[];
  favorite_foods_en?: string[];
  key_people: string[];
  key_people_en?: string[];
  skills?: string[];
  skills_en?: string[];
  understood_words?: string[];
  understood_words_en?: string[];
  medical_history?: string[];
  medical_history_en?: string[];
};

export type DiaryEntry = {
  diary_id: string;
  user_id: string;
  pet_id: string;
  date: string;
  text: string;
  text_en?: string | null;
  photo_path?: string | null;
  extra_photos?: string[];
  image_description?: string | null;
  location?: string | null;
  activities: string[];
  emotions: string[];
  people: string[];
  tags: string[];
};

export type RetrievedChunk = {
  chunk_id: string;
  diary_id: string;
  text: string;
  score: number;
  metadata: Record<string, unknown>;
};

export type RetrievalResult = {
  query: string;
  sub_queries: string[];
  vector_candidates: RetrievedChunk[];
  reranked: RetrievedChunk[];
  final: RetrievedChunk[];
};

export type MemoryNarrative = {
  user_id: string;
  pet_id: string;
  generated_at: string;
  narrative: string;
  referenced_diary_ids: string[];
  grounding_entities: string[];
  avatar_image: string | null;
  context: {
    date: string;
    days_since_loss: number;
    weather: { summary: string; temperature_c: number; feeling: string; day_or_night: string };
    plan: { angle: string; retrieval_query: string };
    retrieval_summary: { sub_queries: string[]; n_vector_candidates: number; n_final: number };
  };
};

async function http<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text().catch(() => '');
    throw new Error(`HTTP ${res.status}: ${body || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getProfile: () => http<PetProfile>('/api/profile'),
  listDiaries: () => http<DiaryEntry[]>('/api/diary'),
  postDiary: async (form: FormData) => {
    const res = await fetch('/api/diary', { method: 'POST', body: form });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  },
  query: (q: string) =>
    http<RetrievalResult>('/api/query', { method: 'POST', body: JSON.stringify({ query: q }) }),
  generateToday: (today?: string) => {
    const url = today ? `/api/memories/today?today=${encodeURIComponent(today)}` : '/api/memories/today';
    return http<MemoryNarrative>(url, { method: 'POST' });
  },
  graphJson: () => http<{ nodes: Array<{ id: string; type: string; label: string }>; edges: Array<{ src: string; dst: string; type: string }> }>('/api/graph/json'),
  graphNode: (label: string) =>
    http<{ label: string; n: number; summary: string; diaries: DiaryEntry[] }>(
      `/api/graph/node/${encodeURIComponent(label)}`,
    ),
};
