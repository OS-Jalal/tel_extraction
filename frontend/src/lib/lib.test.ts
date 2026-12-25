import { describe, expect, it } from 'vitest';
import { EmbeddedSource } from './embedded';
import { fold, foldWithMap } from './fold';
import { dayText, groupAlbums, months, number, size } from './format';
import { pieces, safeLink } from './rich';
import type { Message } from './types';

const A = -1001;
const B = -1002;
const msg = (chat_id: number, id: number, text: string, extra: Partial<Message> = {}): Message => ({
  chat_id,
  id,
  text,
  date: `2026-01-0${id}T10:00:00Z`,
  ...extra,
});

describe('fold', () => {
  it('treats Persian variants alike, as the server does', () => {
    expect(fold('كتابي می‌روم ۱۲٣ Ab')).toBe('کتابی میروم 123 ab');
  });
  it('remembers where each character came from', () => {
    const { out, map } = foldWithMap('می‌روم');
    expect(out).toBe('میروم');
    expect(map).toEqual([0, 1, 3, 4, 5, 6]);
  });
});

describe('format', () => {
  it('writes Persian dates, digits and sizes', () => {
    expect(dayText('2025-09-24T10:00:00Z')).toBe('چهارشنبه ۲ مهر ۱۴۰۴');
    expect(number(1234)).toBe('۱٬۲۳۴');
    expect(size(2_500_000)).toBe('۲٫۵ مگابایت');
  });
  it('groups days into Persian months', () => {
    const result = months([
      { day: '2025-09-22', count: 1 },
      { day: '2025-09-23', count: 2 },
      { day: '2025-09-24', count: 3 },
    ]);
    expect(result.map((m) => [m.name, m.count, m.first])).toEqual([
      ['شهریور', 1, '2025-09-22'],
      ['مهر', 5, '2025-09-23'],
    ]);
  });
  it('shows an album as one card', () => {
    const groups = groupAlbums([
      msg(A, 1, 'x', { album: 'g' }),
      msg(A, 2, '', { album: 'g', date: '2026-01-01T10:00:00Z' }),
      msg(B, 3, '', { album: 'g' }),
    ]);
    expect(groups.map((g) => g.map((m) => m.id))).toEqual([[1, 2], [3]]);
  });
});

describe('rich text', () => {
  it('splits at format and search edges', () => {
    const result = pieces('سلام دنیا', [['bold', 0, 4]], 'دنیا');
    expect(result.map((p) => [p.text, p.styles])).toEqual([['سلام', ['bold']], [' ', []], ['دنیا', ['mark']]]);
  });
  it('never links a script address', () => {
    expect(safeLink('javascript:alert(1)')).toBeNull();
    expect(safeLink('example.com')).toBe('https://example.com/');
    expect(pieces('x', [['link', 0, 1, 'javascript:alert(1)']], '')[0].href).toBeUndefined();
  });
});

describe('embedded source', () => {
  const source = () =>
    new EmbeddedSource({
      chats: [],
      synced_at: null,
      messages: [
        ...[1, 2, 3, 4].map((i) => msg(A, i, `a${i}`)),
        msg(B, 1, 'كتاب‌خانه ۵۰%', { media: { kind: 'voice' } }),
        msg(B, 2, 'http://a.test', { entities: [['url', 0, 13]], media: { kind: 'photo' } }),
      ],
    });

  it('pages from the newest back, in date order', async () => {
    const page = await source().messages({}, { limit: 2 });
    expect(page.items.map((m) => m.text)).toEqual(['a3', 'a4']);
    expect(page.total).toBe(6);
    expect(page.newer).toBeNull();
    const older = await source().messages({}, { before: page.older!, limit: 3 });
    expect(older.items.map((m) => [m.chat_id, m.id])).toEqual([[A, 1], [B, 2], [A, 2]]);
    const around = await source().messages({ chat: A }, { around: '2026-01-03T00:00:00Z|-9007199254740991|0', limit: 2 });
    expect(around.items.map((m) => m.text)).toEqual(['a2', 'a3']);
  });

  it('searches and filters like the server', async () => {
    const texts = async (q: object) => (await source().messages(q, {})).items.map((m) => m.text);
    expect(await texts({ text: 'کتابخانه 50%' })).toEqual(['كتاب‌خانه ۵۰%']);
    expect(await texts({ kind: 'audio' })).toEqual(['كتاب‌خانه ۵۰%']);
    expect(await texts({ kind: 'link' })).toEqual(['http://a.test']);
    expect(await texts({ kind: 'visual' })).toEqual(['http://a.test']);
    expect(await texts({ since: '2026-01-02', until: '2026-01-02', chat: A })).toEqual(['a2']);
  });
});
