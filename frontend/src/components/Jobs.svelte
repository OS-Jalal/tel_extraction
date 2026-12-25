<script lang="ts">
  import { api } from '../lib/http';
  import { number } from '../lib/format';
  import { app, fail } from '../lib/state.svelte';
  import type { Job } from '../lib/types';
  import Icon from './Icon.svelte';

  const active = (j: Job) => ['queued', 'running', 'waiting'].includes(j.state);
  // the latest failures stay visible until the next run
  const shown = $derived(app.jobs.filter((j) => active(j) || (j.state === 'failed' && !app.jobs.some((o) => o.id > j.id && o.title === j.title))).slice(-4));
  let now = $state(Date.now());
  $effect(() => {
    const timer = setInterval(() => (now = Date.now()), 1000);
    return () => clearInterval(timer);
  });
  function status(job: Job): string {
    if (job.state === 'queued') return 'در صف';
    if (job.state === 'failed') return job.error ?? 'انجام نشد';
    if (job.state === 'waiting') {
      const left = Math.max(0, Math.round((Date.parse(job.wait_until!) - now) / 1000));
      return `تلگرام گفته صبر کنیم: ${number(left)} ثانیه`;
    }
    if (job.stage === 'files') return `${number(job.done)} از ${number(job.total ?? 0)} فایل`;
    return `${number(job.added)} پیام تازه`;
  }
</script>

{#each shown as job (job.id)}
  <section class={{ failed: job.state === 'failed' }} aria-label={`ذخیره‌ی ${job.title}`}>
    <div class="head">
      <h3 dir="auto">{job.title}</h3>
      {#if active(job)}
        <button type="button" class="icon-btn" aria-label="توقف" title="توقف" onclick={() => api.cancelJob(job.id).catch(fail)}><Icon name="close" /></button>
      {/if}
    </div>
    {#if job.state === 'running'}
      <progress value={job.stage === 'files' && job.total ? job.done / job.total : undefined}></progress>
    {/if}
    <p class="soft" role="status">{status(job)}</p>
  </section>
{/each}

<style>
  section { border: 1px solid var(--line); border-radius: 14px; padding: 0.4rem 0.8rem 0.6rem; flex: none; }
  .failed { border-color: var(--danger); }
  .head { display: flex; justify-content: space-between; align-items: center; }
  progress { width: 100%; height: 6px; accent-color: var(--accent); }
</style>
