'use strict';

const $ = (id) => document.getElementById(id);

let rendering = false;
let lastImage = null;
let sceneList = [];

async function loadScenes() {
  const res = await fetch('/api/scenes');
  sceneList = await res.json();
  const sel = $('scene');
  sel.innerHTML = sceneList.map((s) => `<option value="${s.id}">${s.title}</option>`).join('');
  const sync = () => {
    const s = sceneList.find((x) => x.id === sel.value);
    $('scene-desc').textContent = s ? s.desc : '';
  };
  sel.addEventListener('change', sync);
  sync();
}

function params() {
  const [w, h] = $('size').value.split('x');
  return new URLSearchParams({
    scene: $('scene').value,
    w, h,
    spp: $('spp').value,
    depth: $('depth').value,
    aperture: $('aperture').value,
    nee: $('nee').checked ? '1' : '0',
  });
}

function fmt(n) {
  if (n >= 1e6) return (n / 1e6).toFixed(2) + 'M';
  if (n >= 1e3) return (n / 1e3).toFixed(0) + 'k';
  return String(n);
}

function setBusy(on) {
  $('busy').classList.toggle('on', on);
  $('status').classList.toggle('live', on);
  if (on) $('status').textContent = '渲染中';
  $('render').disabled = on;
  $('placeholder').classList.toggle('hidden', on || !!lastImage);
}

function resetStats(total) {
  $('stat-spp').textContent = `0 / ${total}`;
  $('stat-ms').textContent = '0.0s';
  $('stat-rays').textContent = '0';
  $('stat-rate').textContent = '0';
  $('progress').style.width = '0%';
}

function handle(ev) {
  if (ev.t === 'start') {
    lastImage = null;
    $('download').disabled = true;
    resetStats(ev.spp);
    $('viewer-meta').textContent =
      `${ev.w} × ${ev.h} · ${ev.spp} spp · ${ev.workers} 进程`;
  } else if (ev.t === 'frame' || ev.t === 'done') {
    lastImage = ev.img;
    $('preview').src = ev.img;
    $('placeholder').classList.add('hidden');
    const secs = ev.ms / 1000;
    $('stat-spp').textContent = `${ev.spp} / ${ev.total}`;
    $('stat-ms').textContent = secs.toFixed(1) + 's';
    if (ev.t === 'done') {
      const rays = ev.rays || 0;
      $('stat-rays').textContent = fmt(rays);
      $('stat-rate').textContent = fmt(rays / Math.max(secs, 0.001));
      $('progress').style.width = '100%';
      $('download').disabled = false;
      $('status').textContent = '完成';
    } else {
      const [w, h] = $('size').value.split('x');
      const rays = (+w) * (+h) * ev.spp;
      $('stat-rays').textContent = fmt(rays);
      $('stat-rate').textContent = fmt(rays / Math.max(secs, 0.001));
      $('progress').style.width = `${(ev.spp / ev.total) * 100}%`;
      $('status').textContent = `渲染中 ${Math.round((ev.spp / ev.total) * 100)}%`;
    }
  } else if (ev.t === 'error') {
    $('status').textContent = '出错';
    $('viewer-meta').textContent = ev.msg;
    setBusy(false);
  }
}

async function startRender() {
  if (rendering) return;
  rendering = true;
  setBusy(true);
  try {
    const res = await fetch('/api/render?' + params().toString());
    if (!res.ok || !res.body) throw new Error('请求失败');
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = '';
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let idx;
      while ((idx = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, idx);
        buf = buf.slice(idx + 1);
        if (!line.trim()) continue;
        try { handle(JSON.parse(line)); } catch (e) { /* 忽略半行 */ }
      }
    }
  } catch (err) {
    $('status').textContent = '出错';
    $('viewer-meta').textContent = String(err.message || err);
  } finally {
    rendering = false;
    setBusy(false);
  }
}

function exportPng() {
  if (!lastImage) return;
  const a = document.createElement('a');
  a.href = lastImage;
  a.download = `lumen-${$('scene').value}.png`;
  document.body.appendChild(a);
  a.click();
  a.remove();
}

function bindLabel(id, out, fmtFn) {
  const el = $(id);
  const target = $(out);
  const sync = () => { target.textContent = fmtFn ? fmtFn(el.value) : el.value; };
  el.addEventListener('input', sync);
  sync();
}

function init() {
  loadScenes().catch(() => { $('scene-desc').textContent = '场景列表加载失败'; });
  bindLabel('spp', 'spp-val');
  bindLabel('depth', 'depth-val');
  bindLabel('aperture', 'aperture-val', (v) => Number(v).toFixed(2));
  $('render').addEventListener('click', startRender);
  $('download').addEventListener('click', exportPng);
  $('preview').addEventListener('load', () => $('placeholder').classList.add('hidden'));
}

init();
