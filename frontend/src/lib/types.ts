export interface Media {
  kind: 'photo' | 'video' | 'gif' | 'audio' | 'voice' | 'file' | 'sticker';
  path?: string;
  skipped?: 'size' | 'protected' | 'deleted';
  name?: string;
  size?: number;
  mime?: string;
  width?: number;
  height?: number;
  duration?: number;
}
export type Entity = [kind: string, offset: number, length: number, url?: string];
export interface Mark {
  note: string;
  tags: string[];
}
export interface Message {
  chat_id: number;
  id: number;
  date: string;
  text: string;
  edited?: string;
  entities?: Entity[];
  sender?: string;
  reply_to?: number;
  reply?: { text: string; media?: string; date: string };
  topic?: number;
  forwarded?: boolean;
  forwarded_from?: string;
  views?: number;
  album?: string;
  reactions?: [string, number][];
  poll?: { question: string; options: string[]; votes?: number[] };
  preview?: { url: string; site?: string; title?: string; description?: string };
  extra?: { kind: 'location' | 'contact' | 'dice' | 'other'; title?: string; lat?: number; long?: number; phone?: string; value?: number };
  media?: Media;
  mark?: Mark | null;
}
export interface Chat {
  id: number;
  title: string;
  username: string | null;
  synced_at: string | null;
  messages: number;
  last_date: string | null;
  media: boolean;
  max_size: number | null;
  every_hours: number | null;
  topics?: { id: number; title: string }[];
}
export type Kind = 'all' | 'photo' | 'video' | 'visual' | 'audio' | 'file' | 'link';
export interface Query {
  chat?: number | null;
  text?: string;
  kind?: Kind;
  since?: string | null;
  until?: string | null;
  marked?: boolean;
  tag?: string | null;
  topic?: number | null;
}
export interface Cursor {
  before?: string;
  after?: string;
  around?: string;
  limit?: number;
}
export interface Page {
  items: Message[];
  older: string | null;
  newer: string | null;
  total: number;
}
export interface Day {
  day: string;
  count: number;
}
export interface Stats {
  messages: number;
  bytes: number;
  kinds: Record<string, number>;
  top: Message[];
}
export interface Tag {
  tag: string;
  count: number;
}
export interface Job {
  id: number;
  chat_id: number | null;
  title: string;
  state: 'queued' | 'running' | 'waiting' | 'done' | 'failed' | 'cancelled';
  stage: 'messages' | 'files' | null;
  done: number;
  total: number | null;
  added: number;
  wait_until: string | null;
  error: string | null;
}
export interface AppState {
  demo: boolean;
  local: boolean;
  lan: boolean;
}
export interface TelegramStatus {
  configured: boolean;
  signed_in: boolean;
  name: string | null;
}
export interface Source {
  readonly writable: boolean;
  chats(): Promise<Chat[]>;
  messages(query: Query, cursor: Cursor): Promise<Page>;
  days(query: Query): Promise<Day[]>;
  stats(chat: number | null): Promise<Stats>;
  tags(): Promise<Tag[]>;
}
