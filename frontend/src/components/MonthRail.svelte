<script lang="ts">
  import { months, number, type Month } from '../lib/format';
  import type { Day } from '../lib/types';

  let { days, current, onpick }: { days: Day[]; current: string; onpick: (month: Month) => void } = $props();
  const list = $derived(months(days));
  const most = $derived(Math.max(1, ...list.map((m) => m.count)));
  const at = $derived.by(() => {
    if (!current) return '';
    const local = new Date(current);
    const day = `${local.getFullYear()}-${String(local.getMonth() + 1).padStart(2, '0')}-${String(local.getDate()).padStart(2, '0')}`;
    return list.findLast((m) => m.first <= day)?.key ?? '';
  });
  let box: HTMLElement;
  $effect(() => {
    const row = box.querySelector<HTMLElement>(`[data-month='${at}']`);
    if (row && (row.offsetTop < box.scrollTop || row.offsetTop > box.scrollTop + box.clientHeight - 40)) {
      box.scrollTop = row.offsetTop - box.clientHeight / 2;
    }
  });
</script>

<nav bind:this={box} aria-label="ماه‌ها">
  {#each list as month, i (month.key)}
    {#if i === 0 || list[i - 1].year !== month.year}<h2>{month.year}</h2>{/if}
    <button type="button" data-month={month.key} aria-current={at === month.key} onclick={() => onpick(month)}>
      <span>{month.name}</span>
      <span class="track"><i style:width={`${Math.max(4, (month.count / most) * 100)}%`}></i></span>
      <small>{number(month.count)}</small>
    </button>
  {/each}
</nav>

<style>
  nav { height: 100%; overflow-y: auto; padding: 0.75rem; position: relative; }
  h2 { margin: 0.8rem 0.5rem 0.4rem; }
  button { display: grid; grid-template-columns: 4.5rem 1fr 2.5rem; gap: 0.5rem; align-items: center; width: 100%; min-height: 2.25rem; padding: 0 0.5rem; border-radius: 10px; font-size: 0.85rem; text-align: start; }
  button:hover { background: var(--tint); }
  button[aria-current='true'] { background: var(--tint); font-weight: 800; }
  .track { height: 8px; display: flex; }
  i { display: block; height: 100%; border-radius: 4px; background: var(--accent); opacity: 0.55; }
  [aria-current='true'] i { opacity: 1; }
  small { color: var(--soft); text-align: end; }
</style>
