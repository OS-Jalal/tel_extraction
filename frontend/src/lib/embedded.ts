import { fold, words } from './fold';
import type { Chat, Cursor, Day, Message, Page, Query, Source, Stats } from './types';

export interface Archive {
  chats: Chat[];
  synced_at: string | null;
  messages: Message[];
}
const GROUPS: Record<string, string> = { photo: 'photo', sticker: 'photo', video: 'video', gif: 'video', audio: 'audio', voice: 'audio', file: 'file' };

type Key = [string, number, number];
const keyOf = (m: Message): Key => [m.date, m.chat_id, m.id];
const compare = (a: Key, b: Key) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : a[1] - b[1] || a[2] - b[2]);
const cursorOf = (m: Message) => `${m.date}|${m.chat_id}|${m.id}`;
function parse(cursor: string): Key {
  const [date, chat, id] = cursor.split('|');
  return [date, Number(chat), Number(id)];
}
/** Index of the first message at or after the key. */
function position(list: Message[], key: Key, after = false): number {
  let low = 0;
  let high = list.length;
  while (low < high) {
    const middle = (low + high) >> 1;
    const order = compare(keyOf(list[middle]), key);
    if (order < 0 || (after && order === 0)) low = middle + 1;
    else high = middle;
  }
  return low;
}

/** Reads an exported page's own data, with the same filters and paging as the server. */
export class EmbeddedSource implements Source {
  readonly writable = false;
  private sorted: Message[];
  private folded = new WeakMap<Message, string>();
  private byId = new Map<string, Message>();
  private cache: { key: string; list: Message[] } | null = null;

  constructor(private archive: Archive) {
    this.sorted = [...archive.messages].sort((a, b) => compare(keyOf(a), keyOf(b)));
    for (const m of this.sorted) this.byId.set(`${m.chat_id}:${m.id}`, m);
  }

  private words(m: Message): string {
    let value = this.folded.get(m);
    if (value === undefined) {
      const parts = [m.text, m.media?.name, m.poll?.question, ...(m.poll?.options ?? []), m.preview?.title, m.preview?.description, m.extra?.title];
      value = fold(parts.filter(Boolean).join('\n'));
      this.folded.set(m, value);
    }
    return value;
  }

  private filtered(q: Query): Message[] {
    const key = JSON.stringify(q);
    if (this.cache?.key === key) return this.cache.list;
    const wanted = words(q.text ?? '');
    const until = q.until && (q.until.includes('T') ? q.until : `${q.until}U`);
    const list = this.sorted.filter((m) => {
      const kind = GROUPS[m.media?.kind ?? ''];
      if (q.chat != null && m.chat_id !== q.chat) return false;
      if (q.kind && q.kind !== 'all') {
        if (q.kind === 'link') {
          if (!m.entities?.some(([k]) => k === 'url' || k === 'link')) return false;
        } else if (q.kind === 'visual' ? kind !== 'photo' && kind !== 'video' : kind !== q.kind) return false;
      }
      if (q.since && m.date < q.since) return false;
      if (until && m.date > until) return false;
      if ((q.marked && !m.mark) || (q.tag && !m.mark?.tags.includes(q.tag))) return false;
      if (q.topic != null && m.topic !== q.topic) return false;
      return wanted.every((word) => this.words(m).includes(word));
    });
    this.cache = { key, list };
    return list;
  }

  async chats() {
    return this.archive.chats;
  }

  async messages(q: Query, { before, after, around, limit = 50 }: Cursor): Promise<Page> {
    const list = this.filtered(q);
    let from: number;
    let to: number;
    if (around) {
      const middle = position(list, parse(around));
      from = Math.max(0, middle - Math.floor(limit / 2));
      to = Math.min(list.length, from + limit);
    } else if (after) {
      from = position(list, parse(after), true);
      to = Math.min(list.length, from + limit);
    } else {
      to = before ? position(list, parse(before)) : list.length;
      from = Math.max(0, to - limit);
    }
    const items = list.slice(from, to).map((m) => {
      const parent = m.reply_to && this.byId.get(`${m.chat_id}:${m.reply_to}`);
      return parent ? { ...m, reply: { text: parent.text.slice(0, 80), media: parent.media?.kind, date: parent.date } } : m;
    });
    return {
      items,
      older: from > 0 && items.length ? cursorOf(items[0]) : null,
      newer: to < list.length && items.length ? cursorOf(items[items.length - 1]) : null,
      total: list.length,
    };
  }

  async days(q: Query): Promise<Day[]> {
    const counts = new Map<string, number>();
    for (const m of this.filtered(q)) {
      const at = new Date(m.date);
      const day = `${at.getFullYear()}-${String(at.getMonth() + 1).padStart(2, '0')}-${String(at.getDate()).padStart(2, '0')}`;
      counts.set(day, (counts.get(day) ?? 0) + 1);
    }
    return [...counts].map(([day, count]) => ({ day, count })).sort((a, b) => (a.day < b.day ? -1 : 1));
  }

  async stats(chat: number | null): Promise<Stats> {
    const list = this.filtered({ chat });
    const kinds: Record<string, number> = {};
    let bytes = 0;
    for (const m of list) {
      const kind = GROUPS[m.media?.kind ?? ''];
      if (kind) kinds[kind] = (kinds[kind] ?? 0) + 1;
      bytes += m.media?.size ?? 0;
    }
    const top = list.filter((m) => m.views).sort((a, b) => b.views! - a.views!).slice(0, 5);
    return { messages: list.length, bytes, kinds, top };
  }

  async tags() {
    return [];
  }
}
