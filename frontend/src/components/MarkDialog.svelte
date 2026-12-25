<script lang="ts">
  import { untrack } from 'svelte';
  import { api } from '../lib/http';
  import { app, fail, notify } from '../lib/state.svelte';
  import type { Message } from '../lib/types';
  import Dialog from './Dialog.svelte';

  let { message }: { message: Message } = $props();
  let note = $state(untrack(() => message.mark?.note ?? ''));
  let tags = $state(untrack(() => message.mark?.tags.join('، ') ?? ''));
  const close = () => (app.modal = null);

  async function save(remove: boolean) {
    try {
      const mark = remove ? null : { note: note.trim(), tags: [...new Set(tags.split(/[,،]/).map((t) => t.trim()).filter(Boolean))] };
      if (mark) await api.setMark(message.chat_id, message.id, mark.note, mark.tags);
      else await api.removeMark(message.chat_id, message.id);
      app.updated = { ...message, mark };
      close();
      notify(remove ? 'نشان برداشته شد.' : 'نشان ذخیره شد.');
    } catch (error) {
      fail(error);
    }
  }
</script>

<Dialog title="یادداشت و برچسب" onclose={close}>
  <form class="form" onsubmit={(e) => { e.preventDefault(); save(false); }}>
    <label>یادداشت<textarea rows="3" dir="auto" maxlength="4000" bind:value={note}></textarea></label>
    <label>برچسب‌ها (با ویرگول جدا کن)<input dir="auto" bind:value={tags} /></label>
    <button class="btn primary">ذخیره‌ی نشان</button>
    {#if message.mark}<button type="button" class="btn danger" onclick={() => save(true)}>برداشتن نشان</button>{/if}
  </form>
</Dialog>
