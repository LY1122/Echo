/**
 * Static zh → en translation map for auto-extracted diary tags.
 *
 * Why static (not LLM translation):
 *   - tags are short, repeated, and rarely change → a dict is faster, free,
 *     deterministic, and works offline.
 *   - the LLM has already done the hard part (extracting concepts from prose);
 *     this is purely a display surface.
 *
 * Coverage strategy:
 *   - Hand-curated from every tag actually present in the 16 seed diaries
 *     (run `curl /api/diary | jq` to list).
 *   - Anything not in the dict falls back to the original Chinese so we never
 *     hide information. As the user adds new diaries, new tags can be added
 *     here over time.
 *
 * If we later add an English-side entity extractor on ingest, this file
 * disappears — call sites just switch to `entry.activities_en`.
 */

const ACTIVITY: Record<string, string> = {
  下楼: 'go downstairs',
  串门: 'visit',
  仰头看: 'look up',
  做workout: 'workout',
  '做 workout': 'workout',
  健身: 'workout',
  去狗公园: 'dog park',
  狗公园: 'dog park',
  叼玩具: 'carry a toy',
  吃饭: 'dinner',
  合照: 'photo together',
  吃: 'eat',
  嗅: 'sniff',
  坐: 'sit',
  坐着: 'sitting',
  切: 'slice',
  准备下午茶: 'afternoon tea',
  叼走: 'snatch and run',
  闻: 'sniff',
  套塑料袋: 'plastic bag mishap',
  寄养: 'kennel stay',
  开车: 'drive',
  戴假发: 'wear a wig',
  戴生日帽: 'birthday hat',
  搬家: 'move house',
  摇尾巴: 'tail wag',
  撑: 'brace up',
  歪头: 'head tilt',
  求婚: 'proposal',
  爬上椅子: 'climb on chair',
  生日: 'birthday',
  甩头: 'shake head',
  盯着: 'stare',
  看: 'look',
  看湖水: 'lake gaze',
  睡觉: 'sleep',
  租房车: 'rent an RV',
  穿衣服: 'get dressed',
  窜: 'dart',
  '装作什么都没发生': 'play it cool',
  视频: 'video call',
  趴在地上: 'lying down',
  跑: 'run',
  跳: 'jump',
  转圈圈: 'spin in circles',
  过圣诞: 'Christmas',
  过年: 'Lunar New Year',
  送别: 'see off',
  道别: 'say goodbye',
  隔离: 'quarantine',
};

const EMOTION: Record<string, string> = {
  不挣扎: "didn't struggle",
  不松口: "won't let go",
  不舍: 'reluctant',
  乖乖: 'well-behaved',
  争抢: 'tug-of-war',
  喜欢: 'loved it',
  困惑: 'confused',
  嫌弃: 'disdain',
  安静: 'quiet',
  忍不住: "couldn't resist",
  意识到: 'realized',
  愣愣地看: 'staring',
  我错了: "I'm sorry face",
  承受责任: 'bearing responsibility',
  放心: 'at ease',
  着急: 'anxious',
  确认: 'confirming',
  等待: 'waiting',
  装无辜: 'playing innocent',
  轻松: 'relieved',
  鬼鬼祟祟: 'sneaky',
};

const PEOPLE: Record<string, string> = {
  妈妈: 'Mom',
  爸爸: 'Dad',
  Rio: 'Rio',
  Jack: 'Jack',
  我: 'I',
  球球: 'Qiuqiu',
  爷爷: 'Grandpa',
  奶奶: 'Grandma',
};

/** Translate a Chinese tag to English; fall back to the original. */
export function translateTag(zh: string, kind: 'activity' | 'emotion' | 'people' = 'activity'): string {
  const dict = kind === 'emotion' ? EMOTION : kind === 'people' ? PEOPLE : ACTIVITY;
  return dict[zh] ?? zh;
}
