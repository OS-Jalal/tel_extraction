<script lang="ts">
  import { number, timeText } from '../lib/format';
  import { api } from '../lib/http';
  import { app, chatOf, fail, mediaUrl } from '../lib/state.svelte';
  import type { Message } from '../lib/types';
  import Icon from './Icon.svelte';
  import MediaView from './MediaView.svelte';
  import Rich from './Rich.svelte';

  let { group, search, showChat, onreply, onchange }: {
    group: Message[];
    search: string;
    showChat: boolean;
    onreply: (m: Message) => void;
    onchange: (m: Message) => void;
  } = $props();

  const first = $derived(group[0]);
  const main = $derived(group.find((m) => m.text) ?? group[0]);
  const marked = $derived(group.find((m) => m.mark));
  const visual = $derived(group.filter((m) => m.media?.path && (m.media.kind === 'photo' || (m.media.kind === 'video' && group.length > 1))));
  const rest = $derived(group.filter((m) => m.media && !visual.includes(m)));
  const chat = $derived(chatOf(first.chat_id));
  const reactions = $derived(group.flatMap((m) => m.reactions ?? []));
  const votes = $derived(main.poll?.votes?.reduce((a, b) => a + b, 0) ?? 0);
  const MEDIA: Record<string, string> = { photo: 'عکس', video: 'ویدیو', gif: 'گیف', audio: 'صدا', voice: 'پیام صوتی', file: 'فایل', sticker: 'استیکر' };
  const EXTRA = { location: 'موقعیت مکانی', contact: 'مخاطب', dice: 'تاس', other: 'محتوایی که تلگرام نشان می‌دهد ولی ذخیره‌شدنی نیست' };

  async function toggle() {
    const target = marked ?? main;
    if (target.mark?.note || target.mark?.tags.length) {
      app.modal = { kind: 'mark', message: target }; // removing would lose what was written
      return;
    }
    try {
      if (target.mark) await api.removeMark(target.chat_id, target.id);
      else await api.setMark(target.chat_id, target.id, '', []);
      onchange({ ...target, mark: target.mark ? null : { note: '', tags: [] } });
    } catch (error) {
      fail(error);
    }
  }
  const open = (index: number) => (app.lightbox = { items: visual, index });
</script>

<article data-date={first.date} data-ids={group.map((m) => `${m.chat_id}:${m.id}`).join(' ')} tabindex="-1">
  {#if showChat && chat}<p class="channel" dir="auto">{chat.title}</p>{/if}
  {#if main.forwarded}<p class="soft">بازفرستاده{main.forwarded_from ? ` از ${main.forwarded_from}` : ''}</p>{/if}
  {#if main.reply}
    <button type="button" class="reply" onclick={() => onreply(main)}>
      در پاسخ به <span dir="auto">{main.reply.text.replace(/\s+/g, ' ') || MEDIA[main.reply.media ?? ''] || 'پیام'}</span>
    </button>
  {/if}

  {#if visual.length}
    <div class="album" data-count={Math.min(visual.length, 3)}>
      {#each visual as m, i (m.id)}
        <button type="button" onclick={() => open(i)} aria-label={`باز کردن ${MEDIA[m.media!.kind]} در اندازه‌ی کامل`}>
          {#if m.media!.kind === 'video'}
            <!-- svelte-ignore a11y_media_has_caption -->
            <video src={mediaUrl(m.media!.path!)} preload="metadata" muted></video><span class="play">▶</span>
          {:else}
            <img src={mediaUrl(m.media!.path!)} alt={m.text.slice(0, 80) || 'عکس پیام'} loading="lazy" width={m.media!.width} height={m.media!.height} />
          {/if}
        </button>
      {/each}
    </div>
  {/if}
  {#each rest as m (m.id)}<MediaView media={m.media!} />{/each}

  {#each group.filter((m) => m.text) as m (m.id)}<Rich text={m.text} entities={m.entities} {search} />{/each}

  {#if main.poll}
    <div class="poll">
      <h3 dir="auto">{main.poll.question}</h3>
      <ol>
        {#each main.poll.options as option, i (i)}
          {const share = $derived(votes ? Math.round(((main.poll.votes?.[i] ?? 0) / votes) * 100) : null)}
          <li dir="rtl">
            <span dir="auto">{option}</span>
            {#if share !== null}<small>{number(share)}٪</small><span class="bar"><i style:width={`${share}%`}></i></span>{/if}
          </li>
        {/each}
      </ol>
      {#if votes}<p class="soft">{number(votes)} رأی، هنگام ذخیره</p>{/if}
    </div>
  {/if}

  {#if main.preview}
    <a class="preview" href={/^https?:/i.test(main.preview.url) ? main.preview.url : undefined} target="_blank" rel="noopener noreferrer">
      {#if main.preview.site}<small>{main.preview.site}</small>{/if}
      {#if main.preview.title}<b dir="auto">{main.preview.title}</b>{/if}
      {#if main.preview.description}<span dir="auto">{main.preview.description}</span>{/if}
    </a>
  {/if}

  {#if main.extra}
    <div class="extra">
      <Icon name={main.extra.kind === 'location' ? 'pin' : main.extra.kind === 'contact' ? 'account' : 'file'} />
      <div>
        <b>{EXTRA[main.extra.kind]}</b>
        {#if main.extra.kind === 'dice'}<p>{main.extra.title} {number(main.extra.value ?? 0)}</p>
        {:else if main.extra.title}<p dir="auto">{main.extra.title}</p>{/if}
        {#if main.extra.phone}<p dir="ltr">{main.extra.phone}</p>{/if}
        {#if main.extra.lat !== undefined}
          <a href={`https://www.openstreetmap.org/?mlat=${main.extra.lat}&mlon=${main.extra.long}#map=16/${main.extra.lat}/${main.extra.long}`} target="_blank" rel="noopener noreferrer">دیدن روی نقشه (اینترنت لازم است)</a>
        {/if}
      </div>
    </div>
  {/if}

  {#if reactions.length}
    <ul class="reactions" aria-label="واکنش‌ها">{#each reactions as [emoji, count], i (i)}<li>{emoji} {number(count)}</li>{/each}</ul>
  {/if}
  {#if marked?.mark?.note || marked?.mark?.tags.length}
    <div class="note">
      {#if marked.mark.note}<p dir="auto">{marked.mark.note}</p>{/if}
      {#each marked.mark.tags as t (t)}<span>{t}</span>{/each}
    </div>
  {/if}

  <footer>
    <time datetime={first.date}>{timeText(first.date)}</time>
    {#if main.sender && main.sender !== chat?.title}<span dir="auto">{main.sender}</span>{/if}
    {#if main.views}<span>{number(main.views)} بازدید</span>{/if}
    {#if main.edited}<span>ویرایش‌شده</span>{/if}
    {#if app.writable}
      <span class="actions">
        <button type="button" class="icon-btn" aria-label="یادداشت و برچسب" title="یادداشت و برچسب" onclick={() => (app.modal = { kind: 'mark', message: marked ?? main })}><Icon name="feed" /></button>
        <button type="button" class={['icon-btn', { on: marked }]} aria-label="نشان کردن" aria-pressed={Boolean(marked)} title="نشان کردن" onclick={toggle}><Icon name="mark" filled={Boolean(marked)} /></button>
      </span>
    {/if}
  </footer>
</article>

<style>
  article { background: var(--panel); border: 1px solid var(--line); border-radius: 16px; padding: 0.8rem 1rem 0.4rem; display: flex; flex-direction: column; gap: 0.45rem; min-width: 0; scroll-margin-top: 0.5rem; }
  article:global(.found) { border-color: var(--accent); box-shadow: 0 0 0 2px var(--accent); }
  .channel { color: var(--accent); font-weight: 800; font-size: 0.85rem; }
  .reply { text-align: start; border-inline-start: 3px solid var(--accent); padding-inline-start: 0.7rem; color: var(--soft); font-size: 0.83rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .album { display: grid; gap: 4px; grid-template-columns: 1fr 1fr; border-radius: 12px; overflow: hidden; }
  .album[data-count='1'] { grid-template-columns: 1fr; }
  .album[data-count='3'] > button:first-child { grid-column: 1 / -1; }
  .album button { position: relative; min-width: 0; background: var(--bg); }
  .album img, .album video { display: block; width: 100%; height: 100%; object-fit: cover; aspect-ratio: 4 / 3; }
  .album[data-count='1'] img { height: auto; max-height: 30rem; aspect-ratio: auto; object-fit: contain; }
  .play { position: absolute; inset: 0; display: grid; place-items: center; color: #fff; font-size: 2rem; text-shadow: 0 0 8px #000; }
  .poll ol { list-style: none; margin: 0.4rem 0; padding: 0; display: flex; flex-direction: column; gap: 0.4rem; }
  .poll li { display: grid; grid-template-columns: 1fr auto; column-gap: 0.75rem; }
  .bar { grid-column: 1 / -1; height: 6px; background: var(--tint); border-radius: 4px; overflow: hidden; }
  .bar i { display: block; height: 100%; background: var(--accent); }
  .preview { display: flex; flex-direction: column; border-inline-start: 3px solid var(--accent); background: var(--tint); border-radius: 8px; padding: 0.4rem 0.75rem; color: var(--ink); text-decoration: none; font-size: 0.85rem; }
  .preview small { color: var(--accent); }
  .extra { display: flex; gap: 0.7rem; align-items: flex-start; background: var(--tint); border-radius: 10px; padding: 0.55rem 0.8rem; }
  .reactions { display: flex; flex-wrap: wrap; gap: 0.35rem; list-style: none; margin: 0; padding: 0; }
  .reactions li { background: var(--tint); border-radius: 99px; padding: 0 0.7rem; font-size: 0.83rem; }
  .note { border: 1px dashed var(--accent); border-radius: 10px; padding: 0.35rem 0.75rem; font-size: 0.85rem; }
  .note span { display: inline-block; background: var(--mark); color: #102c31; border-radius: 6px; padding: 0 0.5rem; margin-inline-end: 0.3rem; }
  footer { display: flex; flex-wrap: wrap; align-items: center; gap: 0 0.9rem; color: var(--soft); font-size: 0.8rem; min-height: 2rem; }
  .actions { margin-inline-start: auto; display: flex; }
  .actions .icon-btn { width: 2.25rem; height: 2.25rem; }
</style>
