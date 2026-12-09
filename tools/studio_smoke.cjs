/* Lumen Studio 前端冒烟测试：用最小 DOM 桩跑 studio/app.js，抓运行时错误。
   用法： node tools/studio_smoke.cjs   （需要先启动 studio/app.py） */
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const BASE = 'http://127.0.0.1:8620';
const STUDIO = path.join(__dirname, '..', 'studio');
const html = fs.readFileSync(path.join(STUDIO, 'index.html'), 'utf8');
const ids = new Set([...html.matchAll(/id="([^"]+)"/g)].map((m) => m[1]));

const errors = [];
const els = new Map();

class ClassList {
  constructor() { this.s = new Set(); }
  add(...c) { c.forEach((x) => this.s.add(x)); }
  remove(...c) { c.forEach((x) => this.s.delete(x)); }
  contains(c) { return this.s.has(c); }
  toggle(c, force) { (force === undefined ? !this.s.has(c) : !!force) ? this.s.add(c) : this.s.delete(c); }
}

class El {
  constructor(tag = 'div', id = '') {
    this.tagName = tag; this.id = id; this.classList = new ClassList();
    this.style = new Proxy({}, { get: (t, k) => t[k], set: (t, k, v) => { t[k] = v; return true; } });
    this._html = ''; this.textContent = ''; this.value = ''; this.checked = false;
    this.disabled = false; this.src = ''; this.handlers = {}; this.children = [];
  }
  set innerHTML(v) { this._html = v; }
  get innerHTML() { return this._html; }
  addEventListener(t, fn) { (this.handlers[t] ||= []).push(fn); }
  appendChild(c) { this.children.push(c); return c; }
  remove() {}
  click() { (this.handlers.click || []).forEach((f) => f()); }
}

const doc = {
  getElementById: (id) => { if (!ids.has(id)) return null; if (!els.has(id)) els.set(id, new El('div', id)); return els.get(id); },
  createElement: (t) => new El(t),
  createElementNS: (_n, t) => new El(t),
  body: new El('body'),
  addEventListener() {},
};

const sandbox = {
  document: doc,
  window: { addEventListener() {} },
  fetch: (u, o) => fetch(BASE + u, o),
  TextDecoder, console, setTimeout, clearTimeout,
  URLSearchParams, JSON, Math, Promise, String, Number, Error, Object, Array,
};
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
process.on('unhandledRejection', (e) => errors.push('rejection: ' + (e && e.stack || e)));

const $ = (id) => doc.getElementById(id);

(async () => {
  try {
    vm.runInContext(fs.readFileSync(path.join(STUDIO, 'app.js'), 'utf8'), sandbox, { filename: 'app.js' });
  } catch (e) {
    errors.push('load: ' + e.stack);
  }
  await new Promise((r) => setTimeout(r, 800));
  console.log('[1] 场景列表:', ($('scene').innerHTML || '').includes('stilllife') ? 'OK' : '失败');

  $('size').value = '320x240';
  $('spp').value = '16';
  $('depth').value = '6';
  $('aperture').value = '0.02';
  $('nee').checked = true;

  $('render').click();
  for (let i = 0; i < 200; i++) {
    await new Promise((r) => setTimeout(r, 300));
    if ($('status').textContent === '完成') break;
  }
  console.log('[2] 渲染状态:', $('status').textContent);
  console.log('    采样:', $('stat-spp').textContent, '| 用时:', $('stat-ms').textContent,
              '| 光线:', $('stat-rays').textContent, '| 速度:', $('stat-rate').textContent);
  console.log('[3] 进度条:', $('progress').style.width, '| 下载按钮可用:', !$('download').disabled);
  console.log('    预览图长度:', String($('preview').src).length);
  console.log(errors.length ? 'ERRORS:\n' + errors.join('\n---\n') : '[OK] 无运行时错误');
})();
