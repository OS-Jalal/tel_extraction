<script lang="ts">
  import { api } from '../lib/http';
  import { app, refreshTelegram } from '../lib/state.svelte';

  let step = $state<'setup' | 'phone' | 'code' | 'password'>(app.telegram?.configured ? 'phone' : 'setup');
  let apiId = $state('');
  let apiHash = $state('');
  let proxy = $state('');
  let phone = $state('');
  let code = $state('');
  let password = $state('');
  let problem = $state('');
  let busy = $state(false);

  async function next(event: SubmitEvent) {
    event.preventDefault();
    busy = true;
    problem = '';
    try {
      if (step === 'setup') {
        await api.configure(apiId.trim(), apiHash.trim(), proxy.trim());
        await refreshTelegram();
        step = app.telegram?.signed_in ? step : 'phone';
      } else if (step === 'phone') {
        await api.sendCode(phone.trim());
        step = 'code';
      } else if (step === 'code') {
        const result = await api.signIn(code.trim());
        if (result.password_needed) step = 'password';
        else await refreshTelegram();
      } else {
        await api.password(password);
        await refreshTelegram();
      }
    } catch (error) {
      problem = (error as Error).message;
    } finally {
      busy = false;
    }
  }
</script>

{#if !app.info.local}
  <p>ورود به تلگرام فقط از روی خود کامپیوتر ممکن است، تا رمزها از شبکه رد نشوند.</p>
{:else}
  <form class="form" onsubmit={next}>
    {#if step === 'setup'}
      <p class="soft">یک بار در <a href="https://my.telegram.org/apps" target="_blank" rel="noopener noreferrer">my.telegram.org/apps</a> برنامه بساز و دو مقدارش را اینجا بگذار.</p>
      <label>api_id<input dir="ltr" inputmode="numeric" bind:value={apiId} required /></label>
      <label>api_hash<input dir="ltr" autocomplete="off" bind:value={apiHash} required /></label>
      <label>پراکسی (اگر لازم است)<input dir="ltr" placeholder="socks5://127.0.0.1:1080" bind:value={proxy} /></label>
    {:else if step === 'phone'}
      <label>شماره‌ی تلفن با کد کشور<input dir="ltr" type="tel" placeholder="+98…" bind:value={phone} required /></label>
    {:else if step === 'code'}
      <p class="soft">تلگرام کدی برایت فرستاد. آن را اینجا بنویس و به کسی نده.</p>
      <label>کد<input dir="ltr" inputmode="numeric" autocomplete="one-time-code" bind:value={code} required /></label>
    {:else}
      <label>رمز دو مرحله‌ای<input type="password" autocomplete="current-password" bind:value={password} required /></label>
    {/if}
    {#if problem}<p class="error" role="alert">{problem}</p>{/if}
    <button class="btn primary" disabled={busy}>{busy ? 'کمی صبر کن…' : step === 'setup' ? 'ادامه' : step === 'phone' ? 'فرستادن کد' : 'ورود'}</button>
    {#if step !== 'setup'}<button type="button" class="btn" onclick={() => (step = step === 'phone' ? 'setup' : 'phone')}>مرحله‌ی قبل</button>{/if}
  </form>
{/if}
