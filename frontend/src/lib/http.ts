import type { AppState, Chat, Cursor, Day, Page, Query, Source, Stats, Tag, TelegramStatus } from './types';

export class HttpError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

export async function call<T = void>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      method,
      headers: body === undefined ? {} : { 'content-type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new HttpError('برنامه پاسخ نمی‌دهد. ببین هنوز در حال اجراست.', 0);
  }
  if (!response.ok) {
    const detail = await response.json().then((d) => d.detail, () => null);
    throw new HttpError(typeof detail === 'string' ? detail : 'درخواست انجام نشد.', response.status);
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

function query(values: object): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) {
    if (value !== null && value !== undefined && value !== '' && value !== false) {
      params.set(key === 'text' ? 'q' : key, String(value));
    }
  }
  return params.size ? `?${params}` : '';
}

export class HttpSource implements Source {
  readonly writable = true;
  chats = () => call<Chat[]>('GET', 'api/chats');
  messages = (q: Query, cursor: Cursor) => call<Page>('GET', `api/messages${query({ ...q, ...cursor })}`);
  days = (q: Query) => call<Day[]>('GET', `api/days${query({ ...q, tz: -new Date().getTimezoneOffset() })}`);
  stats = (chat: number | null) => call<Stats>('GET', `api/stats${query({ chat })}`);
  tags = () => call<Tag[]>('GET', 'api/tags');
}

export const api = {
  session: () => call<{ signed_in: boolean; password: boolean }>('GET', 'api/session'),
  login: (password: string) => call('POST', 'api/login', { password }),
  state: () => call<AppState>('GET', 'api/state'),
  setMark: (chat: number, id: number, note: string, tags: string[]) => call('PUT', `api/marks/${chat}/${id}`, { note, tags }),
  removeMark: (chat: number, id: number) => call('DELETE', `api/marks/${chat}/${id}`),
  chatSettings: (chat: number, settings: { media: boolean; max_size: number | null; every_hours: number | null }) =>
    call('PATCH', `api/chats/${chat}`, settings),
  deleteChat: (chat: number) => call('DELETE', `api/chats/${chat}`),
  telegram: () => call<TelegramStatus>('GET', 'api/telegram'),
  configure: (api_id: string, api_hash: string, proxy: string) => call('POST', 'api/telegram/config', { api_id, api_hash, proxy }),
  sendCode: (phone: string) => call('POST', 'api/telegram/code', { phone }),
  signIn: (code: string) => call<{ password_needed: boolean }>('POST', 'api/telegram/signin', { code }),
  password: (password: string) => call('POST', 'api/telegram/password', { password }),
  logout: () => call('POST', 'api/telegram/logout'),
  dialogs: () => call<{ id: number; title: string; username: string | null }[]>('GET', 'api/telegram/dialogs'),
  addJob: (chat: string, options: { refresh?: number; retry?: boolean } = {}) => call('POST', 'api/jobs', { chat, ...options }),
  cancelJob: (id: number) => call('DELETE', `api/jobs/${id}`),
};
