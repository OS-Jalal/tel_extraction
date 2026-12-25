<script lang="ts">
  import { tick, untrack } from 'svelte';
  import { dayEdge, dayText, groupAlbums, months, number, type Month } from '../lib/format';
  import { app, chatOf, data, fail, go } from '../lib/state.svelte';
  import type { Day, Kind, Message, Query, Tag } from '../lib/types';
  import Icon from './Icon.svelte';
  import MessageCard from './MessageCard.svelte';
  import MonthRail from './MonthRail.svelte';

  let { marked = false }: { marked?: boolean } = $props();

  const STEP = 50;
  const KEEP = 400; // more than this in the page makes phones slow
  const KINDS: [Kind, string][] = [['all', 'همه'], ['photo', 'عکس'], ['video', 'ویدیو'], ['audio', 'صدا'], ['file', 'فایل'], ['link', 'پیوند']];

  let typed = $state('');
  let text = $state('');
  let kind = $state<Kind>('all');
  let tag = $state<string | null>(null);
  let topic = $state<number | null>(null);
  let from = $state<string>('');
  let to = $state<string>('');
  let items = $state.raw<Message[]>([]);
  let older = $state.raw<string | null>(null);
  let newer = $state.raw<string | null>(null);
  let total = $state(0);
  let loading = $state(true);
  let days = $state.raw<Day[]>([]);
  let allDays = $state.raw<Day[]>([]);
  let tags = $state.raw<Tag[]>([]);
  let showDates = $state(false);
  let railOpen = $state(false);
  let visibleDay = $state('');
  let feed = $state<HTMLElement>();
  let inner = $state<HTMLElement>();
  let generation = 0;
  let pinned = true; // the view stays at the newest message while fonts and pictures settle
  let timer: ReturnType<typeof setTimeout>;

  const chat = $derived(!marked && app.chat !== null ? chatOf(app.chat) : undefined);
  const range = $derived(months(allDays));
  const query = $derived.by((): Query => {
    const first = range.find((m) => m.key === from);
    const last = range.find((m) => m.key === to);
    return {
      chat: marked ? null : app.chat,
      text,
      kind,
      marked,
      tag,
      topic,
      since: first ? dayEdge(first.first) : null,
      until: last ? dayEdge(last.last, true) : null,
    };
  });
  const filtered = $derived(Boolean(text || kind !== 'all' || tag || topic !== null || from || to));
  const groups = $derived(groupAlbums(items));

  $effect(() => {
    app.chat;
    untrack(() => {
      topic = null;
      from = to = '';
    });
  });
  // the same question asked again as a new object must not move the reader
  const asked = $derived(JSON.stringify(query));
  $effect(() => {
    asked;
    app.version;
    untrack(() => load(query));
  });
  $effect(() => {
    if (!app.fresh) return;
    untrack(() => {
      if (pinned) load(query);
      // someone reading older messages keeps their place; newer ones load when they scroll down
      else if (items.length && !newer) {
        const last = items[items.length - 1];
        newer = `${last.date}|${last.chat_id}|${last.id}`;
      }
    });
  });
  $effect(() => {
    const updated = app.updated;
    if (!updated) return;
    untrack(() => {
      items = items.map((m) => (m.chat_id === updated.chat_id && m.id === updated.id ? updated : m));
      data().tags().then((result) => (tags = result), fail);
    });
  });
  $effect(() => {
    const id = marked ? null : app.chat;
    app.version;
    app.fresh;
    untrack(() => {
      data().days({ chat: id, marked }).then((result) => (allDays = result), fail);
      data().tags().then((result) => (tags = result), fail);
    });
  });

  $effect(() => {
    if (!inner || !feed) return;
    const settle = new ResizeObserver(() => {
      if (pinned && feed) feed.scrollTop = feed.scrollHeight;
    });
    settle.observe(inner);
    settle.observe(feed);
    return () => settle.disconnect();
  });

  const shownIds = () => items.map((m) => `${m.chat_id}:${m.id}`).join();

  async function load(q: Query) {
    const mine = ++generation;
    loading = true;
    try {
      const [page, found] = await Promise.all([data().messages(q, { limit: STEP }), data().days(q)]);
      if (mine !== generation) return;
      ({ items, older, newer, total } = page);
      days = found;
      await tick();
      pinned = !newer;
      if (feed) feed.scrollTop = feed.scrollHeight;
      mark();
    } catch (error) {
      fail(error);
    } finally {
      if (mine === generation) loading = false;
    }
  }

  let busy = false;
  async function more(direction: 'older' | 'newer') {
    const cursor = direction === 'older' ? older : newer;
    if (!cursor || busy || !feed) return;
    busy = true;
    const mine = generation;
    try {
      const page = await data().messages(query, direction === 'older' ? { before: cursor, limit: STEP } : { after: cursor, limit: STEP });
      if (mine !== generation) return;
      // the message at the top of the view must stay where it is while the list around it changes
      const anchor = [...feed.querySelectorAll<HTMLElement>('article')].find((a) => a.getBoundingClientRect().bottom > feed!.getBoundingClientRect().top);
      const at = anchor?.getBoundingClientRect().top;
      let next = direction === 'older' ? [...page.items, ...items] : [...items, ...page.items];
      if (direction === 'older') older = page.older;
      else newer = page.newer;
      if (next.length > KEEP) {
        next = direction === 'older' ? next.slice(0, KEEP) : next.slice(-KEEP);
        const edge = direction === 'older' ? next[next.length - 1] : next[0];
        const value = `${edge.date}|${edge.chat_id}|${edge.id}`;
        if (direction === 'older') newer = value;
        else older = value;
      }
      items = next;
      await tick();
      if (anchor?.isConnected && at !== undefined) feed.scrollTop += anchor.getBoundingClientRect().top - at;
    } catch (error) {
      fail(error);
    } finally {
      busy = false;
    }
  }

  function scrolled() {
    if (!feed) return;
    pinned = !newer && feed.scrollHeight - feed.scrollTop - feed.clientHeight < 40;
    if (feed.scrollTop < 600) more('older');
    if (feed.scrollHeight - feed.scrollTop - feed.clientHeight < 600) more('newer');
    requestAnimationFrame(mark);
  }
  /** Tells the month rail which day is at the top. */
  function mark() {
    if (!feed) return;
    const top = feed.getBoundingClientRect().top;
    const first = [...feed.querySelectorAll<HTMLElement>('article')].find((a) => a.getBoundingClientRect().bottom > top + 40);
    visibleDay = first?.dataset.date ?? '';
  }

  /** Loads the messages around a moment and puts the first one at or after it at the top. */
  async function jump(date: string, id?: string) {
    const mine = ++generation;
    loading = true;
    railOpen = false;
    pinned = false;
    try {
      const page = await data().messages(query, { around: `${date}|-9007199254740991|0`, limit: STEP });
      if (mine !== generation) return;
      ({ items, older, newer, total } = page);
      await tick();
      const cards = [...(feed?.querySelectorAll<HTMLElement>('article') ?? [])];
      const target = cards.find((a) => (id ? a.dataset.ids?.split(' ').includes(id) : a.dataset.date! >= date)) ?? cards.at(-1);
      target?.scrollIntoView({ block: 'start' });
      if (id && target) {
        target.classList.add('found');
        target.focus({ preventScroll: true });
        setTimeout(() => target.classList.remove('found'), 1800);
      }
      mark();
    } catch (error) {
      fail(error);
    } finally {
      if (mine === generation) loading = false;
    }
  }
  const jumpMonth = (month: Month) => jump(dayEdge(month.first));

  async function reply(message: Message) {
    const id = `${message.chat_id}:${message.reply_to}`;
    if (!shownIds().split(',').includes(id) && filtered) {
      typed = text = '';
      kind = 'all';
      tag = null;
      topic = null;
      from = to = '';
      await tick();
    }
    await jump(message.reply!.date, id);
  }

  function search() {
    clearTimeout(timer);
    timer = setTimeout(() => (text = typed.trim()), 250);
  }
</script>

<div class={['reader', { 'rail-open': railOpen }]}>
  <section class="column">
    <header>
      <div class="title">
        <div>
          <h2 dir="auto">{marked ? 'نشان‌ها' : (chat?.title ?? 'همه‌ی کانال‌ها')}</h2>
          <p class="soft" role="status">{#if loading}در حال بارگذاری…{:else}{number(total)} پیام{filtered ? ' پیدا شد' : ''}{/if}</p>
        </div>
        <button type="button" class="icon-btn rail-toggle" aria-label="ماه‌ها" aria-expanded={railOpen} onclick={() => (railOpen = !railOpen)}><Icon name="calendar" /></button>
        <button type="button" class="icon-btn phone-only" aria-label="آمار" onclick={() => go('stats')}><Icon name="stats" /></button>
      </div>
      <label class="search">
        <Icon name="search" />
        <input type="search" dir="auto" autocomplete="off" bind:value={typed} oninput={search} placeholder={chat ? 'جستجو در همین کانال' : marked ? 'جستجو در نشان‌ها' : 'جستجو در همه‌ی کانال‌ها'} aria-label="جستجو در پیام‌ها" />
      </label>
      <div class="chips" role="group" aria-label="نوع پیام">
        {#each KINDS as [value, label] (value)}
          <button type="button" aria-pressed={kind === value} onclick={() => (kind = value)}>{label}</button>
        {/each}
        <button type="button" aria-pressed={showDates || Boolean(from || to)} aria-expanded={showDates} onclick={() => (showDates = !showDates)}>بازه‌ی زمانی</button>
      </div>
      {#if showDates}
        <div class="dates">
          <label>از ماه
            <select bind:value={from}><option value="">اول</option>{#each range as m (m.key)}<option value={m.key}>{m.name} {m.year}</option>{/each}</select>
          </label>
          <label>تا ماه
            <select bind:value={to}><option value="">آخر</option>{#each range as m (m.key)}<option value={m.key}>{m.name} {m.year}</option>{/each}</select>
          </label>
        </div>
      {/if}
      {#if marked && tags.length}
        <div class="chips" role="group" aria-label="برچسب">
          <button type="button" aria-pressed={tag === null} onclick={() => (tag = null)}>همه‌ی برچسب‌ها</button>
          {#each tags as t (t.tag)}<button type="button" aria-pressed={tag === t.tag} onclick={() => (tag = t.tag)}>{t.tag}</button>{/each}
        </div>
      {/if}
      {#if chat?.topics?.length}
        <div class="chips" role="group" aria-label="تاپیک">
          <button type="button" aria-pressed={topic === null} onclick={() => (topic = null)}>همه‌ی تاپیک‌ها</button>
          {#each chat.topics as t (t.id)}<button type="button" aria-pressed={topic === t.id} onclick={() => (topic = t.id)}>{t.title}</button>{/each}
        </div>
      {/if}
    </header>

    <div class="feed" bind:this={feed} onscroll={scrolled}>
      <div class="inner" bind:this={inner}>
        {#if older}<button type="button" class="btn more" onclick={() => more('older')}>پیام‌های قدیمی‌تر</button>{/if}
        {#each groups as group, i (`${group[0].chat_id}:${group[0].id}`)}
          {const day = $derived(dayText(group[0].date))}
          {#if i === 0 || dayText(groups[i - 1][0].date) !== day}<h3 class="day">{day}</h3>{/if}
          <MessageCard {group} search={text} showChat={app.chat === null || marked} onreply={reply} />
        {:else}
          {#if !loading}
            <div class="empty">
              {#if marked && !filtered}
                <p>هنوز پیامی را نشان نکرده‌ای. ستاره‌ی زیر هر پیام آن را اینجا نگه می‌دارد.</p>
              {:else if filtered}
                <p>پیامی پیدا نشد. واژه‌ی دیگری بنویس یا فیلترها را بردار.</p>
              {:else}
                <p>این آرشیو هنوز پیامی ندارد.</p>
              {/if}
            </div>
          {/if}
        {/each}
        {#if newer}<button type="button" class="btn more" onclick={() => more('newer')}>پیام‌های تازه‌تر</button>{/if}
      </div>
    </div>
    {#if newer}
      <button type="button" class="latest" aria-label="رفتن به تازه‌ترین پیام" onclick={() => load(query)}><Icon name="down" /></button>
    {/if}
  </section>
  <div class="rail"><MonthRail {days} current={visibleDay} onpick={jumpMonth} /></div>
</div>

<style>
  .reader { display: grid; grid-template-columns: minmax(0, 1fr) 15rem; grid-template-rows: minmax(0, 1fr); height: 100%; position: relative; }
  .column { display: flex; flex-direction: column; min-height: 0; position: relative; }
  header { padding: 0.6rem 1.25rem; display: flex; flex-direction: column; gap: 0.5rem; width: 100%; max-width: 48rem; margin: 0 auto; }
  .title { display: flex; align-items: center; gap: 0.25rem; }
  .title div { flex: 1; min-width: 0; line-height: 1.5; }
  .title h2 { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .search { display: flex; align-items: center; gap: 0.5rem; background: var(--panel); border: 1px solid var(--line); border-radius: 14px; padding: 0 0.8rem; color: var(--soft); }
  .search:focus-within { border-color: var(--accent); }
  .search input { border: 0; background: none; padding: 0; min-width: 0; color: var(--ink); }
  .dates { display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; font-size: 0.85rem; }
  .feed { flex: 1; overflow-y: auto; overscroll-behavior: contain; overflow-anchor: none; }
  .inner { max-width: 48rem; margin: 0 auto; padding: 0 1.25rem 1.5rem; display: flex; flex-direction: column; gap: 0.6rem; }
  .day { text-align: center; color: var(--soft); margin-top: 0.6rem; font-size: 0.8rem; }
  .more { align-self: center; flex: none; }
  .latest { position: absolute; bottom: 1rem; inset-inline-end: 1rem; width: 2.9rem; height: 2.9rem; border-radius: 50%; background: var(--panel); border: 1px solid var(--line); display: grid; place-items: center; }
  .rail { background: var(--panel); border-inline-start: 1px solid var(--line); min-height: 0; }
  .rail-toggle, .phone-only { display: none; }

  @media (max-width: 1099px) {
    .reader { grid-template-columns: minmax(0, 1fr); }
    .rail { display: none; position: absolute; inset-block: 0; inset-inline-end: 0; width: min(17rem, 80%); z-index: 5; box-shadow: 0 0 2rem rgb(0 0 0 / 0.25); }
    .rail-open .rail { display: block; }
    .rail-toggle { display: inline-grid; }
    /* the drawer covers the end of the header, so its toggle stays above it */
    .rail-open .rail-toggle { position: relative; z-index: 6; }
  }
  @media (max-width: 699px) {
    header { padding: 0.5rem 0.75rem; }
    .inner { padding: 0 0.6rem 1rem; }
    .phone-only { display: inline-grid; }
  }
</style>
