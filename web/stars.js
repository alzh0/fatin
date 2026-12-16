// Quiet starfield behind the whole page (same as alialzhrani.com), with gentle twinkle and a little parallax on scroll.
(() => {
  const c = document.getElementById("stars");
  const ctx = c.getContext("2d");
  const reduced = false;   // same motion on every device, even with the system "reduce motion" setting on (Windows often has it on)
  let stars = [], w = 0, h = 0, dpr = 1;
  function build() {
    dpr = Math.min(devicePixelRatio || 1, 3);
    const nw = innerWidth, nh = innerHeight;
    // Phones resize the window when the address bar slides in and out while scrolling. Keep the same
    // stars then (only a width change or a big height change re-scatters them).
    const same = stars.length && nw === w && Math.abs(nh - h) < 160;
    w = nw; h = nh;
    c.width = w * dpr; c.height = h * dpr;
    if (same) return;
    const n = Math.round((w * h) / 2600);
    stars = Array.from({ length: n }, () => {
      const big = Math.random() < 0.06;
      return {
        x: Math.random() * w, y: Math.random() * h * 3,
        r: big ? 0.9 + Math.random() * 0.8 : 0.35 + Math.random() * 0.55,
        a: big ? 0.55 + Math.random() * 0.4 : 0.15 + Math.random() * 0.45,
        tw: 0.6 + Math.random() * 2.2, ph: Math.random() * 6.28,
        depth: 0.05 + Math.random() * 0.25,
        warm: Math.random() < 0.3,
      };
    });
  }
  function draw(t) {
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const sy = scrollY;
    for (const s of stars) {
      let y = (s.y - sy * s.depth) % (h * 3);
      if (y < 0) y += h * 3;
      if (y > h) continue;
      const k = reduced ? 1 : 0.65 + 0.35 * Math.sin(t * 0.001 * s.tw + s.ph);
      ctx.globalAlpha = s.a * k;
      ctx.fillStyle = s.warm ? "#cdf5e3" : "#dfe8ff";
      ctx.beginPath(); ctx.arc(s.x, y, s.r, 0, 6.283); ctx.fill();
    }
  }
  // Twinkle is slow, so 30 redraws a second look the same; scrolling still redraws every frame.
  let raf = 0, lastT = 0, lastY = -1;
  function loop(t) {
    // nothing to draw while the hidden sequence covers the screen
    if (!document.body.classList.contains("bh-on") && (t - lastT > 32 || scrollY !== lastY)) { draw(t); lastT = t; lastY = scrollY; }
    raf = requestAnimationFrame(loop);
  }
  addEventListener("resize", () => { build(); draw(performance.now()); });
  build();
  if (reduced) { draw(0); addEventListener("scroll", () => draw(0), { passive: true }); }
  else raf = requestAnimationFrame(loop);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) cancelAnimationFrame(raf); else if (!reduced) raf = requestAnimationFrame(loop);
  });
})();
