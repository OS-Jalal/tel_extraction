<script lang="ts">
  import { api } from './lib/http';
  import { number } from './lib/format';
  import { app, go, start, type View } from './lib/state.svelte';
  import AccountDialog from './components/AccountDialog.svelte';
  import AddChannel from './components/AddChannel.svelte';
  import ChatSettings from './components/ChatSettings.svelte';
  import Gallery from './components/Gallery.svelte';
  import Icon from './components/Icon.svelte';
  import Lightbox from './components/Lightbox.svelte';
  import MarkDialog from './components/MarkDialog.svelte';
  import Reader from './components/Reader.svelte';
  import Sidebar from './components/Sidebar.svelte';
  import Stats from './components/Stats.svelte';

  start();
  let password = $state('');
  let problem = $state('');
  async function login(event: SubmitEvent) {
    event.preventDefault();
    try {
      await api.login(password);
      location.reload();
    } catch (error) {
      problem = (error as Error).message;
    }
  }
  const TABS: [View, 'chats' | 'feed' | 'gallery' | 'mark', string][] = [
    ['chats', 'chats', 'کانال‌ها'],
    ['feed', 'feed', 'پیام‌ها'],
    ['gallery', 'gallery', 'گالری'],
    ['marks', 'mark', 'نشان‌ها'],
  ];
</script>

{#if app.needsPassword}
  <main class="gate">
    <form class="form" onsubmit={login}>
      <h1>آرشیو من</h1>
      <label>رمز عبور<input type="password" bind:value={password} autocomplete="current-password" required /></label>
      {#if problem}<p class="error" role="alert">{problem}</p>{/if}
      <button class="btn primary">ورود</button>
    </form>
  </main>
{:else if app.locked}
  <main class="gate">
    <div class="empty">
      <h1>این صفحه قفل است</h1>
      <p>نشانی کاملی را که برنامه هنگام اجرا چاپ کرده باز کن.</p>
    </div>
  </main>
{:else if app.ready}
  <div class="shell" data-view={app.view}>
    <aside><Sidebar /></aside>
    <main>
      {#if app.view === 'gallery'}
        <Gallery />
      {:else if app.view === 'stats'}
        <Stats />
      {:else}
        <!-- the list of marks and the reader each keep their own filters -->
        {#key app.view === 'marks'}<Reader marked={app.view === 'marks'} />{/key}
      {/if}
    </main>
    <nav class="tabs" aria-label="بخش‌ها">
      {#each TABS as [view, icon, label] (view)}
        {#if view !== 'marks' || app.writable}
          <button type="button" aria-current={app.view === view} onclick={() => go(view)}><Icon name={icon} /><span>{label}</span></button>
        {/if}
      {/each}
    </nav>
  </div>
  {#if app.modal?.kind === 'add'}<AddChannel />
  {:else if app.modal?.kind === 'account'}<AccountDialog />
  {:else if app.modal?.kind === 'settings'}<ChatSettings chat={app.modal.chat} />
  {:else if app.modal?.kind === 'mark'}<MarkDialog message={app.modal.message} />{/if}
  {#if app.lightbox}<Lightbox />{/if}
{:else if !app.error}
  <p class="empty" role="status">در حال باز کردن آرشیو… {app.chats.length ? number(app.chats.length) : ''}</p>
{/if}

{#if app.error}
  <div class="toast error-toast" role="alert">
    <span>{app.error}</span>
    <button type="button" class="icon-btn" aria-label="بستن پیام" onclick={() => (app.error = '')}><Icon name="close" /></button>
  </div>
{:else if app.notice}
  <div class="toast" role="status"><span>{app.notice}</span></div>
{/if}

<style>
  .shell { display: grid; grid-template-columns: minmax(15rem, 18rem) minmax(0, 1fr); grid-template-rows: minmax(0, 1fr); height: 100dvh; }
  aside { background: var(--panel); border-inline-end: 1px solid var(--line); min-height: 0; }
  main { min-width: 0; min-height: 0; }
  .tabs { display: none; }
  .gate { height: 100dvh; display: grid; place-items: center; padding: 1.5rem; }
  .gate form { width: min(22rem, 100%); }
  .toast { position: fixed; inset-inline: 1rem; bottom: 5rem; margin: auto; width: fit-content; max-width: calc(100vw - 2rem); display: flex; gap: 0.5rem; align-items: center; background: var(--ink); color: var(--bg); border-radius: 14px; padding: 0.4rem 1rem; z-index: 60; min-height: 3rem; }
  .error-toast { background: var(--danger); color: var(--panel); }

  @media (max-width: 699px) {
    .shell { grid-template-columns: minmax(0, 1fr); grid-template-rows: minmax(0, 1fr) auto; }
    aside { display: none; border: 0; }
    .shell[data-view='chats'] aside { display: block; }
    .shell[data-view='chats'] main { display: none; }
    .tabs { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; background: var(--panel); border-top: 1px solid var(--line); padding-bottom: env(safe-area-inset-bottom); }
    .tabs button { display: flex; flex-direction: column; align-items: center; gap: 0.1rem; padding: 0.45rem 0 0.3rem; color: var(--soft); font-size: 0.75rem; }
    .tabs button[aria-current='true'] { color: var(--accent); font-weight: 800; }
  }
</style>
