/* Snow on demand (0.19.0, 04/12/2026, door 4 of the advent calendar of the IA Factory): the word "neige" or "snow",
   typed anywhere but in a field one writes in (text input, textarea, select, contenteditable) and without Ctrl, Alt or Cmd, lets snow fall
   for ten seconds over the page, then it stops by itself; typed again, the ten seconds start over. From 4 to 24
   December only (the day of the computer); the rest of the year the word does nothing, unless the tab is armed to try
   it: ?neige=1 on a page lets it fall at once and arms the tab (sessionStorage "bnp-ui-neige", gone with the tab), and
   <html data-neige-apercu>, set by the application for its tech admin, arms the page. A canvas above the
   page (pointer-events none, aria-hidden), removed at the end; since 0.21.0 in the top layer (popover), so above an open
   window (dialog) and a full screen too, and a checkbox, a radio or a button left with the focus does not stop the word. The flakes read --snow-flake and --snow-edge. Nothing
   moves with prefers-reduced-motion. No sound, no request, nothing kept but the armed tab. bnpUi.snow() lets it fall
   from a script, on the same days. */
(function () {
  "use strict";
  var WORDS = ["neige", "snow"], SECONDS = 10, FADE = 1.5, ARMED = "bnp-ui-neige";
  var NOT_TYPED = /^(checkbox|radio|button|submit|reset|image|range|color|file)$/;
  var asked = false, typed = "", typedAt = 0, canvas = null, until = 0, flakes = [], frame = 0, last = "", day = new Date().toDateString();

  function open(date) { return date.getMonth() === 11 && date.getDate() >= 4 && date.getDate() <= 24; }
  function armed() {
    if (asked || document.documentElement.hasAttribute("data-neige-apercu")) { return true; }
    try { return window.sessionStorage.getItem(ARMED) === "1"; } catch (e) { return false; }
  }
  function still() { return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches); }
  function inField(el) {
    for (; el && el.nodeType === 1; el = el.parentNode) {
      var tag = el.tagName;
      if (tag === "INPUT" && NOT_TYPED.test(el.type)) { continue; }
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || el.isContentEditable) { return true; }
    }
    return false;
  }
  function token(name) { return window.getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }
  function flake(width, height, anywhere) {
    var r = 2 + Math.random() * 4;
    return {x: Math.random() * width, y: anywhere ? Math.random() * height : -r * 2 - Math.random() * 40, r: r,
      fall: 30 + r * 18 + Math.random() * 25, sway: 10 + Math.random() * 25, phase: Math.random() * 6.3, speed: .6 + Math.random()};
  }
  function size() {
    var ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(window.innerWidth * ratio);
    canvas.height = Math.round(window.innerHeight * ratio);
    canvas.getContext("2d").setTransform(ratio, 0, 0, ratio, 0, 0);
  }
  function raise() {  // above the windows and the full screen opened since
    if (typeof canvas.showPopover !== "function") { return; }  // an older browser: above the page only
    try {
      if (canvas.matches(":popover-open")) { canvas.hidePopover(); }
      canvas.showPopover();
    } catch (e) { /* above the page only */ }
  }
  function stop() {
    window.cancelAnimationFrame(frame);
    document.removeEventListener("fullscreenchange", raise);
    window.removeEventListener("resize", size);
    if (canvas && canvas.parentNode) { canvas.parentNode.removeChild(canvas); }
    canvas = null; flakes = []; frame = 0;
  }
  function draw(now) {
    if (!canvas) { return; }
    var width = window.innerWidth, height = window.innerHeight, left = (until - now) / 1000;
    if (left <= 0) { stop(); return; }
    var step = Math.min((now - last) / 1000, .05), ctx = canvas.getContext("2d");
    last = now;
    var wanted = Math.round(width * height / 9000);
    while (left > FADE && flakes.length < wanted) { flakes.push(flake(width, height, false)); }
    ctx.clearRect(0, 0, width, height);
    ctx.globalAlpha = Math.min(1, left / FADE);
    ctx.fillStyle = token("--snow-flake");
    ctx.strokeStyle = token("--snow-edge");
    ctx.lineWidth = 1;
    for (var i = flakes.length - 1; i >= 0; i--) {
      var f = flakes[i];
      f.y += f.fall * step;
      f.phase += f.speed * step;
      if (f.y - f.r > height) { flakes.splice(i, 1); continue; }
      ctx.beginPath();
      ctx.arc(f.x + Math.sin(f.phase) * f.sway, f.y, f.r, 0, 6.2832);
      ctx.fill();
      ctx.stroke();
    }
    frame = window.requestAnimationFrame(draw);
  }
  function snow() {
    if (!(open(new Date()) || armed()) || still() || !document.body) { return; }
    until = window.performance.now() + SECONDS * 1000;
    if (canvas) { raise(); return; }
    canvas = document.createElement("canvas");
    canvas.className = "snow-on-demand";
    canvas.setAttribute("aria-hidden", "true");
    canvas.setAttribute("popover", "manual");
    canvas.style.cssText = "display:block;position:fixed;inset:0;width:100%;height:100%;max-width:none;max-height:none;margin:0;padding:0;"
      + "border:0;background:none;overflow:hidden;pointer-events:none;z-index:2147483000";
    document.body.appendChild(canvas);
    raise();
    document.addEventListener("fullscreenchange", raise);
    size();
    window.addEventListener("resize", size);
    for (var i = Math.round(window.innerWidth * window.innerHeight / 18000); i > 0; i--) {
      flakes.push(flake(window.innerWidth, window.innerHeight, true));
    }
    last = window.performance.now();
    frame = window.requestAnimationFrame(draw);
  }
  document.addEventListener("keydown", function (event) {
    if (event.ctrlKey || event.metaKey || event.altKey || event.isComposing || inField(event.target)) { return; }
    var key = event.key || "";
    if (key.length !== 1) { return; }
    var now = Date.now();
    if (now - typedAt > 1500) { typed = ""; }
    typedAt = now;
    typed = (typed + key.toLowerCase()).slice(-8);
    for (var i = 0; i < WORDS.length; i++) {
      if (typed.slice(-WORDS[i].length) === WORDS[i]) { typed = ""; snow(); return; }
    }
  });
  if (/[?&]neige=1(?:&|#|$)/.test(window.location.search)) {  // try it before the day: at once, and armed for the tab
    asked = true;
    try { window.sessionStorage.setItem(ARMED, "1"); } catch (e) { /* a private window: this page only */ }
    if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", snow); } else { snow(); }
  }
  window.bnpUi = window.bnpUi || {};
  window.bnpUi.snow = snow;
}());
