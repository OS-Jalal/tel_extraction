<script lang="ts">
  import { number } from '../lib/format';
  import { app, go, openChat, setTheme, type Theme } from '../lib/state.svelte';
  import Icon from './Icon.svelte';
  import Jobs from './Jobs.svelte';

  const COLORS = ['#1f5f8b', '#8a4f7d', '#3f7d4e', '#9a5b2b', '#4d5aa8', '#a3485a', '#2f7674'];
  const color = (id: number) => COLORS[Math.abs(id) % COLORS.length];
  const THEMES: Record<Theme, [Theme, string]> = { auto: ['light', 'پوسته: خودکار'], light: ['dark', 'پوسته: روشن'], dark: ['auto', 'پوسته: تیره'] };
  let filter = $state('');
  const shown = $derived(app.chats.filter((c) => `${c.title} ${c.username ?? ''}`.toLowerCase().includes(filter.trim().toLowerCase())));
</script>

<div class="side">
  <header>
    <h1>آرشیو من</h1>
    <div>
      <button type="button" class="icon-btn" aria-label={THEMES[app.theme][1]} title={THEMES[app.theme][1]} onclick={() => setTheme(THEMES[app.theme][0])}><Icon name="theme" /></button>
      {#if app.writable && !app.info.demo}
        <button type="button" class={['icon-btn', { on: app.telegram?.signed_in }]} aria-label="حساب تلگرام" title="حساب تلگرام" onclick={() => (app.modal = { kind: 'account' })}><Icon name="account" /></button>
      {/if}
    </div>
  </header>
  {#if app.info.demo}<p class="demo">داده‌ی نمونه است. به تلگرام وصل نیست.</p>{/if}
  {#if app.chats.length > 6}<input type="search" placeholder="یافتن کانال" aria-label="یافتن کانال" bind:value={filter} />{/if}
  <nav aria-label="کانال‌ها">
    {#if app.chats.length > 1}
      <button type="button" class="row" aria-current={app.chat === null} onclick={() => openChat(null)}>
        <span class="avatar all"><Icon name="chats" /></span>
        <span class="text"><b>همه‌ی کانال‌ها</b><small>{number(app.chats.reduce((n, c) => n + c.messages, 0))} پیام</small></span>
      </button>
    {/if}
    {#each shown as chat (chat.id)}
      <div class="line">
        <button type="button" class="row" aria-current={app.chat === chat.id} onclick={() => openChat(chat.id)}>
          <span class="avatar" style:background={color(chat.id)}>{[...chat.title][0]}</span>
          <span class="text"><b dir="auto">{chat.title}</b><small>{number(chat.messages)} پیام</small></span>
        </button>
        {#if app.writable}
          <button type="button" class="icon-btn" aria-label={`تنظیم ${chat.title}`} onclick={() => (app.modal = { kind: 'settings', chat })}><Icon name="settings" /></button>
        {/if}
      </div>
    {:else}
      <p class="empty">{app.chats.length ? 'کانالی با این نام نیست.' : 'هنوز کانالی ذخیره نشده.'}</p>
    {/each}
  </nav>
  {#if app.writable}
    <button type="button" class="btn primary block" onclick={() => (app.modal = { kind: 'add' })}><Icon name="plus" />افزودن کانال</button>
  {/if}
  <Jobs />
  {#if app.chats.length}
    <button type="button" class="btn block stats" onclick={() => go('stats')}><Icon name="stats" />آمار</button>
  {/if}
</div>

<style>
  .side { display: flex; flex-direction: column; gap: 0.75rem; height: 100%; overflow-y: auto; padding: 0.9rem 0.8rem; }
  header { display: flex; justify-content: space-between; align-items: center; padding-inline-start: 0.4rem; }
  header div { display: flex; }
  .demo { background: var(--tint); border-radius: 10px; padding: 0.35rem 0.7rem; font-size: 0.8rem; }
  nav { display: flex; flex-direction: column; gap: 0.2rem; }
  .line { display: flex; align-items: center; }
  .row { display: flex; flex: 1; min-width: 0; align-items: center; gap: 0.7rem; padding: 0.5rem 0.6rem; border-radius: 14px; text-align: start; }
  .row:hover, .row[aria-current='true'] { background: var(--tint); }
  .avatar { width: 2.7rem; height: 2.7rem; border-radius: 13px; display: grid; place-items: center; color: #fff; font-weight: 800; flex: none; }
  .all { background: var(--accent); color: var(--on-accent); }
  .text { display: block; min-width: 0; line-height: 1.6; }
  .text b, .text small { display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .text small { color: var(--soft); }
  .btn { flex: none; }
  .stats { margin-top: auto; }
  .empty { padding: 1.5rem 0; }
</style>
