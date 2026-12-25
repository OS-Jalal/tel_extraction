<script lang="ts">
  import { pieces } from '../lib/rich';
  import type { Entity } from '../lib/types';

  let { text, entities, search }: { text: string; entities?: Entity[]; search: string } = $props();
  const parts = $derived(pieces(text, entities, search));
  let revealed = $state(false);
  const has = (styles: string[], name: string) => styles.includes(name);
</script>

<p dir="auto">{#each parts as part, i (i)}{#if has(part.styles, 'spoiler') && !revealed}<button type="button" class="spoiler" aria-label="نمایش متن پنهان" onclick={() => (revealed = true)}>{part.text}</button>{:else}<svelte:element this={part.href ? 'a' : 'span'} href={part.href} target={part.href ? '_blank' : undefined} rel={part.href ? 'noopener noreferrer' : undefined} class={part.styles}>{part.text}</svelte:element>{/if}{/each}</p>

<style>
  p { white-space: pre-wrap; overflow-wrap: anywhere; }
  .bold { font-weight: 800; }
  .italic { font-style: italic; }
  .underline { text-decoration: underline; }
  .strike { text-decoration: line-through; }
  .code, .pre { font-family: ui-monospace, Consolas, monospace; background: var(--bg); border-radius: 4px; padding: 0 0.3em; direction: ltr; unicode-bidi: isolate; }
  .pre { display: block; padding: 0.5rem 0.75rem; }
  .quote { display: block; border-inline-start: 3px solid var(--accent); padding-inline-start: 0.75rem; }
  .mark { background: var(--mark); color: #102c31; border-radius: 3px; }
  .spoiler { color: transparent; background: var(--soft); border-radius: 4px; user-select: none; }
</style>
