<script lang="ts">
  import { api } from '../lib/http';
  import { app, fail, notify, refreshTelegram } from '../lib/state.svelte';
  import Dialog from './Dialog.svelte';
  import SignIn from './SignIn.svelte';

  const close = () => (app.modal = null);
  async function logout() {
    try {
      await api.logout();
      await refreshTelegram();
      notify('از تلگرام خارج شدی.');
    } catch (error) {
      fail(error);
    }
  }
</script>

<Dialog title="حساب تلگرام" onclose={close}>
  {#if app.telegram?.signed_in}
    <div class="form">
      <p>وارد شده با نام <bdi><b>{app.telegram.name}</b></bdi></p>
      {#if app.info.local}<button type="button" class="btn danger" onclick={logout}>خروج از تلگرام</button>{/if}
    </div>
  {:else}
    <SignIn />
  {/if}
</Dialog>
