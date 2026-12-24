'use strict';
// Shows window.ARCHIVE. Text from the channel only ever becomes text nodes, never HTML.
(() => {
  const { chat, messages } = window.ARCHIVE;
  const $ = (id) => document.getElementById(id);
  const el = (tag, props = {}, ...children) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children.filter((c) => c !== null && c !== undefined));
    return node;
  };
  const number = new Intl.NumberFormat('fa-IR');
  const format = (options) => new Intl.DateTimeFormat('fa-IR-u-ca-persian', options);
  const dateParts = format({ weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
  /** «چهارشنبه ۲ مهر ۱۴۰۴»; browsers put the year first when they order the parts themselves. */
  function dateText(at, weekday = true) {
    const p = Object.fromEntries(dateParts.formatToParts(at).map((x) => [x.type, x.value]));
    return `${weekday ? `${p.weekday} ` : ''}${p.day} ${p.month} ${p.year}`;
  }
  const monthName = format({ month: 'long' });
  const yearName = format({ year: 'numeric' });
  const time = format({ hour: '2-digit', minute: '2-digit' });
  const parts = new Intl.DateTimeFormat('en-u-ca-persian', { year: 'numeric', month: 'numeric' });

  const KINDS = [['all', 'همه'], ['photo', 'عکس'], ['video', 'ویدیو'], ['audio', 'صدا'], ['file', 'فایل'], ['link', 'پیوند']];
  const GROUP = { photo: 'photo', video: 'video', gif: 'video', audio: 'audio', voice: 'audio', file: 'file', sticker: 'photo' };
  const SKIPPED = { size: 'به‌خاطر حجم زیاد ذخیره نشده', protected: 'صاحب کانال اجازه‌ی ذخیره نداده', deleted: 'از تلگرام حذف شده' };
  const NAMES = { photo: 'عکس', video: 'ویدیو', gif: 'گیف', audio: 'صدا', voice: 'پیام صوتی', file: 'فایل', sticker: 'استیکر' };

  // ي/ی, ك/ک, digits, half-spaces and short vowels are written in several ways; search treats them alike.
  // One character always becomes one character or none, and `map` remembers where each came from.
  const SAME = { ي: 'ی', ى: 'ی', ك: 'ک', ة: 'ه', أ: 'ا', إ: 'ا', آ: 'ا', ؤ: 'و' };
  function fold(text) {
    let out = '';
    const map = [];
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (/[\u064b-\u065f\u0670\u0640\u200c\u200d]/.test(c)) continue;
      const code = text.charCodeAt(i);
      const digit = code >= 0x6f0 && code <= 0x6f9 ? code - 0x6f0 : code >= 0x660 && code <= 0x669 ? code - 0x660 : -1;
      const lower = c.toLowerCase();
      out += digit >= 0 ? digit : SAME[c] ?? (lower.length === 1 ? lower : c);
      map.push(i);
    }
    map.push(text.length);
    return { out, map };
  }

  const byId = new Map();
  for (const m of messages) {
    const at = new Date(m.date);
    m.at = at;
    m.day = dateText(at);
    const p = Object.fromEntries(parts.formatToParts(at).map((x) => [x.type, x.value]));
    m.month = `${p.year}-${p.month}`;
    m.folded = fold([m.text, m.media?.name, m.poll && [m.poll.question, ...m.poll.options].join(' ')].filter(Boolean).join('\n')).out;
    byId.set(m.id, m);
  }

  function safeLink(url) {
    try {
      const parsed = new URL(/^[a-z][a-z\d+.-]*:/i.test(url) ? url : `https://${url}`);
      return ['http:', 'https:', 'tg:'].includes(parsed.protocol) ? parsed.href : null;
    } catch {
      return null;
    }
  }

  /** Splits the text where a format or a search hit starts or ends, then wraps each piece. */
  function rich(text, entities = [], hits = []) {
    const spans = [...entities.map(([kind, offset, length, url]) => ({ kind, from: offset, to: offset + length, url })), ...hits.map(([from, to]) => ({ kind: 'mark', from, to }))];
    const cuts = [...new Set([0, text.length, ...spans.flatMap((s) => [s.from, s.to])])].filter((n) => n >= 0 && n <= text.length).sort((a, b) => a - b);
    const out = document.createDocumentFragment();
    for (let i = 0; i + 1 < cuts.length; i++) {
      const piece = text.slice(cuts[i], cuts[i + 1]);
      let node = document.createTextNode(piece);
      for (const s of spans.filter((s) => s.from <= cuts[i] && s.to >= cuts[i + 1])) {
        if (s.kind === 'link' || s.kind === 'url') {
          const href = safeLink(s.url ?? text.slice(s.from, s.to));
          if (href) node = el('a', { href, target: '_blank', rel: 'noopener noreferrer' }, node);
        } else if (s.kind === 'spoiler') {
          const cover = el('button', { type: 'button', className: 'spoiler', ariaLabel: 'نمایش متن پنهان' }, node);
          cover.onclick = () => cover.replaceWith(...cover.childNodes);
          node = cover;
        } else if (s.kind !== 'hashtag') {
          const tag = { bold: 'strong', italic: 'em', underline: 'u', strike: 's', code: 'code', pre: 'code', quote: 'span', mark: 'mark' }[s.kind];
          if (tag) node = el(tag, { className: s.kind === 'pre' || s.kind === 'quote' ? s.kind : '' }, node);
        }
      }
      out.append(node);
    }
    return out;
  }

  function hitsIn(text) {
    if (!state.words.length) return [];
    const { out, map } = fold(text);
    return state.words.flatMap((word) => {
      const found = [];
      for (let i = out.indexOf(word); i >= 0; i = out.indexOf(word, i + word.length)) found.push([map[i], map[i + word.length - 1] + 1]);
      return found;
    });
  }

  const size = (bytes) => (bytes >= 1e6 ? `${number.format(Math.round(bytes / 1e5) / 10)} مگابایت` : `${number.format(Math.max(1, Math.round(bytes / 1e3)))} کیلوبایت`);
  function mediaNode(media) {
    const label = `${NAMES[media.kind]}${media.name ? ` ${media.name}` : ''}`;
    if (!media.path) return el('p', { className: 'note' }, `${label}: ${SKIPPED[media.skipped] ?? 'هنوز ذخیره نشده'}`);
    const src = media.path.split('/').map(encodeURIComponent).join('/');
    const shape = media.width && media.height ? { width: media.width, height: media.height } : {};
    if (media.kind === 'photo' || (media.kind === 'sticker' && media.mime?.startsWith('image/'))) {
      return el('a', { href: src, target: '_blank' }, el('img', { src, alt: 'عکس پیام، باز کردن در اندازه‌ی کامل', loading: 'lazy', ...shape }));
    }
    if (media.kind === 'video' || media.kind === 'gif') return el('video', { src, controls: true, preload: 'metadata', loop: media.kind === 'gif', ...shape });
    if (media.kind === 'audio' || media.kind === 'voice') return el('audio', { src, controls: true, preload: 'none' });
    return el('p', {}, el('a', { href: src, download: media.name ?? '' }, label), media.size ? ` (${size(media.size)})` : '');
  }

  function card(m) {
    const node = el('article', { id: `m${m.id}`, tabIndex: -1 });
    if (m.forwarded) node.append(el('p', { className: 'note' }, 'بازفرستاده'));
    const parent = byId.get(m.reply_to);
    if (parent) {
      const words = parent.text.replace(/\s+/g, ' ').slice(0, 60) || NAMES[parent.media?.kind] || 'پیام';
      node.append(el('p', { className: 'note' }, 'در پاسخ به ', el('button', { type: 'button', className: 'link', onclick: () => goTo(parent.id) }, words)));
    }
    if (m.media) node.append(mediaNode(m.media));
    if (m.text) node.append(el('p', { className: 'text', dir: 'auto' }, rich(m.text, m.entities, hitsIn(m.text))));
    if (m.poll) node.append(el('p', { className: 'text', dir: 'auto' }, m.poll.question), el('ol', {}, ...m.poll.options.map((o) => el('li', { dir: 'auto' }, o))));
    const foot = el('footer', {}, el('time', { dateTime: m.date }, time.format(m.at)));
    if (m.sender && m.sender !== chat.title) foot.append(el('span', { dir: 'auto' }, m.sender));
    if (m.views) foot.append(el('span', {}, `${number.format(m.views)} بازدید`));
    if (m.edited) foot.append(el('span', {}, 'ویرایش‌شده'));
    node.append(foot);
    return node;
  }

  // ---- only a window of the list is in the page, so large archives stay fast
  const STEP = 60;
  const state = { kind: 'all', words: [], shown: messages, from: 0, to: 0 };
  const list = $('list');
  const top = el('div', { className: 'edge' });
  const bottom = el('div', { className: 'edge' });

  function cards(from, to) {
    const out = document.createDocumentFragment();
    for (let i = from; i < to; i++) {
      const m = state.shown[i];
      if (i === 0 || state.shown[i - 1].day !== m.day) out.append(el('h2', { className: 'day' }, m.day));
      out.append(card(m));
    }
    return out;
  }
  function show(index) {
    state.from = Math.max(0, index - 10);
    state.to = Math.min(state.shown.length, index + STEP);
    list.replaceChildren(top, cards(state.from, state.to), bottom);
    watch();
  }
  const edges = new IntersectionObserver((entries) => {
    for (const { isIntersecting, target } of entries) {
      if (!isIntersecting) continue;
      if (target === bottom && state.to < state.shown.length) {
        const to = Math.min(state.shown.length, state.to + STEP);
        bottom.before(cards(state.to, to));
        state.to = to;
      } else if (target === top && state.from > 0) {
        const from = Math.max(0, state.from - STEP);
        const height = document.documentElement.scrollHeight;
        const y = scrollY;
        top.after(cards(from, state.from));
        state.from = from;
        scrollTo({ top: y + document.documentElement.scrollHeight - height, behavior: 'instant' });
      }
    }
    watch();
  }, { rootMargin: '900px' });
  /** Observing again makes the observer report an edge that is still in view. */
  function watch() {
    edges.disconnect();
    if (state.from > 0) edges.observe(top);
    if (state.to < state.shown.length) edges.observe(bottom);
  }

  function goTo(id) {
    let index = state.shown.findIndex((m) => m.id === id);
    if (index < 0) {
      $('q').value = '';
      Object.assign(state, { kind: 'all', words: [] });
      apply();
      index = state.shown.findIndex((m) => m.id === id);
    }
    show(index);
    const node = $(`m${id}`);
    node.classList.add('found');
    node.scrollIntoView();
    node.focus({ preventScroll: true });
    setTimeout(() => node.classList.remove('found'), 1600);
  }

  const matches = (m) =>
    (state.kind === 'all' || (state.kind === 'link' ? m.entities?.some(([k]) => k === 'url' || k === 'link') : GROUP[m.media?.kind] === state.kind)) &&
    state.words.every((word) => m.folded.includes(word));

  function apply() {
    state.shown = messages.filter(matches);
    const filtered = state.kind !== 'all' || state.words.length > 0;
    $('count').textContent = state.shown.length ? (filtered ? `${number.format(state.shown.length)} پیام پیدا شد` : '') : 'پیامی پیدا نشد. واژه‌ی دیگری بنویس یا «همه» را انتخاب کن.';
    for (const button of $('kinds').children) button.setAttribute('aria-pressed', button.dataset.kind === state.kind);
    drawMonths();
    show(0);
    scrollTo({ top: 0, behavior: 'instant' });
  }

  function drawMonths() {
    const counts = new Map();
    state.shown.forEach((m, index) => {
      const entry = counts.get(m.month) ?? { index, at: m.at, count: 0 };
      entry.count++;
      counts.set(m.month, entry);
    });
    const nodes = [];
    let year;
    for (const [key, { index, at, count }] of counts) {
      if (yearName.format(at) !== year) nodes.push(el('h2', {}, (year = yearName.format(at))));
      const button = el('button', { type: 'button', onclick: () => jump(index) }, monthName.format(at), el('span', {}, number.format(count)));
      button.dataset.month = key;
      nodes.push(button);
    }
    $('months').replaceChildren(...nodes);
  }
  function jump(index) {
    show(index);
    const node = $(`m${state.shown[index].id}`);
    const heading = node.previousElementSibling;
    scrollTo({ top: (heading?.className === 'day' ? heading : node).getBoundingClientRect().top + scrollY - $head.offsetHeight - 8, behavior: 'instant' });
    markMonth();
  }

  const $head = document.querySelector('header');
  function markMonth() {
    const line = $head.offsetHeight + 60;
    const first = [...list.querySelectorAll('article')].find((a) => a.getBoundingClientRect().bottom > line);
    const month = first && byId.get(Number(first.id.slice(1))).month;
    for (const button of $('months').querySelectorAll('button')) {
      const current = button.dataset.month === month;
      if (current && !button.hasAttribute('aria-current')) {
        button.setAttribute('aria-current', 'true');
        const box = $('months');
        if (box.scrollHeight > box.clientHeight) box.scrollTop = button.offsetTop - box.offsetTop - box.clientHeight / 2;
      } else if (!current) button.removeAttribute('aria-current');
    }
  }
  let waiting = false;
  addEventListener('scroll', () => {
    if (waiting) return;
    waiting = true;
    requestAnimationFrame(() => {
      waiting = false;
      markMonth();
    });
  }, { passive: true });
  new ResizeObserver(() => document.documentElement.style.setProperty('--head', `${$head.offsetHeight}px`)).observe($head);

  document.title = `آرشیو ${chat.title}`;
  $('title').textContent = chat.title;
  const synced = chat.synced_at ? `، تا ${dateText(new Date(chat.synced_at), false)}` : '';
  $('about').append(chat.username ? el('bdi', {}, `@${chat.username}`) : '', `${chat.username ? '، ' : ''}${number.format(messages.length)} پیام${synced}`);
  for (const [kind, label] of KINDS) {
    const button = el('button', { type: 'button', onclick: () => { state.kind = kind; apply(); } }, label);
    button.dataset.kind = kind;
    $('kinds').append(button);
  }
  let timer;
  const search = () => {
    clearTimeout(timer);
    state.words = [...new Set(fold($('q').value).out.split(/\s+/).filter(Boolean))];
    apply();
  };
  $('q').addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(search, 200);
  });
  $('search').addEventListener('submit', (event) => {
    event.preventDefault();
    search();
  });
  apply();
  markMonth();
})();
