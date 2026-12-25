import type { Day, Message } from './types';

const formatter = new Intl.NumberFormat('fa-IR');
export const number = (n: number) => formatter.format(n);
const persian = (options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat('fa-IR-u-ca-persian', options);
const full = persian({ weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
const monthName = persian({ month: 'long' });
const yearName = persian({ year: 'numeric' });
const clock = persian({ hour: '2-digit', minute: '2-digit' });
const numbers = new Intl.DateTimeFormat('en-u-ca-persian', { year: 'numeric', month: 'numeric' });

/** «چهارشنبه ۲ مهر ۱۴۰۴»; browsers put the year first when they order the parts themselves. */
export function dayText(date: string | Date, weekday = true): string {
  const p = Object.fromEntries(full.formatToParts(new Date(date)).map((x) => [x.type, x.value]));
  return `${weekday ? `${p.weekday} ` : ''}${p.day} ${p.month} ${p.year}`;
}
export const timeText = (date: string) => clock.format(new Date(date));
export function size(bytes: number): string {
  if (bytes >= 1e9) return `${number(Math.round(bytes / 1e8) / 10)} گیگابایت`;
  if (bytes >= 1e6) return `${number(Math.round(bytes / 1e5) / 10)} مگابایت`;
  return `${number(Math.max(1, Math.round(bytes / 1e3)))} کیلوبایت`;
}

export interface Month {
  key: string;
  name: string;
  year: string;
  count: number;
  first: string;
  last: string;
}
/** Days arrive as YYYY-MM-DD in the reader's zone; noon keeps them on the same day everywhere. */
export function months(days: Day[]): Month[] {
  const result = new Map<string, Month>();
  for (const { day, count } of days) {
    const at = new Date(`${day}T12:00:00`);
    const p = Object.fromEntries(numbers.formatToParts(at).map((x) => [x.type, x.value]));
    const key = `${p.year}-${p.month}`;
    const month = result.get(key);
    if (month) {
      month.count += count;
      month.last = day;
    } else {
      result.set(key, { key, name: monthName.format(at), year: yearName.format(at), count, first: day, last: day });
    }
  }
  return [...result.values()];
}
/** The UTC moment a local day starts or ends, in the form the archive stores. */
export function dayEdge(day: string, end = false): string {
  return new Date(`${day}T${end ? '23:59:59' : '00:00:00'}`).toISOString().replace('.000Z', 'Z');
}

/** Messages sent as one album become one group; others stand alone. */
export function groupAlbums(items: Message[]): Message[][] {
  const groups: Message[][] = [];
  const albums = new Map<string, Message[]>();
  for (const m of items) {
    const key = m.album && `${m.chat_id}:${m.album}`;
    const group = key ? albums.get(key) : undefined;
    if (group) group.push(m);
    else {
      groups.push([m]);
      if (key) albums.set(key, groups[groups.length - 1]);
    }
  }
  return groups;
}
