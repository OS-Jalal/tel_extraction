<script lang="ts">
  import { dayText, number, timeText } from '../lib/format';
  import { app, mediaUrl } from '../lib/state.svelte';
  import Icon from './Icon.svelte';

  let dialog: HTMLDialogElement;
  $effect(() => dialog.showModal());
  const box = $derived(app.lightbox!);
  const item = $derived(box.items[box.index]);
  const close = () => (app.lightbox = null);
  function step(by: number) {
    app.lightbox = { items: box.items, index: (box.index + by + box.items.length) % box.items.length };
  }
  function key(event: KeyboardEvent) {
    // the page reads right to left, so "next" is on the left
    if (event.key === 'ArrowLeft') step(1);
    else if (event.key === 'ArrowRight') step(-1);
  }
  let start: number | null = null;
  function release(event: PointerEvent) {
    if (start !== null && Math.abs(event.clientX - start) > 60) step(event.clientX > start ? 1 : -1);
    start = null;
  }
</script>

<dialog bind:this={dialog} onclose={close} onkeydown={key} aria-label="نمایش تمام‌صفحه">
  <header>
    <p>{dayText(item.date)}، {timeText(item.date)}<small>{number(box.index + 1)} از {number(box.items.length)}</small></p>
    <a class="icon-btn" href={mediaUrl(item.media!.path!)} download aria-label="دانلود" title="دانلود"><Icon name="down" /></a>
    <button type="button" class="icon-btn" aria-label="بستن" onclick={close}><Icon name="close" /></button>
  </header>
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="stage" onpointerdown={(e) => (start = e.clientX)} onpointerup={release}>
    {#key `${item.chat_id}:${item.id}`}
      {#if item.media!.kind === 'photo' || item.media!.kind === 'sticker'}
        <img src={mediaUrl(item.media!.path!)} alt={item.text.slice(0, 120) || 'عکس'} draggable="false" />
      {:else}
        <!-- svelte-ignore a11y_media_has_caption -->
        <video src={mediaUrl(item.media!.path!)} controls playsinline></video>
      {/if}
    {/key}
  </div>
  {#if box.items.length > 1}
    <button type="button" class="icon-btn previous" aria-label="قبلی" onclick={() => step(-1)}><Icon name="next" /></button>
    <button type="button" class="icon-btn next" aria-label="بعدی" onclick={() => step(1)}><Icon name="previous" /></button>
  {/if}
  {#if item.text}<p class="caption" dir="auto">{item.text}</p>{/if}
</dialog>

<style>
  dialog { position: fixed; inset: 0; width: 100vw; height: 100dvh; max-width: none; max-height: none; margin: 0; padding: 0; border: 0; background: #061113; color: #eef6f5; }
  dialog[open] { display: flex; flex-direction: column; }
  header { display: flex; align-items: center; gap: 0.25rem; padding: 0.4rem 0.75rem; }
  header p { flex: 1; }
  small { display: block; opacity: 0.7; }
  a { color: inherit; }
  .icon-btn:hover { background: rgb(255 255 255 / 0.12); }
  .stage { flex: 1; min-height: 0; display: grid; place-items: center; touch-action: pan-y; }
  img, video { max-width: 100%; max-height: 100%; min-height: 0; object-fit: contain; }
  .stage > :global(*) { grid-area: 1 / 1; max-height: 100%; }
  .previous, .next { position: absolute; top: 50%; background: rgb(0 0 0 / 0.45); }
  .previous { right: 0.5rem; }
  .next { left: 0.5rem; }
  .caption { padding: 0.6rem 1rem; max-height: 22dvh; overflow-y: auto; text-align: center; white-space: pre-wrap; }
</style>
