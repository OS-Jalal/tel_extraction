<script lang="ts">
  import { untrack } from 'svelte';
  import { api } from '../lib/http';
  import { dayText } from '../lib/format';
  import { app, fail, loadChats, notify } from '../lib/state.svelte';
  import type { Chat } from '../lib/types';
  import Dialog from './Dialog.svelte';

  let { chat }: { chat: Chat } = $props();
  const initial = untrack(() => chat);
  let media = $state(initial.media);
  let limit = $state<number | null>(initial.max_size ? initial.max_size / 1e6 : null);
  let every = $state(initial.every_hours ?? 0);
  let sure = $state(false);
  const close = () => (app.modal = null);

  async function store() {
    await api.chatSettings(chat.id, { media, max_size: limit ? Math.round(limit * 1e6) : null, every_hours: every || null });
    await loadChats();
  }
  async function save(event: SubmitEvent) {
    event.preventDefault();
    try {
      await store();
      close();
      notify('تنظیم‌ها ذخیره شد.');
    } catch (error) {
      fail(error);
    }
  }
  async function sync(options: { refresh?: number; retry?: boolean }) {
    try {
      await store();
      await api.addJob(String(chat.id), options);
      close();
    } catch (error) {
      fail(error);
    }
  }
  async function remove() {
    try {
      await api.deleteChat(chat.id);
      await loadChats();
      if (app.chat === chat.id) app.chat = null;
      app.version++;
      close();
      notify('کانال از آرشیو حذف شد.');
    } catch (error) {
      fail(error);
    }
  }
</script>

<Dialog title={chat.title} onclose={close}>
  <p class="soft">{chat.synced_at ? `آخرین ذخیره: ${dayText(chat.synced_at)}` : 'هنوز کامل ذخیره نشده'}</p>
  <form class="form" onsubmit={save}>
    <label class="check"><input type="checkbox" bind:checked={media} />عکس‌ها و فایل‌ها هم ذخیره شوند</label>
    <label>بزرگ‌ترین فایل (مگابایت؛ خالی یعنی بدون سقف)<input type="number" min="0.1" step="any" bind:value={limit} disabled={!media} /></label>
    <label>ذخیره‌ی خودکار، وقتی برنامه باز است
      <select bind:value={every}>
        <option value={0}>خاموش</option><option value={1}>هر ساعت</option><option value={6}>هر ۶ ساعت</option><option value={24}>هر روز</option><option value={168}>هر هفته</option>
      </select>
    </label>
    <button class="btn primary">ذخیره‌ی تنظیم‌ها</button>
    {#if !app.info.demo}
      <button type="button" class="btn" onclick={() => sync({})}>گرفتن پیام‌های تازه</button>
      <button type="button" class="btn" onclick={() => sync({ refresh: 500 })}>خواندن دوباره‌ی ۵۰۰ پیام آخر</button>
      <button type="button" class="btn" onclick={() => sync({ retry: true })}>تلاش دوباره برای فایل‌های ردشده</button>
    {/if}
    {#if sure}
      <p class="error">پیام‌ها، فایل‌ها و نشان‌های این کانال از این کامپیوتر پاک می‌شوند و برنمی‌گردند.</p>
      <button type="button" class="btn danger" onclick={remove}>بله، حذف کن</button>
    {:else}
      <button type="button" class="btn danger" onclick={() => (sure = true)}>حذف از آرشیو</button>
    {/if}
  </form>
</Dialog>
