<script lang="ts">
  import { size } from '../lib/format';
  import { app, mediaUrl } from '../lib/state.svelte';
  import type { Media } from '../lib/types';
  import Icon from './Icon.svelte';

  let { media }: { media: Media } = $props();
  const NAMES: Record<string, string> = { photo: 'عکس', video: 'ویدیو', gif: 'گیف', audio: 'صدا', voice: 'پیام صوتی', file: 'فایل', sticker: 'استیکر' };
  const SKIPPED = { size: 'به‌خاطر حجم زیاد ذخیره نشده', protected: 'صاحب کانال اجازه‌ی ذخیره نداده', deleted: 'از تلگرام حذف شده' };
  const extension = $derived(media.path?.split('.').pop() ?? '');
  const src = $derived(media.path ? mediaUrl(media.path) : '');
  // what the server will not show in the page is offered as a download
  const video = $derived((media.kind === 'video' || media.kind === 'gif' || media.kind === 'sticker') && ['mp4', 'webm', 'mov'].includes(extension));
  const audio = $derived((media.kind === 'audio' || media.kind === 'voice') && ['mp3', 'ogg', 'oga', 'opus', 'm4a', 'wav'].includes(extension));
  const image = $derived((media.kind === 'photo' || media.kind === 'sticker') && ['jpg', 'jpeg', 'png', 'gif', 'webp'].includes(extension));
  const label = $derived(media.name ?? NAMES[media.kind]);
  const download = $derived(app.writable ? `${src}?download=${encodeURIComponent(media.name ?? `${NAMES[media.kind]}.${extension}`)}` : src);
</script>

{#if !media.path}
  <p class="missing"><Icon name="file" /><span><bdi>{label}</bdi>{media.size ? ` (${size(media.size)})` : ''}: {SKIPPED[media.skipped!] ?? 'هنوز ذخیره نشده'}</span></p>
{:else if image}
  <img {src} alt={label} loading="lazy" width={media.width} height={media.height} />
{:else if video}
  <!-- svelte-ignore a11y_media_has_caption -->
  <video {src} controls playsinline preload="metadata" loop={media.kind !== 'video'} width={media.width} height={media.height}></video>
{:else if audio}
  <div><p class="soft"><bdi>{label}</bdi></p><audio {src} controls preload="none"></audio></div>
{:else}
  <a class="file" href={download} download={media.name ?? ''}><Icon name="file" /><span><bdi>{label}</bdi><small>{media.size ? size(media.size) : ''}</small></span></a>
{/if}

<style>
  img, video { display: block; max-width: 100%; max-height: 28rem; height: auto; border-radius: 12px; }
  audio { display: block; width: 100%; }
  .file, .missing { display: flex; align-items: center; gap: 0.6rem; background: var(--tint); border-radius: 10px; padding: 0.55rem 0.8rem; }
  .file { text-decoration: none; color: var(--ink); }
  .file span { min-width: 0; overflow-wrap: anywhere; }
  small { display: block; color: var(--soft); }
  .missing { background: none; border: 1px dashed var(--line); color: var(--soft); font-size: 0.85rem; }
</style>
