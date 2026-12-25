<script lang="ts">
  import type { Snippet } from 'svelte';
  import Icon from './Icon.svelte';

  let { title, onclose, children }: { title: string; onclose: () => void; children: Snippet } = $props();
  let dialog: HTMLDialogElement;
  $effect(() => dialog.showModal());
</script>

<dialog bind:this={dialog} {onclose} onclick={(e) => e.target === dialog && onclose()} aria-label={title}>
  <div class="box">
    <header>
      <h2>{title}</h2>
      <button type="button" class="icon-btn" aria-label="بستن" onclick={onclose}><Icon name="close" /></button>
    </header>
    {@render children()}
  </div>
</dialog>

<style>
  dialog { width: min(30rem, calc(100vw - 1.5rem)); max-height: calc(100dvh - 2rem); border: 1px solid var(--line); border-radius: 18px; background: var(--panel); color: var(--ink); padding: 0; overflow: auto; }
  dialog::backdrop { background: rgb(4 18 20 / 0.55); }
  .box { padding: 0.75rem 1.25rem 1.25rem; }
  header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem; }
</style>
