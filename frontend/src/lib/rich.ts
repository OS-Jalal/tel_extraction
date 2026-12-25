import { foldWithMap, words } from './fold';
import type { Entity } from './types';

export interface Piece {
  text: string;
  styles: string[];
  href?: string;
}

export function safeLink(url: string): string | null {
  try {
    const parsed = new URL(/^[a-z][a-z\d+.-]*:/i.test(url) ? url : `https://${url}`);
    return ['http:', 'https:', 'tg:'].includes(parsed.protocol) ? parsed.href : null;
  } catch {
    return null;
  }
}

function hits(text: string, search: string): [number, number][] {
  const wanted = words(search);
  if (!wanted.length) return [];
  const { out, map } = foldWithMap(text);
  return wanted.flatMap((word) => {
    const found: [number, number][] = [];
    for (let i = out.indexOf(word); i >= 0; i = out.indexOf(word, i + word.length)) {
      found.push([map[i], map[i + word.length - 1] + 1]);
    }
    return found;
  });
}

/** Splits the text where a format or a search hit starts or ends. */
export function pieces(text: string, entities: Entity[] = [], search = ''): Piece[] {
  const spans = [
    ...entities.map(([kind, offset, length, url]) => ({ kind, from: offset, to: offset + length, url })),
    ...hits(text, search).map(([from, to]) => ({ kind: 'mark', from, to, url: undefined })),
  ];
  const cuts = [...new Set([0, text.length, ...spans.flatMap((s) => [s.from, s.to])])]
    .filter((n) => n >= 0 && n <= text.length)
    .sort((a, b) => a - b);
  const result: Piece[] = [];
  for (let i = 0; i + 1 < cuts.length; i++) {
    const piece: Piece = { text: text.slice(cuts[i], cuts[i + 1]), styles: [] };
    for (const s of spans.filter((s) => s.from <= cuts[i] && s.to >= cuts[i + 1])) {
      if (s.kind === 'link' || s.kind === 'url') {
        const href = safeLink(s.url ?? text.slice(s.from, s.to));
        if (href) piece.href = href;
      } else if (s.kind !== 'hashtag') piece.styles.push(s.kind);
    }
    result.push(piece);
  }
  return result;
}
