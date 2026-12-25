<script lang="ts">
  const PATHS = {
    chats: 'M4 5h16v11H9l-5 4z',
    feed: 'M5 4h14v16H5zM9 9h6M9 13h6',
    gallery: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',
    mark: 'M6 4h12v16l-6-4-6 4z',
    stats: 'M5 20V11M12 20V5M19 20v-6',
    search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM16 16l4 4',
    plus: 'M12 5v14M5 12h14',
    close: 'M6 6l12 12M18 6L6 18',
    calendar: 'M5 6h14v14H5zM5 10h14M9 3v5M15 3v5',
    settings: 'M4 7h10M18 7h2M4 17h2M10 17h10M16 5v4M8 15v4',
    theme: 'M12 4a8 8 0 1 0 0 16zM12 4a8 8 0 0 1 0 16',
    account: 'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM4 20c1.5-4 4.5-5 8-5s6.5 1 8 5',
    down: 'M12 5v14M6 13l6 6 6-6',
    next: 'M9 5l7 7-7 7',
    previous: 'M15 5l-7 7 7 7',
    file: 'M7 3h7l4 4v14H7zM14 3v5h4',
    pin: 'M12 21s-6-5.5-6-11a6 6 0 1 1 12 0c0 5.500-6 11-6 11zM12 8v4M10 10h4',
  };
  let { name, filled = false }: { name: keyof typeof PATHS; filled?: boolean } = $props();
</script>

<svg viewBox="0 0 24 24" aria-hidden="true" class={{ filled }}><path d={PATHS[name]} /></svg>

<style>
  svg { width: 1.3rem; height: 1.3rem; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; flex: none; }
  .filled { fill: currentColor; }
</style>
