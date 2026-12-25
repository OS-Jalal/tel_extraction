// The same rules as tel_extraction/text.py: the ways of writing a Persian letter are alike in search.
const SAME: Record<string, string> = { ي: 'ی', ى: 'ی', ك: 'ک', ة: 'ه', أ: 'ا', إ: 'ا', آ: 'ا', ؤ: 'و' };
const DROPPED = /[\u064b-\u065f\u0670\u0640\u200c\u200d]/;

/** `map[i]` is where character i of `out` sits in the original, for marking what was found. */
export function foldWithMap(text: string): { out: string; map: number[] } {
  let out = '';
  const map: number[] = [];
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (DROPPED.test(c)) continue;
    const code = text.charCodeAt(i);
    const digit = code >= 0x6f0 && code <= 0x6f9 ? code - 0x6f0 : code >= 0x660 && code <= 0x669 ? code - 0x660 : -1;
    const lower = c.toLowerCase();
    out += digit >= 0 ? String(digit) : (SAME[c] ?? (lower.length === 1 ? lower : c));
    map.push(i);
  }
  map.push(text.length);
  return { out, map };
}
export const fold = (text: string) => foldWithMap(text).out;
export const words = (text: string) => [...new Set(fold(text).split(/\s+/).filter(Boolean))];
