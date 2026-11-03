import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

// Exercise the script actually shipped in HTML, including its serialized configuration.
const html = readFileSync(new URL('../dist/index.html', import.meta.url), 'utf8');
const scripts = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)];
const data = scripts.find(([, attrs]) => attrs.includes('id="bg-config"'))[2];
const runtime = scripts.find(([, attrs, body]) => !attrs.includes('application/json') && body.includes('window.__dshBg'))[2];
const initialPhoto = html.match(/--bg-photo:url\(['"]?([^'"\)]+)/)[1];
const flush = () => new Promise((resolve) => setImmediate(resolve));

function setup({ reducedMotion = false, storageUnavailable = false } = {}) {
  const properties = new Map([
    ['--bg-photo', `url('${initialPhoto}')`],
    ['--bg-photo-back', `url('${initialPhoto}')`],
  ]);
  const stored = new Map();
  const images = [];
  const layers = [false, true].map((back) => {
    const listeners = new Map();
    return {
      active: back ? 'false' : 'true',
      classList: { contains: (name) => back && name === 'bg-layer-back' },
      style: { removeProperty(name) { delete this[name]; } },
      setAttribute(name, value) { assert.equal(name, 'data-active'); this.active = value; },
      getBoundingClientRect() { return {}; },
      addEventListener(name, fn) { listeners.set(name, fn); },
      removeEventListener(name) { listeners.delete(name); },
      endTransition() { listeners.get('transitionend')?.({ target: this, propertyName: 'opacity' }); },
      property: back ? '--bg-photo-back' : '--bg-photo',
    };
  });
  class Photo {
    constructor() { images.push(this); }
    decode() { return this.decodeFailed ? Promise.reject(new Error('decode failed')) : Promise.resolve(); }
    load() { this.onload(); }
    fail() { this.onerror(); }
  }
  const window = {
    localStorage: {
      getItem: (key) => stored.get(key) ?? null,
      setItem(key, value) {
        if (storageUnavailable) throw new Error('storage unavailable');
        stored.set(key, value);
      },
    },
    matchMedia: () => ({ matches: reducedMotion }),
  };
  const root = { className: '', style: { setProperty: (name, value) => properties.set(name, value) } };
  const document = {
    documentElement: root,
    getElementById: () => ({ textContent: data }),
    querySelector: (selector) => layers.find((layer) => selector.includes(`"${layer.active}"`)),
  };
  vm.runInNewContext(runtime, { window, document, Image: Photo, Promise, Date, console, setTimeout, clearTimeout });
  assert.ok(window.__dshBg, 'runtime initialized');
  const api = window.__dshBg;
  const next = api.data.ids.find((id) => id !== api.current());
  return { api, next, layers, properties, stored, images };
}

async function finish(harness, pending) {
  harness.images.at(-1).load();
  await flush();
  harness.layers.find((layer) => layer.style.zIndex === '-1').endTransition();
  assert.equal(await pending, true);
}

test('keeps the old photo until decoding, then fades the new layer above it and persists success', async () => {
  const h = setup();
  const oldId = h.api.current();
  const before = new Map(h.properties);
  const oldLayer = h.layers[0];
  const pending = h.api.apply(h.next);
  assert.deepEqual(h.properties, before, 'preloading never clears the current image');
  assert.equal(h.api.current(), oldId);
  h.images[0].load();
  await flush();
  assert.equal(h.properties.get(oldLayer.property), before.get(oldLayer.property), 'outgoing layer retains its old photo');
  assert.equal(oldLayer.active, 'true', 'old layer remains opaque underneath the fade');
  assert.equal(h.layers[1].active, 'true');
  assert.equal(h.stored.size, 0, 'pending fades are not persisted');
  h.layers[1].endTransition();
  assert.equal(await pending, true);
  assert.equal(h.layers.filter((layer) => layer.active === 'true').length, 1);
  assert.equal(h.api.current(), h.next);
  assert.equal(JSON.parse(h.stored.get('bg-v1')).id, h.next);
  assert.equal(h.properties.get('--bg-photo'), h.properties.get('--bg-photo-back'));
  // The next transition works immediately, even when the outgoing layer just became hidden.
  await finish(h, h.api.apply(oldId));
  assert.equal(h.api.current(), oldId);
});

test('load and decode failures preserve the visible photo and saved choice', async () => {
  for (const decodeFailure of [false, true]) {
    const h = setup();
    const before = new Map(h.properties);
    const oldId = h.api.current();
    const pending = h.api.apply(h.next);
    if (decodeFailure) { h.images[0].decodeFailed = true; h.images[0].load(); }
    else h.images[0].fail();
    assert.equal(await pending, false);
    assert.deepEqual(h.properties, before);
    assert.equal(h.api.current(), oldId);
    assert.equal(h.stored.size, 0);
    await finish(h, h.api.apply(h.next));
  }
});

test('ignores concurrent requests without queueing extra image loads', async () => {
  const h = setup();
  const pending = h.api.apply(h.next);
  assert.equal(await h.api.apply(h.next), false);
  assert.equal(h.images.length, 1);
  await finish(h, pending);
});

test('reduced motion finishes without waiting for an opacity transition', async () => {
  const h = setup({ reducedMotion: true });
  const pending = h.api.apply(h.next);
  h.images[0].load();
  assert.equal(await pending, true);
  assert.equal(h.layers.filter((layer) => layer.active === 'true').length, 1);
});

test('storage failure does not prevent a successful visible change', async () => {
  const h = setup({ storageUnavailable: true });
  await finish(h, h.api.apply(h.next));
  assert.equal(h.api.current(), h.next);
});

test('rejects absent, unknown and already visible photo IDs without loading', async () => {
  const h = setup();
  for (const id of ['', 'not-in-pool', h.api.current()]) assert.equal(await h.api.apply(id), false);
  assert.equal(h.images.length, 0);
});

test('finishes when the browser omits transitionend', async () => {
  const h = setup();
  const pending = h.api.apply(h.next);
  h.images[0].load();
  assert.equal(await pending, true);
});
