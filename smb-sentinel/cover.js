"use strict";
// Shared opening and feed-safe framing for every episode.
//
// Feeds preview a video with its first frame, and Facebook's feed crops 9:16 to
// 4:5 (only y 285 to 1635 of 1920 is seen). So each film starts mid-action under
// a large hook, and scenes are fitted inside that window.
//
//   start  film time of the first exported frame (compose.py --start)
//   end    when the hook has left; hl: when normal headlines may appear
//   hook   two short lines; ground: "navy" or "amber"
//   shot   [scale, y offset, x offset(t)] of the first scene while the hook is up
//   fit    scale of the scenes afterwards, below the headline
window.installCover = function (o) {
  const inner = window.seek, clamp = (x) => Math.max(0, Math.min(1, x)), TOP = 306, OLD = 250;
  const amber = o.ground === "amber", el = document.createElement("div");
  el.style.cssText = `position:absolute;left:0;top:0;width:1080px;height:748px;background:${amber ? "#f2a541" : "#0d1b31"}`;
  el.innerHTML = `<div style="position:absolute;left:0;right:0;top:336px;text-align:center;font-family:Newsreader;font-weight:460;font-size:${o.size || 158}px;line-height:164px;letter-spacing:-.03em;white-space:nowrap;color:${amber ? "#0d1b31" : "#f4f0e5"}">${o.hook[0]}<br><span style="color:${amber ? "#0d1b31" : "#f2a541"}">${o.hook[1]}</span></div>`;
  const stage = document.querySelector("#stage"), hl = document.querySelector("#hl"), st = document.createElement("style");
  st.textContent = ".scene, .fill, svg.fill { overflow: visible !important; } .scene.night { box-shadow: 0 0 0 400px #0d1b31; } .scene.day { box-shadow: 0 0 0 400px #f6f3ea; }";
  document.head.appendChild(st); stage.appendChild(el);
  const scenes = [...document.querySelectorAll(".scene")];
  scenes.forEach((s) => { s.style.transformOrigin = "540px 0"; });
  window.seek = function (t, track = "full") {
    inner(t, track);
    const x = clamp((t - (o.end - 0.36)) / 0.36), out = x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
    const y1 = TOP - OLD * o.fit, L = (a, b) => a + (b - a) * out;
    scenes.forEach((s, k) => {
      if (k === scenes.length - 1) return;                       // the signature is already centred
      s.style.transform = k === 0 ? `translate(${L(o.shot[2] ? o.shot[2](t) : 0, 0).toFixed(2)}px, ${L(o.shot[1], y1).toFixed(2)}px) scale(${L(o.shot[0], o.fit).toFixed(5)})` : `translateY(${y1}px) scale(${o.fit})`;
    });
    el.style.display = track === "H" || t >= o.end ? "none" : "block";
    el.style.transform = `translateY(${(-770 * out).toFixed(2)}px)`;
    hl.style.transform = `translateY(${TOP - OLD}px)`;
    hl.style.opacity = clamp((t - o.hl) / 0.15);
  };
};
