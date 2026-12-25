<script lang="ts">
  import { untrack } from 'svelte';
  import { dayText, months, number, size } from '../lib/format';
  import { app, chatOf, data, fail, go } from '../lib/state.svelte';
  import type { Day, Stats } from '../lib/types';

  let stats = $state.raw<Stats | null>(null);
  let days = $state.raw<Day[]>([]);
  let asTable = $state(false);
  let hovered = $state<number | null>(null);
  const list = $derived(months(days));
  const most = $derived(Math.max(1, ...list.map((m) => m.count)));
  const NAMES: Record<string, string> = { photo: 'عکس', video: 'ویدیو', audio: 'صدا', file: 'فایل' };

  $effect(() => {
    const chat = app.chat;
    app.version;
    app.fresh;
    untrack(() => {
      data().stats(chat).then((s) => (stats = s), fail);
      data().days({ chat }).then((d) => (days = d), fail);
    });
  });
</script>

<div class="page">
  <header>
    <div>
      <h2 dir="auto">آمار {app.chat === null ? 'همه‌ی کانال‌ها' : chatOf(app.chat)?.title}</h2>
    </div>
    <button type="button" class="btn" onclick={() => go('feed')}>بازگشت به پیام‌ها</button>
  </header>
  {#if stats}
    <dl class="tiles">
      <div><dt>پیام</dt><dd>{number(stats.messages)}</dd></div>
      {#each Object.entries(NAMES) as [kind, label] (kind)}<div><dt>{label}</dt><dd>{number(stats.kinds[kind] ?? 0)}</dd></div>{/each}
      <div><dt>حجم فایل‌ها در تلگرام</dt><dd>{size(stats.bytes)}</dd></div>
    </dl>

    <section>
      <div class="head">
        <h3>پیام در هر ماه</h3>
        <button type="button" class="btn" aria-pressed={asTable} onclick={() => (asTable = !asTable)}>{asTable ? 'نمودار' : 'جدول'}</button>
      </div>
      {#if asTable}
        <table>
          <thead><tr><th>ماه</th><th>پیام</th></tr></thead>
          <tbody>{#each list as m (m.key)}<tr><td>{m.name} {m.year}</td><td>{number(m.count)}</td></tr>{/each}</tbody>
        </table>
      {:else if list.length}
        <p class="readout soft" aria-live="polite">
          {#if hovered !== null && list[hovered]}{list[hovered].name} {list[hovered].year}: {number(list[hovered].count)} پیام{:else}بیشترین: {number(most)} پیام در یک ماه{/if}
        </p>
        <div class="chart">
          {#each list as m, i (m.key)}
            <button type="button" aria-label={`${m.name} ${m.year}: ${number(m.count)} پیام`} onpointerenter={() => (hovered = i)} onpointerleave={() => (hovered = null)} onfocus={() => (hovered = i)} onclick={() => (hovered = i)}>
              <i style:height={`${(m.count / most) * 100}%`}></i>
            </button>
          {/each}
        </div>
        <p class="axis soft"><span>{list[0].name} {list[0].year}</span><span>{list.at(-1)!.name} {list.at(-1)!.year}</span></p>
      {/if}
    </section>

    {#if stats.top.length}
      <section>
        <h3>پربازدیدترین‌ها</h3>
        <ol>
          {#each stats.top as m (`${m.chat_id}:${m.id}`)}
            <li>
              <p dir="auto">{m.text.slice(0, 140) || 'پیام بدون متن'}</p>
              <p class="soft">{chatOf(m.chat_id)?.title}، {dayText(m.date, false)}، {number(m.views!)} بازدید</p>
            </li>
          {/each}
        </ol>
      </section>
    {/if}
  {/if}
</div>

<style>
  .page { height: 100%; overflow-y: auto; padding: 0.9rem 1.25rem 2rem; max-width: 60rem; margin: 0 auto; }
  header, .head { display: flex; justify-content: space-between; align-items: center; gap: 1rem; }
  .tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(9rem, 1fr)); gap: 0.6rem; }
  .tiles div, section { background: var(--panel); border: 1px solid var(--line); border-radius: 16px; padding: 0.7rem 1rem; }
  dt { color: var(--soft); font-size: 0.83rem; }
  dd { margin: 0; font-size: 1.35rem; font-weight: 800; line-height: 1.6; }
  section { margin-bottom: 0.75rem; }
  .chart { display: flex; align-items: flex-end; gap: 2px; height: 11rem; border-bottom: 1px solid var(--line); margin-top: 0.4rem; }
  .chart button { flex: 1; height: 100%; display: flex; align-items: flex-end; justify-content: center; min-width: 0; }
  .chart i { display: block; width: 100%; background: var(--accent); border-radius: 4px 4px 0 0; }
  .chart button:hover i, .chart button:focus-visible i { opacity: 0.7; }
  .axis { display: flex; justify-content: space-between; }
  table { width: 100%; border-collapse: collapse; }
  th, td { text-align: start; padding: 0.3rem 0; border-bottom: 1px solid var(--line); font-variant-numeric: tabular-nums; }
  ol { padding-inline-start: 1.25rem; }
  li { margin-bottom: 0.5rem; }
</style>
