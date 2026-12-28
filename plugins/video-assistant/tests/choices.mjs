// Exercise the restore code from both pages without a server or a browser.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { setImmediate } from 'node:timers/promises';

for (const file of ['analyze-video/assets/choose-takes.html', 'find-video-audio/assets/choose-sounds.html']) {
  const page = fs.readFileSync(new URL('../skills/' + file, import.meta.url), 'utf8');
  const restore = page.slice(page.indexOf('  function restoreChoices()'), page.indexOf('  if (live) {\n    restoreChoices();'));
  const retry = page.slice(page.indexOf('  function retryFailed()'), page.indexOf('  bannerRetry.addEventListener'));
  let attempts = 0;
  const inputs = {1: {}, 2: {}};
  const context = vm.createContext({
    fetch: async () => ++attempts === 1 ? {ok:false, status:500} : {ok:true, json:()=>({1:'old', 2:'old'})},
    inputFor: clip => inputs[clip], document:{querySelector: query => inputs[query.match(/c(\d)/)[1]]},
    CSS:{escape:String}, AbortSignal, REPLY_LIMIT:5000, failed:new Map(), inflight:new Set(), touched:new Set(), restoreFailed:false,
    setGlobalStatus(){}, setSectionStatus(){}, upd(){}, shown(){}, fill(){}, L:{}
  });
  vm.runInContext(restore + retry + 'restoreChoices()', context);
  await setImmediate();
  assert.equal(context.restoreFailed, true);
  vm.runInContext('retryFailed()', context);
  context.touched.add('1');
  await setImmediate();
  assert.equal(attempts, 2);
  assert.equal(inputs[1].checked, undefined);
  assert.equal(inputs[2].checked, true);
  assert.equal(context.restoreFailed, false);
}

// Retrying a failed hook read must not undo a pick made while the retry is in flight.
{
  const page = fs.readFileSync(new URL('../skills/write-short-video-script/assets/review-script.html', import.meta.url), 'utf8');
  const restore = page.slice(page.indexOf('  function restoreHook()'), page.indexOf('  if (live) {\n    restoreHook();'));
  const retry = page.slice(page.indexOf('  let restoreFailed'), page.indexOf('  bannerRetry.addEventListener'));
  const pick = page.slice(page.indexOf('  function selectHook('), page.indexOf('  document.getElementById("hooks-grid").addEventListener("click"'));
  let attempts = 0;
  const context = vm.createContext({
    fetch: async () => ++attempts === 1 ? {ok:false, status:500} : {ok:true, json:()=>({hook:'old'})},
    hookById:new Map([['old', {}]]), selectedId:'initial', roundOf:()=>1,
    AbortSignal, REPLY_LIMIT:5000, setStatus(){}, renderHero(){}, renderHooksList(){}, renderScript(){}, t(){}, saveHook(){}
  });
  vm.runInContext(retry + restore + pick + 'restoreHook()', context);
  await setImmediate();
  vm.runInContext('retrySave(); selectHook("new")', context);
  await setImmediate();
  assert.equal(attempts, 2);
  assert.equal(context.selectedId, 'new');
}
