<script lang="ts">
  import { untrack } from 'svelte';
  import { number } from '../lib/format';
  import { app, chatOf, data, fail, mediaUrl } from '../lib/state.svelte';
  import type { Message } from '../lib/types';

  let items = $state.raw<Message[]>([]);
  let older = $state.raw<string | null>(null);
  let total = $state(0);
  let loading = $state(true);
  let generation = 0;
  const shown = $derived(items.filter((m) => m.media?.path));

  async function load(chat: number | null, before?: string) {
    const mine = before ? generation : ++generation;
    loading = true;
    try {
      const page = await data().messages({ chat, kind: 'visual' }, { before, limit: 60 });
      if (mine !== generation) return;
      // newest first
      items = before ? [...items, ...page.items.reverse()] : page.items.reverse();
      older = page.older;
      total = page.total;
    } catch (error) {
      fail(error);
    } finally {
      if (mine === generation) loading = false;
    }
  }
  $effect(() => {
    const chat = app.chat;
    app.version;
    app.fresh;
    untrack(() => load(chat));
  });
  function scrolled(event: Event) {
    const box = event.target as HTMLElement;
    if (older && !loading && box.scrollHeight - box.scrollTop - box.clientHeight < 600) load(app.chat, older);
  }
  const still = (m: Message) => m.media!.kind === 'photo' || m.media!.kind === 'sticker';
</script>

<div class="page" onscroll={scrolled}>
  <header>
    <h2 dir="auto">گالری {app.chat === null ? 'همه‌ی کانال‌ها' : chatOf(app.chat)?.title}</h2>
    <p class="soft">{number(total)} عکس و ویدیو</p>
  </header>
  <div class="grid">
    {#each shown as m, i (`${m.chat_id}:${m.id}`)}
      <button type="button" onclick={() => (app.lightbox = { items: shown, index: i })} aria-label={still(m) ? 'باز کردن عکس' : 'باز کردن ویدیو'}>
        {#if still(m)}
          <img src={mediaUrl(m.media!.path!)} alt={m.text.slice(0, 80)} loading="lazy" />
        {:else}
          <!-- svelte-ignore a11y_media_has_caption -->
          <video src={mediaUrl(m.media!.path!)} preload="metadata" muted></video><span>▶</span>
        {/if}
      </button>
    {/each}
  </div>
  {#if !loading && !shown.length}<p class="empty">عکس یا ویدیوی ذخیره‌شده‌ای نیست.</p>{/if}
  {#if older}<button type="button" class="btn" onclick={() => load(app.chat, older!)}>قدیمی‌ترها</button>{/if}
</div>

<style>
  .page { height: 100%; overflow-y: auto; padding: 0.9rem 1.25rem 2rem; text-align: center; }
  header { text-align: start; margin-bottom: 0.75rem; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(11rem, 30vw), 1fr)); gap: 4px; margin-bottom: 1rem; }
  .grid button { position: relative; aspect-ratio: 1; background: var(--panel); border-radius: 8px; overflow: hidden; }
  img, video { width: 100%; height: 100%; object-fit: cover; display: block; }
  span { position: absolute; inset: 0; display: grid; place-items: center; color: #fff; font-size: 1.6rem; text-shadow: 0 0 8px #000; }
  @media (max-width: 699px) { .page { padding: 0.6rem 0.5rem 1.5rem; } }
</style>
