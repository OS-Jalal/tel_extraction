import { EmbeddedSource, type Archive } from './embedded';
import { api, HttpError, HttpSource } from './http';
import type { AppState, Chat, Job, Message, Source, TelegramStatus } from './types';

export type View = 'chats' | 'feed' | 'gallery' | 'marks' | 'stats';
export type Theme = 'auto' | 'light' | 'dark';
export type Modal =
  | { kind: 'add' }
  | { kind: 'account' }
  | { kind: 'settings'; chat: Chat }
  | { kind: 'mark'; message: Message };

declare global {
  interface Window {
    ARCHIVE?: Archive;
  }
}

let source: Source;
export const data = () => source;

export const app = $state({
  ready: false,
  needsPassword: false,
  locked: false,
  error: '',
  notice: '',
  info: { demo: false, local: true, lan: false } as AppState,
  writable: false,
  chats: [] as Chat[],
  chat: null as number | null,
  view: 'feed' as View,
  jobs: [] as Job[],
  telegram: null as TelegramStatus | null,
  modal: null as Modal | null,
  lightbox: null as { items: Message[]; index: number } | null,
  theme: 'auto' as Theme,
  /** bumps when the archive changed and lists should load again */
  version: 0,
  /** bumps when a sync brought something new; readers of old messages are not moved */
  fresh: 0,
  /** the message whose mark changed last; lists replace it where it is */
  updated: null as Message | null,
});

export const chatOf = (id: number) => app.chats.find((c) => c.id === id);
export const mediaUrl = (path: string) => path.split('/').map(encodeURIComponent).join('/');

export function fail(error: unknown) {
  app.error = error instanceof Error ? error.message : String(error);
}
let noticeTimer: ReturnType<typeof setTimeout>;
export function notify(text: string) {
  app.notice = text;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => (app.notice = ''), 4000);
}

export function setTheme(theme: Theme) {
  app.theme = theme;
  if (theme === 'auto') delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem('theme', theme);
  } catch {
    /* private windows and pages from disk may refuse storage; the choice then lasts until reload */
  }
}

export function go(view: View) {
  app.view = view;
  if (location.hash !== `#${view}`) location.hash = view;
}
export function openChat(id: number | null) {
  app.chat = id;
  go(app.view === 'chats' || app.view === 'marks' ? 'feed' : app.view);
}

export async function loadChats() {
  app.chats = await source.chats();
}

export async function refreshTelegram() {
  app.telegram = await api.telegram();
}

function listen() {
  const events = new EventSource('api/events');
  events.addEventListener('jobs', (event) => {
    const jobs = JSON.parse((event as MessageEvent).data) as Job[];
    const finished = jobs.filter(
      (j) => ['done', 'failed', 'cancelled'].includes(j.state) && app.jobs.some((old) => old.id === j.id && old.state !== j.state),
    );
    app.jobs = jobs;
    if (finished.length) {
      loadChats().then(() => app.fresh++, fail);
      for (const job of finished) if (job.state === 'done') notify(`ذخیره‌ی «${job.title}» تمام شد.`);
    }
  });
}

export async function start() {
  try {
    setTheme((localStorage.getItem('theme') as Theme) || 'auto');
  } catch {
    setTheme('auto');
  }
  addEventListener('hashchange', () => {
    const view = location.hash.slice(1) as View;
    if (['chats', 'feed', 'gallery', 'marks', 'stats'].includes(view)) app.view = view;
  });
  try {
    if (window.ARCHIVE) {
      source = new EmbeddedSource(window.ARCHIVE);
    } else {
      const session = await api.session();
      if (!session.signed_in) {
        app.locked = !session.password;
        app.needsPassword = session.password;
        return;
      }
      source = new HttpSource();
      app.info = await api.state();
      app.writable = true;
    }
    await loadChats();
    app.chat = app.chats.length === 1 ? app.chats[0].id : null;
    app.view = app.chats.length ? 'feed' : 'chats';
    app.ready = true;
    if (app.writable && !app.info.demo) {
      listen();
      refreshTelegram().catch(fail);
    }
  } catch (error) {
    if (error instanceof HttpError && error.status === 401) app.locked = true;
    else fail(error);
  }
}
