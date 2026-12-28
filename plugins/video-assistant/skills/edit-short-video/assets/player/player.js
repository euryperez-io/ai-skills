// Plays a render in the review and b-roll pages: it streams its levels (.levels/<id>/, made by stream_levels.py), says
// which one is on screen and can stay in the highest one. Without levels, or in a page opened as a file, it plays the MP4.
window.StreamPlayer = (() => {
  const saved = key => { try { return localStorage.getItem(key); } catch (_) { return null; } };
  const save = (key, value) => { try { localStorage.setItem(key, value); } catch (_) {} };
  const now = () => performance.now();
  const open = new Set();
  let pinned = saved("review-quality") === "max", opened = false;

  // source: {levels: ".levels/<id>" or "", file: "<render>.mp4"}. onState(state) is called every time the text changes.
  function attach(video, source, { onState = () => {}, at = 0, play = false } = {}) {
    const state = { level: "", via: "", loading: false, replaced: false, unsupported: false };
    const times = { via: "", ready: null, start: null, stalls: 0, stalled: 0, jumps: [], levels: {}, pinned: false, mbps: null };
    const asked = opened ? now() : 0;                 // the first one counts from the opening of the page
    opened = true;
    const off = new AbortController();
    const on = (name, run, more = {}) => video.addEventListener(name, run, { signal: off.signal, ...more });
    let hls = null, closed = false, recovered = -1e4;
    const tell = () => { if (!closed) onState(state); };
    const top = () => hls.levels.reduce((best, level, i, all) => (level.bitrate > all[best].bitrate ? i : best), 0);

    function plain(url, via) {
      const from = video.currentTime || at, going = play || !video.paused;
      if (hls) hls.destroy();
      hls = null;
      state.level = "";
      state.via = times.via = via;
      video.src = url;
      if (from) on("loadedmetadata", () => { video.currentTime = from; }, { once: true });
      if (going) video.play().catch(() => {});
      tell();
    }
    const native = () => plain(`${source.levels}/${pinned ? "high/index" : "master"}.m3u8`, "native");
    const file = () => plain(source.file, "file");

    function stream() {
      state.via = times.via = "hls.js";
      const speed = +saved("review-speed") || 2e7;      // the highest level first, unless the last visit was slow
      hls = new Hls({
        startPosition: at || -1, maxBufferLength: 60, maxBufferSize: 150e6, backBufferLength: Infinity,
        startLevel: speed < 4.5e6 ? 0 : speed < 7e6 ? 1 : 2, testBandwidth: false,
        abrEwmaDefaultEstimate: Math.min(4e7, Math.max(1e6, speed)), abrBandWidthUpFactor: 0.9
      });
      hls.on(Hls.Events.MANIFEST_PARSED, () => { if (pinned) hls.currentLevel = top(); if (play) video.play().catch(() => {}); });
      hls.on(Hls.Events.FRAG_CHANGED, (_, data) => { state.level = hls.levels[data.frag.level].name; tell(); });
      hls.on(Hls.Events.FRAG_LOADED, () => { if (hls.bandwidthEstimate) save("review-speed", Math.round(hls.bandwidthEstimate)); });
      hls.on(Hls.Events.ERROR, (_, data) => {
        if (!data.fatal) return;
        const missing = data.response && data.response.code === 404;
        if (missing && hls.levels.length) { state.replaced = true; tell(); }      // another render took its place
        else if (missing || !hls.levels.length && data.type === Hls.ErrorTypes.MEDIA_ERROR || now() - recovered < 3000) file();
        else if (data.type === Hls.ErrorTypes.MEDIA_ERROR) { recovered = now(); hls.recoverMediaError(); }
        else setTimeout(() => { if (hls) hls.startLoad(); }, 1500);
      });
      hls.loadSource(`${source.levels}/master.m3u8`);
      hls.attachMedia(video);
      tell();
    }

    // What the person really waited: from opening the page until it can play, from pressing play, in stalls and in jumps
    let pressed = 0, jump = 0, stall = 0, last = 0;
    const running = () => {
      if (jump) { times.jumps.push(Math.round(now() - jump)); jump = 0; }
      else if (stall) { times.stalls++; times.stalled += Math.round(now() - stall); }
      stall = 0;
      if (state.loading) { state.loading = false; tell(); }
    };
    on("canplay", () => { times.ready ??= Math.round(now() - asked); });
    on("play", () => { if (times.start === null && !pressed) pressed = now(); });
    on("playing", () => { if (times.start === null && pressed) times.start = Math.round(now() - pressed); running(); });
    on("seeking", () => { if (times.start !== null) jump ||= now(); stall = 0; });
    on("seeked", running);
    on("waiting", () => { state.loading = true; tell(); if (times.start !== null && !jump) stall ||= now(); });
    on("timeupdate", () => {
      const step = video.currentTime - last, level = state.level || "unknown";
      if (step > 0 && step < 1) times.levels[level] = +((times.levels[level] || 0) + step).toFixed(2);
      last = video.currentTime;
    });
    on("error", () => { if (state.via === "native") file(); else if (state.via === "file") { state.unsupported = true; tell(); } });

    const player = {
      state,
      times: () => ({ ...times, pinned, mbps: hls ? +(hls.bandwidthEstimate / 1e6).toFixed(1) : null }),
      pin() {
        if (hls && hls.levels.length) { if (pinned) hls.currentLevel = top(); else hls.nextLevel = -1; }
        else if (state.via === "native") native();
        tell();
      },
      close() {
        closed = true;
        open.delete(player);
        off.abort();
        if (hls) hls.destroy();
        hls = null;
        video.pause();
        video.removeAttribute("src");
        video.load();
      }
    };
    open.add(player);
    if (!source.levels || location.protocol === "file:") file();
    else if (window.Hls && Hls.isSupported()) stream();
    else if (video.canPlayType("application/vnd.apple.mpegurl")) native();
    else file();
    return player;
  }

  function describe(state, L) {
    if (state.replaced) return L.replaced;
    if (state.unsupported) return L.unsupported;
    const text = state.via === "file" ? L.now_file
      : state.via === "native" ? (pinned ? L.now_max : L.now_auto)
      : { high: L.now_high, medium: L.now_medium, light: L.now_light }[state.level] || L.ready;
    return state.loading ? `${text}. ${L.loading}` : text;
  }

  return {
    attach, describe,
    get pinned() { return pinned; },
    pin(value) { pinned = value; save("review-quality", value ? "max" : "auto"); open.forEach(player => player.pin()); }
  };
})();
