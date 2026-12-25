<script lang="ts">
  import { api } from '../lib/http';
  import { app, fail, notify } from '../lib/state.svelte';
  import Dialog from './Dialog.svelte';
  import SignIn from './SignIn.svelte';

  let name = $state('');
  let filter = $state('');
  let dialogs = $state.raw<{ id: number; title: string; username: string | null }[] | null>(null);
  let problem = $state('');
  const close = () => (app.modal = null);
  const shown = $derived((dialogs ?? []).filter((d) => `${d.title} ${d.username ?? ''}`.toLowerCase().includes(filter.trim().toLowerCase())).slice(0, 100));

  $effect(() => {
    if (app.telegram?.signed_in) api.dialogs().then((d) => (dialogs = d), (e) => (problem = e.message));
  });

  async function add(chat: string) {
    try {
      await api.addJob(chat);
      close();
      notify('به صف ذخیره اضافه شد.');
    } catch (error) {
      fail(error);
    }
  }
</script>

<Dialog title="افزودن کانال" onclose={close}>
  {#if app.info.demo}
    <p>در حالت نمایشی به تلگرام وصل نمی‌شویم. برنامه را بدون <bdi>--demo</bdi> اجرا کن.</p>
  {:else if !app.telegram}
    <p class="soft" role="status">در حال بررسی حساب…</p>
  {:else if !app.telegram.signed_in}
    <p>اول وارد تلگرام شو.</p>
    <SignIn />
  {:else}
    <form class="form" onsubmit={(e) => { e.preventDefault(); add(name.trim()); }}>
      <label>نام یا پیوند کانال<input dir="ltr" placeholder="@channel" bind:value={name} required /></label>
      <button class="btn primary">شروع ذخیره</button>
    </form>
    <h3>از گفتگوهای خودت</h3>
    {#if problem}<p class="error" role="alert">{problem}</p>
    {:else if dialogs === null}<p class="soft" role="status">در حال گرفتن فهرست…</p>
    {:else}
      <input type="search" placeholder="یافتن" aria-label="یافتن در گفتگوها" bind:value={filter} />
      <ul>
        {#each shown as d (d.id)}
          <li><button type="button" onclick={() => add(d.username ? `@${d.username}` : String(d.id))}><bdi>{d.title}</bdi>{#if d.username}<small dir="ltr">@{d.username}</small>{/if}</button></li>
        {/each}
      </ul>
    {/if}
  {/if}
</Dialog>

<style>
  h3 { margin: 1rem 0 0.4rem; }
  ul { list-style: none; margin: 0.5rem 0 0; padding: 0; max-height: 16rem; overflow-y: auto; }
  li button { display: flex; justify-content: space-between; gap: 0.75rem; width: 100%; min-height: 2.6rem; align-items: center; padding: 0 0.6rem; border-radius: 10px; }
  li button:hover { background: var(--tint); }
  small { color: var(--soft); }
</style>
