#!/usr/bin/env node
// buffer: thin CLI over Buffer's official GraphQL API (https://api.buffer.com).
// No dependencies. The API key comes from the BUFFER_API_KEY environment variable and is never printed.
//
// Reads are free. Every write without --yes only shows the plan; --check really validates
// on the server by creating a draft that is deleted on the spot; --yes executes.
//
// Environment:
//   BUFFER_API_KEY            Buffer personal API key (required for any API call).
//   Local files go to one of these stores:
//   BUFFER_R2_BUCKET          R2 bucket. Use curl with CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID,
//   BUFFER_R2_PUBLIC_URL      or wrangler login. Set the public base URL for either method.
//   BUFFER_R2_PREFIX          optional key prefix inside the bucket (default: buffer/).
//   BLOB_READ_WRITE_TOKEN     Vercel Blob read/write token, used with the `vercel` CLI.
//   (none of them)            Buffer itself: up to 100 MB per file, with the same BUFFER_API_KEY, which needs the
//                             assets:write permission.
//   BUFFER_MEDIA              optional: r2, vercel or buffer forces a store; by default R2 when the two R2 variables are
//                             set and credentials or wrangler are available, then Vercel Blob when its token is set,
//                             otherwise Buffer.
//   BUFFER_TIMEZONE           IANA zone of "YYYY-MM-DD HH:MM" times when --tz is not given. Scheduling with
//                             --at needs one of the two; reads fall back to the machine's zone for display.
//   BUFFER_SECONDARY_TIMEZONE optional second IANA zone shown next to the local time in plans.
//   BUFFER_QUEUE_LIMIT        optional: scheduled posts per channel the account's Buffer plan allows. With it, a full
//                             queue is a problem that stops the plan; without it, the queue is only counted.
//   BUFFER_YOUTUBE_CATEGORY   optional: YouTube category id used when --category is not given (no built-in default).
//                             These four win over schedule.timeZone, secondaryTimeZone, queueLimit and
//                             youtubeCategory in video-assistant.json.
//   BUFFER_STATE_DIR          folder of the uploaded-media registry (default: <workspace>/.buffer-state).
//   WORKSPACE_ROOT            the user's workspace (default: the nearest folder with video-assistant.json up to the
//                             repository root, otherwise the current directory).
//   BUFFER_API_URL            API endpoint override (default: https://api.buffer.com).
//   BUFFER_UPLOADS_URL        upload service override (default: https://uploads.buffer.com).
//   BUFFER_ORGANIZATION       optional: id or name of the Buffer organization to work on (default: the account's first).
//
// Exit codes: 0 ok · 1 API error · 2 local validation · 3 missing or invalid key · 4 rate limit.
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

if (process.env.HTTPS_PROXY || process.env.https_proxy) http.setGlobalProxyFromEnv?.();

function workspaceRoot() {
  if (process.env.WORKSPACE_ROOT) return path.resolve(process.env.WORKSPACE_ROOT);
  const here = path.resolve(process.cwd());
  for (let dir = here; ; dir = path.dirname(dir)) {
    if (fs.existsSync(path.join(dir, 'video-assistant.json'))) return dir;
    if (fs.existsSync(path.join(dir, '.git')) || path.dirname(dir) === dir) return here;
  }
}
export const WORKSPACE = workspaceRoot();
export const configFile = path.join(WORKSPACE, 'video-assistant.json');
export const config = fs.existsSync(configFile) ? JSON.parse(fs.readFileSync(configFile, 'utf8')) : {};
const REGISTRY = process.env.BUFFER_STATE_DIR
  ? path.resolve(WORKSPACE, process.env.BUFFER_STATE_DIR, 'media.json')
  : path.resolve(WORKSPACE, config.paths?.bufferRegistry || '.buffer-state/media.json');
const STATE_DIR = path.dirname(REGISTRY);
const ENDPOINT = process.env.BUFFER_API_URL || 'https://api.buffer.com';
const UPLOADS = (process.env.BUFFER_UPLOADS_URL || 'https://uploads.buffer.com').replace(/\/+$/, '');
// Scheduled posts per channel allowed by the account's plan; null when the user has not declared it.
const QUEUE_LIMIT = (() => {
  const v = String(process.env.BUFFER_QUEUE_LIMIT || (config.schedule?.queueLimit ?? '')).trim(); if (!v) return null;
  if (!/^[1-9]\d*$/.test(v)) { console.error('buffer: the queue limit (BUFFER_QUEUE_LIMIT or schedule.queueLimit) must be a positive integer'); process.exit(2); }
  return Number(v);
})();
const queueCount = (n) => QUEUE_LIMIT ? `${n}/${QUEUE_LIMIT}` : String(n);
// Buffer's text limits, in UTF-16 units (developers.buffer.com/guides/character-limits.html, read on 2026-11-20).
const TEXT_LIMITS = { instagram: 2196, tiktok: 2200, youtube: 5000, linkedin: 3000, threads: 500, twitter: 280, bluesky: 300 };

class CliError extends Error { constructor(msg, code = 1) { super(msg); this.code = code; } }
const fail = (m, c = 2) => { throw new CliError(m, c); };
const log = (m) => console.error(`buffer: ${m}`);
const out = (o) => console.log(typeof o === 'string' ? o : JSON.stringify(o, null, 2));
const rel = (p) => path.relative(WORKSPACE, p);

// ---------- arguments ----------
// On-off flags: present or absent. A written value is obeyed ("--yes=false" and "--yes false" leave it out) and any
// other one stops the command, because several of these publish or delete.
const SWITCHES = new Set(['yes', 'check', 'now', 'force', 'write', 'draft', 'notify', 'ai', 'no-feed', 'made-for-kids', 'material', 'by-record', 'list', 'help']);
const ON = /^(true|yes|on|1)$/i; const OFF = /^(false|no|off|0)$/i;
export function parseArgs(argv) {
  const pos = []; const flags = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith('--')) { pos.push(a); continue; }
    const eq = a.indexOf('='); const k = eq > 0 ? a.slice(2, eq) : a.slice(2); let v = eq > 0 ? a.slice(eq + 1) : undefined; const next = argv[i + 1];
    if (SWITCHES.has(k)) {
      if (v === undefined && (ON.test(next) || OFF.test(next))) v = argv[++i];
      if (v === undefined || ON.test(v)) flags[k] = true;
      else if (OFF.test(v)) delete flags[k];
      else fail(`--${k} takes no value, or true or false; not "${v}"`);
    } else if (v !== undefined) flags[k] = v;
    else if (next !== undefined && !next.startsWith('--')) flags[k] = argv[++i];
    else flags[k] = true;
  }
  return { pos, flags };
}
// An option the command does not take stops it: ignored, "--dry-run --yes" would publish or delete.
export function checkOptions(command, flags, options) {
  const takes = options.split(' ').filter(Boolean).map(k => `--${k}`);
  const unknown = Object.keys(flags).map(k => `--${k}`).filter(k => !takes.includes(k));
  if (unknown.length) fail(`unknown option ${unknown.join(', ')} in ${command}: it takes ${takes.join(', ') || 'none'}`);
}

// ---------- credentials ----------
function apiKey() {
  const k = (process.env.BUFFER_API_KEY || '').trim();
  if (!k) fail('missing environment variable BUFFER_API_KEY; create a key at https://publish.buffer.com/settings/api and export it (see Prerequisites in SKILL.md)', 3);
  return k;
}
const SECRETS = ['BUFFER_API_KEY', 'BLOB_READ_WRITE_TOKEN', 'CLOUDFLARE_API_TOKEN'];
const redact = (s) => { let r = String(s); for (const name of SECRETS) { const v = (process.env[name] || '').trim(); if (v) r = r.split(v).join(`[${name}]`); } return r; };

// ---------- time zones ----------
// Zone used to read and write "YYYY-MM-DD HH:MM" times. Scheduling requires an explicit one (--tz, BUFFER_TIMEZONE
// or schedule.timeZone).
export function configuredTz(flags = {}) { return (flags.tz && flags.tz !== true ? String(flags.tz) : '') || process.env.BUFFER_TIMEZONE || config.schedule?.timeZone || null; }
export function requireTz(flags = {}) { return configuredTz(flags) || fail('no time zone for "YYYY-MM-DD HH:MM": pass --tz <IANA zone>, or set schedule.timeZone in video-assistant.json or BUFFER_TIMEZONE (for example America/New_York)'); }
// For display only: configured zone, else the machine's zone.
export function displayTz(flags = {}) { return configuredTz(flags) || Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'; }
const SECONDARY_TZ = process.env.BUFFER_SECONDARY_TIMEZONE || config.schedule?.secondaryTimeZone || null;

// ---------- GraphQL ----------
let lastRate = null;
function parseRate(h) {
  // One policy per window: its name in quotes, r = requests remaining, t = seconds until the window resets
  // (developers.buffer.com/guides/api-limits.html). Illustrative example with invented values:
  //   "100-in-15min"; r=42; t=300, "400-in-24h"; r=250; t=40000, "2000-in-30d"; r=1500; t=1000000
  if (!h) return null; const o = {};
  for (const m of h.matchAll(/"([^"]+)";\s*r=(\d+);\s*t=(\d+)/g)) o[m[1]] = { remaining: Number(m[2]), resetSeconds: Number(m[3]) };
  return o;
}
export async function gql(query, variables = {}) {
  const key = apiKey(); let r;
  try { r = await fetch(ENDPOINT, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${key}` }, body: JSON.stringify({ query, variables }) }); }
  catch (e) { throw new CliError(`no connection to ${ENDPOINT}: ${e.message}`, 1); }
  lastRate = parseRate(r.headers.get('ratelimit'));
  if (r.status === 401 || r.status === 403) throw new CliError('Buffer rejected the key (401/403): create another at https://publish.buffer.com/settings/api and update BUFFER_API_KEY', 3);
  if (r.status === 429) throw new CliError(`Buffer rate limit: wait ${r.headers.get('retry-after') || '?'} s before retrying (do not retry in a loop)`, 4);
  const text = await r.text(); let j;
  try { j = JSON.parse(text); } catch { throw new CliError(`non-JSON response (${r.status}): ${redact(text).slice(0, 300)}`, 1); }
  if (j.errors?.length) {
    const msg = j.errors.map(e => e.message + (e.extensions?.code ? ` [${e.extensions.code}]` : '')).join(' · ');
    if (j.errors.some(e => /RATE_LIMIT/.test(e.extensions?.code || ''))) throw new CliError(`Buffer rate limit: ${msg}`, 4);
    if (j.errors.some(e => /UNAUTH/i.test(e.extensions?.code || ''))) throw new CliError(`invalid key: ${msg}`, 3);
    throw new CliError(`API error${r.ok ? '' : ` (HTTP ${r.status})`}: ${redact(msg).slice(0, 600)}`, 1);
  }
  const low = lastRate && Object.entries(lastRate).find(([, v]) => v.remaining < 15);
  if (low) log(`warning: ${low[1].remaining} requests left in the ${low[0]} window (resets in ${Math.ceil(low[1].resetSeconds / 60)} min)`);
  return j.data;
}
// Mutations return unions: success or an error type with `message`.
const ERR_FRAGMENT = '... on MutationError { message } __typename';
function unwrap(payload, okType) {
  if (!payload) throw new CliError('empty mutation response', 1);
  if (payload.__typename !== okType) throw new CliError(`${payload.__typename}: ${payload.message || 'no message'}`, payload.__typename === 'InvalidInputError' ? 2 : 1);
  return payload;
}

// ---------- organization and channels ----------
let cache = {};
export async function account() { return cache.account ||= (await gql('query{account{id timezone organizations{id name channelCount}}}')).account; }
// The organization every command works on: BUFFER_ORGANIZATION (id or name) or the account's first one.
export async function organization() {
  const a = await account(); const list = a.organizations || [];
  if (!list.length) fail('the account has no organizations', 1);
  const want = (process.env.BUFFER_ORGANIZATION || '').trim(); if (!want) return list[0];
  const hits = list.filter(o => o.id === want || (o.name || '').toLowerCase() === want.toLowerCase());
  if (hits.length !== 1) fail(`BUFFER_ORGANIZATION "${want}" matches ${hits.length} organizations; the account has: ${list.map(o => `${o.name} (${o.id})`).join(', ')}`);
  return hits[0];
}
export async function orgId() { return (await organization()).id; }
const CHANNEL_FIELDS = 'id name service type descriptor externalLink isDisconnected isLocked isQueuePaused hasActiveMemberDevice timezone postingSchedule{day paused times}';
export async function channels() { return cache.channels ||= (await gql(`query($o:OrganizationId!){channels(input:{organizationId:$o}){${CHANNEL_FIELDS}}}`, { o: await orgId() })).channels; }
// Accepts id, service (instagram) or channel name.
export async function resolveChannel(ref) {
  if (!ref) fail('missing --channel (id, service such as instagram|tiktok|youtube, or name)');
  const list = await channels(); const r = String(ref).toLowerCase();
  const hits = list.filter(c => c.id === ref || c.service.toLowerCase() === r || c.name.toLowerCase() === r);
  if (hits.length === 1) return hits[0];
  if (hits.length > 1) fail(`"${ref}" matches several channels: ${hits.map(c => `${c.service}/${c.name} (${c.id})`).join(', ')}; use the id`);
  fail(`no channel "${ref}"; channels: ${list.map(c => `${c.service}/${c.name} (${c.id})`).join(', ')}`);
}

// ---------- dates and time zones ----------
function tzOffsetMs(date, tz) {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' }).formatToParts(date).filter(x => x.type !== 'literal').map(x => [x.type, Number(x.value)]));
  return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second) - date.getTime();
}
// "2026-11-10 19:00" in time zone tz → Date (UTC). Also accepts ISO with an explicit zone. A date that does not exist
// is refused, and so is an hour the clock change skips or repeats, unless `exact` is false (the edge of a range).
export function wallToUtc(str, tz, exact = true) {
  const s = String(str).trim(); const date = /^(\d{4})-(\d{2})-(\d{2})(?=[ T])/.exec(s);
  if (date && new Date(Date.UTC(date[1], date[2] - 1, date[3])).toISOString().slice(0, 10) !== date[0]) fail(`"${s}" is not a real date`);
  if (/[zZ]$|[+-]\d\d:?\d\d$/.test(s)) { const d = new Date(s); if (isNaN(d)) fail(`invalid date: ${s}`); return d; }
  const m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{1,2}):(\d{2})$/.exec(s);
  if (!m) fail(`date "${s}" is not in the YYYY-MM-DD HH:MM format`);
  if (!tz) fail(`no time zone to read "${s}": pass --tz or set schedule.timeZone or BUFFER_TIMEZONE`);
  try { new Intl.DateTimeFormat('en-US', { timeZone: tz }); } catch { fail(`unknown time zone: ${tz}`); }
  if (m[4] > 23 || m[5] > 59) fail(`"${s}" is not a real time`);
  const wall = Date.UTC(m[1], m[2] - 1, m[3], m[4], m[5]);
  // The instants that hour can be, with the offsets of the day before and the day after: they differ around a clock change.
  const possible = [...new Set([-864e5, 864e5].map(shift => wall - tzOffsetMs(new Date(wall + shift), tz)))].sort((a, b) => a - b);
  const instants = possible.filter(t => t + tzOffsetMs(new Date(t), tz) === wall);
  if (exact && !instants.length) fail(`"${s}" does not exist in ${tz}: the clock skips that hour that day. Choose another time`);
  if (exact && instants.length > 1) fail(`"${s}" happens twice in ${tz}: the clock goes back that day. Give it in UTC: ${instants.map(t => fmtLocal(t, 'UTC')).join(' or ')}`);
  return new Date(instants[0] ?? possible.at(-1));
}
export function fmtLocal(date, tz = displayTz()) {
  if (!date) return null; const d = new Date(date);
  return new Intl.DateTimeFormat('sv-SE', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(d).replace(',', '');
}
const utf16 = (s) => String(s || '').length;
const igLength = (s) => utf16(s) + (String(s || '').match(/\n/g) || []).length; // on Instagram each line break counts 2

// ---------- media: Cloudflare R2 or Vercel Blob ----------
// Buffer downloads local media through a public URL.
const slash = (s) => (s && !s.endsWith('/') ? `${s}/` : s);
const R2 = {
  bucket: (process.env.BUFFER_R2_BUCKET || '').trim(),
  publicUrl: slash((process.env.BUFFER_R2_PUBLIC_URL || '').trim()),
  prefix: slash((process.env.BUFFER_R2_PREFIX ?? 'buffer/').trim().replace(/^\/+/, '')),
};
// R2 serves the content type recorded at upload; without it a file goes out as application/octet-stream.
const MIME = { '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.gif': 'image/gif', '.mp4': 'video/mp4', '.m4v': 'video/x-m4v', '.mov': 'video/quicktime' };
const r2Account = process.env.CLOUDFLARE_ACCOUNT_ID?.trim();
const r2Token = process.env.CLOUDFLARE_API_TOKEN?.trim();
const useApi = r2Account && r2Token;

function r2Api(method, bucket, key, file) {
  if (!/^[\w.-]+$/.test(r2Token)) throw new CliError('Invalid Cloudflare token format', 1);
  const object = key.split('/').map(encodeURIComponent).join('/');
  const url = `https://api.cloudflare.com/client/v4/accounts/${encodeURIComponent(r2Account)}/r2/buckets/${encodeURIComponent(bucket)}/objects/${object}`;
  const args = ['-q', '-sS', '-K', '-', '-X', method, '-H', 'Expect:', '-o', '/dev/null', '-w', '%{http_code}'];
  if (file) args.push('-H', `Content-Type: ${MIME[path.extname(file).toLowerCase()] || 'application/octet-stream'}`, '--upload-file', path.resolve(file));
  const r = spawnSync('curl', [...args, url], { input: `header = "Authorization: Bearer ${r2Token}"\n`, encoding: 'utf8' });
  if (r.status !== 0 || !(/^2\d\d$/.test(r.stdout) || (method === 'DELETE' && r.stdout === '404')))
    throw new CliError(`R2 ${method} of ${bucket}/${key} failed (HTTP ${r.stdout || 'unavailable'})${/^40[13]$/.test(r.stdout) ? ': the token in CLOUDFLARE_API_TOKEN may not write there. Use the one with R2 edit permission on that bucket, and check that no proxy on the way refuses it' : ''}`, 1);
}

function checkPublic(url, size) {
  const r = spawnSync('curl', ['-q', '-sSI', '--max-time', '30', '-o', '/dev/null', '-w', '%{http_code}:%header{content-length}', '--', url], { encoding: 'utf8' });
  if (r.status !== 0 || r.stdout !== `200:${size}`) throw new CliError(`Public URL ${url} failed verification (expected HTTP 200 and ${size} bytes)`, 1);
}

const hasWrangler = () => !spawnSync('wrangler', ['--version'], { encoding: 'utf8' }).error;
function mediaStore() {
  const forced = (process.env.BUFFER_MEDIA || '').trim().toLowerCase();
  if (forced && !['r2', 'vercel', 'buffer'].includes(forced)) fail(`BUFFER_MEDIA must be r2, vercel or buffer, not "${forced}"`);
  const store = forced || (R2.bucket && R2.publicUrl && (useApi || hasWrangler()) ? 'r2' : (process.env.BLOB_READ_WRITE_TOKEN || '').trim() ? 'vercel' : 'buffer');
  if (store === 'r2' && !(R2.bucket && R2.publicUrl)) fail('uploading to R2 needs BUFFER_R2_BUCKET and BUFFER_R2_PUBLIC_URL (see Prerequisites in SKILL.md)');
  return store;
}
function wrangler(args) {
  const r = spawnSync('wrangler', args, { encoding: 'utf8', maxBuffer: 16e6 });
  if (r.error) fail(`wrangler not found: ${r.error.message}`, 1);
  return r;
}
function blobToken() {
  const t = (process.env.BLOB_READ_WRITE_TOKEN || '').trim();
  if (!t) fail('Vercel Blob needs BLOB_READ_WRITE_TOKEN and the vercel CLI. Without a store of your own, BUFFER_MEDIA=buffer uploads to Buffer itself; --url with an already public URL skips uploads', 2);
  return t;
}
function vercel(args) {
  const r = spawnSync('vercel', args, { encoding: 'utf8', env: { ...process.env, BLOB_READ_WRITE_TOKEN: blobToken() }, maxBuffer: 16e6 });
  if (r.error) fail(`vercel CLI not found: ${r.error.message}`, 1);
  return r;
}
// Size and modification time identify a local file: the same unchanged file is uploaded once and its URL reused by
// every post (one video for Instagram, TikTok and YouTube, or a --check followed by the real run).
const fileSig = (file) => { const st = fs.statSync(file); return `${st.size}:${Math.round(st.mtimeMs)}`; };
export const blobPosts = (b) => b.postIds || (b.postId ? [b.postId] : []);
function knownUpload(file) {
  const relFile = rel(path.resolve(file)); const sig = fileSig(file);
  return registry().blobs.find(b => b.file === relFile && b.sig === sig && !(b.store === 'buffer' && expired(b)))?.url;
}
const record = (entry, file) => registry((reg) => { reg.blobs.push({ ...entry, file: rel(path.resolve(file)), sig: fileSig(file), uploadedAt: new Date().toISOString(), postIds: [] }); });

// Direct upload to Buffer, the file whole in one request (developers.buffer.com/guides/hosting-media.md, read on
// 2026-12-23). A post attaches it by its asset id, so its registry `url` is "buffer:<id>" and not a public address.
const DIRECT_LIMIT = 100 * 2 ** 20;
const DIRECT = { ...Object.fromEntries(['jpg', 'jpeg', 'png', 'webp'].map(e => [`.${e}`, 40 * 2 ** 20])), '.gif': 15 * 2 ** 20, ...Object.fromEntries(['mp4', 'mov', 'm4v'].map(e => [`.${e}`, DIRECT_LIMIT])) };
// Buffer deletes an upload that no post, draft or idea uses after 7 days; a day before, it is uploaded again.
const expired = (b) => !blobPosts(b).length && Date.now() - new Date(b.uploadedAt) > 6 * 864e5;
const assetRef = (url) => url.startsWith('buffer:') ? { id: url.slice('buffer:'.length) } : { url };
function directProblem(file) {
  const limit = DIRECT[path.extname(file).toLowerCase()]; const { size } = fs.statSync(file);
  if (!limit) return `${rel(file)}: Buffer's direct upload does not take that format (${Object.keys(DIRECT).join(', ')})`;
  if (size > limit) return `${rel(file)} is ${(size / 2 ** 20).toFixed(1)} MB and Buffer's direct upload takes up to ${limit / 2 ** 20} MB: export it smaller, or set a media store (R2 or Vercel Blob)`;
  return size ? null : `${rel(file)} is empty`;
}
async function bufferPut(file) {
  const problem = directProblem(file); if (problem) fail(problem);
  const key = apiKey(); const body = fs.readFileSync(file); const b64 = (s) => Buffer.from(s).toString('base64');
  const metadata = `filename ${b64(path.basename(file))},organizationId ${b64(await orgId())}`;
  let r; let text;
  try {
    r = await fetch(`${UPLOADS}/uploads`, { method: 'POST', body, headers: { Authorization: `Bearer ${key}`, 'Tus-Resumable': '1.0.0', 'Content-Type': 'application/offset+octet-stream', 'Upload-Length': String(body.length), 'Upload-Metadata': metadata } });
    text = await r.text();
  } catch (e) { throw new CliError(`no connection to ${UPLOADS}: ${e.message}`, 1); }
  const said = redact(text).slice(0, 300); let asset = null;
  try { asset = JSON.parse(text); } catch { /* the status explains it */ }
  if (r.status === 403 && asset?.error === 'insufficient_scope') throw new CliError('the key cannot upload: it lacks the assets:write permission, which is chosen when a key is created. Create another with it at https://publish.buffer.com/settings/api and update BUFFER_API_KEY, or set a media store (R2 or Vercel Blob)', 3);
  if (r.status === 401 || r.status === 403) throw new CliError(`Buffer rejected the upload (${r.status}): ${said}`, 3);
  if (r.status === 429) throw new CliError(`Buffer upload limit: wait ${r.headers.get('retry-after') || '?'} s before retrying (do not retry in a loop)`, 4);
  if (r.status !== 201) throw new CliError(`Buffer did not take ${rel(file)} (${r.status}): ${said}`, 1);
  if (!asset?.id || asset.status !== 'ready' || (asset.size !== undefined && asset.size !== body.length)) throw new CliError(`Buffer's answer to the upload of ${rel(file)} does not confirm the whole file: ${said}`, 1);
  const url = `buffer:${asset.id}`;
  record({ url, store: 'buffer' }, file);
  return url;
}
// Uploads a local file to the configured store, or finds it already there, and returns its registry URL.
const upload = async (file) => knownUpload(file) || (mediaStore() === 'buffer' ? bufferPut(file) : blobPut(file));
export function blobPut(file) {
  const known = knownUpload(file);
  if (known) return known;
  const ext = path.extname(file).toLowerCase();
  const base = path.basename(file, ext).toLowerCase().replace(/[^a-z0-9-]+/g, '-').slice(0, 40);
  const name = `buffer-${base}-${Date.now().toString(36)}${ext}`;
  let entry;
  if (mediaStore() === 'r2') {
    const key = R2.prefix + name;
    if (useApi) r2Api('PUT', R2.bucket, key, file);
    else {
      const r = wrangler(['r2', 'object', 'put', `${R2.bucket}/${key}`, '--file', path.resolve(file), '--content-type', MIME[ext] || 'application/octet-stream', '--remote']);
      if (r.status !== 0) throw new CliError(`wrangler r2 object put failed: ${redact(String(r.stderr || r.stdout)).slice(0, 300)}`, 1);
    }
    entry = { url: R2.publicUrl + key, store: 'r2', bucket: R2.bucket, key };
  } else {
    blobToken();
    const tmp = path.join(os.tmpdir(), name); fs.copyFileSync(file, tmp);
    const r = vercel(['blob', 'put', tmp, '--access', 'public']); fs.rmSync(tmp, { force: true });
    const m = /(https:\/\/[^\s]+\.blob\.vercel-storage\.com\/[^\s]+)/.exec((r.stdout || '') + (r.stderr || ''));
    if (r.status !== 0 || !m) throw new CliError(`vercel blob put failed: ${redact(String(r.stderr || r.stdout)).slice(0, 300)}`, 1);
    entry = { url: m[1], store: 'vercel' };
  }
  try { checkPublic(entry.url, fs.statSync(file).size); }
  catch (error) {
    try { blobDel(entry.url); }
    catch (cleanup) { throw new CliError(`${error.message}. Cleanup failed: ${cleanup.message}`, 1); }
    throw error;
  }
  record(entry, file);
  return entry.url;
}
// Deletes a file from the store it was uploaded to (recorded in the registry; for an unknown URL, the configured R2
// public URL decides) and drops it from the registry. Buffer has no way to delete an upload: it does it by itself.
export function blobDel(url) {
  const b = registry().blobs.find(x => x.url === url) || {};
  const r2 = b.store === 'r2' ? { bucket: b.bucket, key: b.key } : !b.store && R2.publicUrl && url.startsWith(R2.publicUrl) ? { bucket: R2.bucket, key: url.slice(R2.publicUrl.length) } : null;
  if (r2) {
    if (useApi) r2Api('DELETE', r2.bucket, r2.key);
    else {
      const r = wrangler(['r2', 'object', 'delete', `${r2.bucket}/${r2.key}`, '--remote']);
      if (r.status !== 0 && !/not found|does not exist/i.test((r.stderr || '') + (r.stdout || ''))) throw new CliError(`wrangler r2 object delete failed: ${redact(String(r.stderr || r.stdout)).slice(0, 200)}`, 1);
    }
  } else if (!url.startsWith('buffer:')) {
    const r = vercel(['blob', 'del', url]);
    if (r.status !== 0 && !/not found/i.test(r.stderr || '')) throw new CliError(`vercel blob del failed: ${redact(String(r.stderr)).slice(0, 200)}`, 1);
  }
  registry((reg) => { reg.blobs = reg.blobs.filter(x => x.url !== url); });
}
// Registry of uploaded media and the posts that use each file. Lives in BUFFER_STATE_DIR (keep it out of git).
function registry(mutator) {
  const reg = fs.existsSync(REGISTRY) ? JSON.parse(fs.readFileSync(REGISTRY, 'utf8')) : { blobs: [] };
  for (const b of reg.blobs) if (!b.postIds) { b.postIds = b.postId ? [b.postId] : []; delete b.postId; }
  if (mutator) { mutator(reg); fs.mkdirSync(STATE_DIR, { recursive: true }); fs.writeFileSync(REGISTRY, JSON.stringify(reg, null, 2) + '\n'); }
  return reg;
}
const linkBlob = (url, postId) => registry((reg) => { const b = reg.blobs.find(x => x.url === url); if (b && !b.postIds.includes(postId)) b.postIds.push(postId); });
// Unlinks a deleted post and deletes the files it was the last user of; a file shared with other posts stays.
function unlinkPost(id) {
  const gone = registry().blobs.filter(b => blobPosts(b).includes(id) && blobPosts(b).length === 1).map(b => b.url);
  registry((reg) => { for (const b of reg.blobs) b.postIds = b.postIds.filter(x => x !== id); });
  for (const u of gone) blobDel(u);
}

function ffprobe(file) {
  const r = spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate', '-of', 'json', file], { encoding: 'utf8' });
  if (r.status !== 0) return null;
  const j = JSON.parse(r.stdout); const v = j.streams.find(s => s.codec_type === 'video');
  return { durationS: Number(j.format.duration), sizeMB: Number(j.format.size) / 1e6, codec: v?.codec_name, width: v?.width, height: v?.height, fps: v?.r_frame_rate, hasAudio: j.streams.some(s => s.codec_type === 'audio') };
}

// ---------- build and validate a post ----------
const VIDEO_EXT = ['.mp4', '.mov', '.m4v']; const IMAGE_EXT = ['.jpg', '.jpeg', '.png', '.webp', '.gif'];
export async function buildPost(flags) {
  const ch = await resolveChannel(flags.channel); const svc = ch.service;
  const problems = []; const warnings = [];
  if (ch.isDisconnected) problems.push('the channel is disconnected in Buffer: reconnect it in the app');
  if (ch.isLocked) problems.push("the channel is locked in Buffer (the account has more channels than its plan allows)");
  if (ch.isQueuePaused) warnings.push('the channel queue is paused: scheduled posts will not go out until it is resumed');

  // Text
  let text = flags['text-file'] ? fs.readFileSync(path.resolve(String(flags['text-file'])), 'utf8').replace(/\n$/, '') : (flags.text === true ? '' : flags.text ?? '');
  const limit = TEXT_LIMITS[svc]; const len = svc === 'instagram' ? igLength(text) : utf16(text);
  if (limit && len > limit) problems.push(`text of ${len} UTF-16 units for ${svc}; the maximum is ${limit}${svc === 'instagram' ? ' (each line break counts 2)' : ''}`);
  if (svc === 'instagram' && (text.match(/(^|\s)#[\p{L}\p{N}_]+/gu) || []).length > 5) warnings.push('more than 5 hashtags: Instagram limits posts to 5');
  if (svc === 'tiktok' && (text.match(/(^|\s)#[\p{L}\p{N}_]+/gu) || []).length > 5) warnings.push('more than 5 hashtags: Buffer limits TikTok to 5');
  if (svc === 'youtube' && /[<>]/.test(text)) problems.push('the YouTube description cannot contain < or >');

  // Media
  const files = flags.files ? String(flags.files).split(',').map(s => path.resolve(s.trim())) : flags.file ? [path.resolve(String(flags.file))] : [];
  const urls = flags.url ? String(flags.url).split(',').map(s => s.trim()) : [];
  for (const f of files) if (!fs.existsSync(f)) problems.push(`${f} does not exist`);
  const uploads = files.filter(f => fs.existsSync(f) && !knownUpload(f));
  if (uploads.length && mediaStore() === 'buffer') problems.push(...uploads.map(directProblem).filter(Boolean));
  const media = [...files.map(f => ({ file: f, ext: path.extname(f).toLowerCase() })), ...urls.map(u => ({ url: u, ext: path.extname(new URL(u).pathname).toLowerCase() }))];
  const isVideo = (m) => VIDEO_EXT.includes(m.ext);
  const probes = media.filter(m => m.file && isVideo(m)).map(m => ({ file: rel(m.file), ...ffprobe(m.file) }));
  const thumbOffset = flags['thumb-offset'] !== undefined ? Number(flags['thumb-offset']) : (media.some(isVideo) ? 0 : undefined);

  const images = media.filter(m => !isVideo(m)).length; const altTexts = altTextsOf(flags, images, problems);
  if (images && !altTexts) warnings.push('the images go without alternative text (--alt-text or --alt-text-file)');

  // Type per channel
  let type = flags.type;
  if (svc === 'instagram') {
    if (!type) type = media.length > 1 ? 'post' : media.some(isVideo) ? 'reel' : 'post';
    if (!['post', 'reel', 'story'].includes(type)) problems.push(`--type ${type} is not valid on Instagram (post|reel|story)`);
    if (!media.length) problems.push('Instagram needs an image or a video');
    if (media.length > 20) problems.push('a carousel accepts up to 20 items');
    if (type === 'reel') for (const p of probes) { if (p.durationS < 5 || p.durationS > 900) problems.push(`Reel of ${p.durationS?.toFixed(1)} s outside 5 s to 15 min`); if (p.sizeMB > 300) problems.push(`video of ${p.sizeMB.toFixed(0)} MB; Buffer accepts 300 MB for Reels`); }
  }
  if (svc === 'youtube') {
    if (!flags.title) problems.push('YouTube needs --title (100 characters at most, no < or >)');
    else if (utf16(flags.title) > 100 || /[<>]/.test(flags.title)) problems.push('the YouTube title exceeds 100 characters or contains < or >');
    if (!media.some(isVideo)) problems.push('YouTube (Shorts) needs a video');
    for (const p of probes) if (p.durationS > 180) problems.push(`Short of ${p.durationS.toFixed(0)} s; automatic publishing accepts up to 3 min`);
  }
  if (svc === 'tiktok') {
    if (!media.length) problems.push('TikTok needs a video or photos');
    for (const p of probes) if (p.durationS < 3 || p.durationS > 600) problems.push(`video of ${p.durationS?.toFixed(1)} s outside 3 s to 10 min`);
  }
  for (const p of probes) if (p.width && p.height && Math.abs(p.width / p.height - 9 / 16) > 0.02 && svc !== 'youtube') warnings.push(`${p.file} is ${p.width}×${p.height}, not 9:16`);

  // Scheduling
  const modeMap = { queue: 'addToQueue', next: 'shareNext', now: 'shareNow', at: 'customScheduled' };
  const mode = flags.at ? 'customScheduled' : modeMap[flags.mode || 'queue'] || flags.mode;
  if (!Object.values(modeMap).includes(mode)) problems.push(`--mode ${flags.mode} does not exist (queue|next|now|at)`);
  let dueAt = null; let tz = configuredTz(flags);
  if (mode === 'customScheduled') {
    if (!flags.at) problems.push('--mode at requires --at "YYYY-MM-DD HH:MM"');
    else { tz = requireTz(flags); dueAt = wallToUtc(flags.at, tz); if (dueAt.getTime() < Date.now() + 5 * 60e3) problems.push(`the time ${flags.at} (${tz}) has passed or is less than 5 minutes away`); }
  }
  if (!tz) tz = displayTz(flags);
  if (mode === 'shareNow') warnings.push('--mode now publishes immediately when run with --yes');
  const schedulingType = flags.notify ? 'notification' : 'automatic';
  if (schedulingType === 'notification' && !ch.hasActiveMemberDevice) problems.push('notification publishing without any phone with the Buffer app and notifications: the post would not go out');

  // Queue and daily limits
  let queue = null; let daily = null;
  if (!flags.draft) {
    const sched = await listPosts({ channelIds: [ch.id], status: ['scheduled'] }, 100);
    queue = { scheduled: sched.length, limit: QUEUE_LIMIT };
    if (QUEUE_LIMIT && sched.length >= QUEUE_LIMIT && mode !== 'shareNow') problems.push(`the ${svc} queue is full: ${sched.length} of ${QUEUE_LIMIT} scheduled posts (schedule.queueLimit or BUFFER_QUEUE_LIMIT)`);
    const d = (await gql('query($i:DailyPostingLimitsInput!){dailyPostingLimits(input:$i){limit sent scheduled isAtLimit}}', { i: { channelIds: [ch.id], date: (dueAt || new Date()).toISOString() } })).dailyPostingLimits[0];
    daily = d; if (d?.isAtLimit) problems.push(`${svc} already reached its daily limit (${d.limit}) that day`);
  }

  // Metadata
  const metadata = {};
  const category = String(flags.category && flags.category !== true ? flags.category : process.env.BUFFER_YOUTUBE_CATEGORY || config.schedule?.youtubeCategory || '').trim();
  if (svc === 'instagram') metadata.instagram = { type, shouldShareToFeed: flags['no-feed'] ? false : true, ...(flags['first-comment'] ? { firstComment: String(flags['first-comment']) } : {}), ...(flags.ai ? { isAiGenerated: true } : {}) };
  if (svc === 'youtube') {
    // Buffer documents categoryId as required when creating a YouTube post; there is no built-in default.
    if (!category) problems.push('YouTube needs a category id: pass --category <id> or set schedule.youtubeCategory or BUFFER_YOUTUBE_CATEGORY (for example 22 People & Blogs, 26 Howto & Style, 28 Science & Technology)');
    else if (!/^\d+$/.test(category)) problems.push(`--category "${category}" is not a numeric YouTube category id`);
  }
  if (svc === 'youtube') metadata.youtube = { title: String(flags.title || ''), ...(category ? { categoryId: category } : {}), privacy: flags.privacy || 'public', ...(flags.ai ? { isAiGenerated: true } : {}), ...(flags['made-for-kids'] ? { madeForKids: true } : {}) };
  if (svc === 'tiktok' && (flags.ai || flags.title)) metadata.tiktok = { ...(flags.ai ? { isAiGenerated: true } : {}), ...(flags.title ? { title: String(flags.title) } : {}) };
  if (flags['first-comment'] && svc === 'instagram') warnings.push('the first comment depends on the Buffer plan: Buffer may reject it');

  const input = { channelId: ch.id, mode, schedulingType, text, assets: [], ...(dueAt ? { dueAt: dueAt.toISOString() } : {}), ...(Object.keys(metadata).length ? { metadata } : {}), ...(flags.ai ? { aiAssisted: true } : {}), ...(flags.draft ? { saveToDraft: true } : {}) };
  return { channel: ch, svc, input, media, altTexts, thumbOffset, probes, problems, warnings, queue, daily, tz, dueAt };
}
// The alternative texts given for these images, one each and in their order: --alt-text for a single image, or
// --alt-text-file with a line per image. null when none is given.
function altTextsOf(flags, images, problems) {
  const given = ['alt-text', 'alt-text-file'].filter(k => flags[k] !== undefined); if (!given.length) return null;
  if (given.length > 1) { problems.push('--alt-text and --alt-text-file together: give one of them'); return null; }
  const value = flags[given[0]]; if (value === true) { problems.push(`--${given[0]} needs a value`); return null; }
  const texts = (given[0] === 'alt-text' ? [value] : fs.readFileSync(path.resolve(value), 'utf8').trimEnd().split('\n')).map(plain);
  if (texts.length !== images) problems.push(`${texts.length} alternative text(s) for ${images} image(s): --alt-text-file takes one line per image, in their order`);
  else texts.forEach((s, i) => { if (!s) problems.push(`the alternative text of image ${i + 1} is empty`); });
  return texts;
}
function assetsFor(media, urls, thumbOffset, title, altTexts) {
  const alt = [...(altTexts || [])];
  return media.map((m, i) => VIDEO_EXT.includes(m.ext)
    ? { video: { ...assetRef(urls[i]), metadata: { ...(thumbOffset !== undefined ? { thumbnailOffset: thumbOffset } : {}), ...(title ? { title } : {}) } } }
    : { image: { ...assetRef(urls[i]), ...imageMetadata(alt.shift()) } });
}
// Buffer requires altText in the metadata of an image; without it and without tags, no metadata is sent.
const imageMetadata = (altText, userTags) => altText || userTags?.length ? { metadata: { altText: altText || '', ...(userTags?.length ? { userTags } : {}) } } : {};
// What was sent has to come back from Buffer: an image that lost its alternative text would go out without it.
const ALT_FIELDS = 'assets{__typename ... on ImageAsset{image{altText}}}';
const plain = (s) => String(s || '').replace(/\s+/g, ' ').trim();
function failOnLostAlt(sent, post, id) {
  const wanted = sent.filter(a => a.image).map(a => plain(a.image.metadata?.altText));
  const kept = (post?.assets || []).filter(a => a.__typename === 'ImageAsset').map(a => plain(a.image?.altText));
  const lost = wanted.flatMap((s, i) => s && kept[i] !== s ? [i + 1] : []);
  if (lost.length) fail(`Buffer did not keep the alternative text of image(s) ${lost.join(', ')}${id ? `: send them again with post edit ${id} --alt-text-file <file> --yes` : ''}`, 1);
}
function planSummary(b, flags) {
  return {
    channel: `${b.svc} · ${b.channel.name} (${b.channel.id})`,
    mode: b.input.mode, publishing: b.input.schedulingType,
    time: b.dueAt ? { local: `${fmtLocal(b.dueAt, b.tz)} (${b.tz})`, utc: b.dueAt.toISOString(), ...(SECONDARY_TZ ? { secondary: `${fmtLocal(b.dueAt, SECONDARY_TZ)} (${SECONDARY_TZ})` } : {}) } : null,
    type: b.input.metadata?.instagram?.type || (b.svc === 'youtube' ? 'short' : null),
    media: b.media.map(m => m.file ? rel(m.file) : m.url), video: b.probes,
    ...(b.altTexts ? { alt_texts: b.altTexts } : {}),
    cover: b.thumbOffset !== undefined ? `frame at ${b.thumbOffset} ms` : null,
    title: b.input.metadata?.youtube?.title || b.input.metadata?.tiktok?.title || null,
    ...(b.svc === 'youtube' ? { category: b.input.metadata?.youtube?.categoryId || null, privacy: b.input.metadata?.youtube?.privacy } : {}),
    text: b.input.text, length: b.svc === 'instagram' ? igLength(b.input.text) : utf16(b.input.text),
    queue: b.queue, daily_limit: b.daily, draft: !!flags.draft, ai_generated: !!flags.ai,
    problems: b.problems, warnings: b.warnings,
  };
}
const POST_FIELDS = 'id status channelId channelService text dueAt sentAt createdAt schedulingType shareMode externalLink error{message supportUrl} assets{__typename source thumbnail ... on VideoAsset{video{durationMs width height thumbnailOffset}}}';
// Channel metadata (Instagram type and feed, YouTube title, category and privacy, AI flags): read by `post get` and resent by `post edit`.
const META_FIELDS = `metadata{__typename ... on InstagramPostMetadata{type shouldShareToFeed isAiGenerated firstComment}
    ... on YoutubePostMetadata{title privacy isAiGenerated madeForKids category{categoryId}}
    ... on TiktokPostMetadata{title isAiGenerated}}`;
async function createPost(input) {
  const d = await gql(`mutation($i:CreatePostInput!){createPost(input:$i){... on PostActionSuccess{post{${POST_FIELDS}}} ${ERR_FRAGMENT}}}`, { i: input });
  return unwrap(d.createPost, 'PostActionSuccess').post;
}
export async function deletePost(id) {
  const d = await gql(`mutation($i:DeletePostInput!){deletePost(input:$i){... on DeletePostSuccess{id} ... on VoidMutationError{message} __typename}}`, { i: { id } });
  return unwrap(d.deletePost, 'DeletePostSuccess');
}
export async function getPost(id, extra = '') { return (await gql(`query($i:PostInput!){post(input:$i){${POST_FIELDS} ${extra}}}`, { i: { id } })).post; }
// Only this answer of Buffer means that the post is gone: a failed one can also say "not found", of something else.
export const postGone = (e) => e.message === 'API error: Post not found [NOT_FOUND]';
export async function listPosts(filter = {}, max = 50, fields = POST_FIELDS) {
  const o = await orgId(); const outList = []; let after = null;
  while (outList.length < max) {
    const d = await gql(`query($i:PostsInput!,$a:String,$n:Int){posts(input:$i,first:$n,after:$a){edges{node{${fields}}} pageInfo{hasNextPage endCursor}}}`, { i: { organizationId: o, filter, sort: [{ field: 'dueAt', direction: 'desc' }] }, a: after, n: Math.min(50, max - outList.length) });
    outList.push(...(d.posts.edges || []).map(e => e.node));
    if (!d.posts.pageInfo?.hasNextPage) break; after = d.posts.pageInfo.endCursor;
  }
  return outList;
}

// Uploads the local files, one after another, and returns their registry URLs in the same order.
async function uploadAll(media) { const urls = []; for (const m of media) urls.push(m.url || await upload(m.file)); return urls; }

async function cmdPostCreate(flags) {
  const b = await buildPost(flags); const summary = planSummary(b, flags);
  out({ plan: summary });
  if (b.problems.length) fail(`the plan has ${b.problems.length} problem(s); fix them before continuing`, 2);
  if (flags.check) {
    // Real validation: draft + read + delete. Publishes nothing.
    // The uploaded media stays registered without a post: the real run reuses it, and media cleanup deletes it after
    // 24 h if nothing used it.
    const urls = await uploadAll(b.media); const assets = assetsFor(b.media, urls, b.thumbOffset, null, b.altTexts);
    const post = await createPost({ ...b.input, saveToDraft: true, assets });
    const back = await getPost(post.id, ALT_FIELDS); await deletePost(post.id);
    failOnLostAlt(assets, back);
    out({ check: 'ok', server: { status: back.status, schedulingType: back.schedulingType, assets: back.assets }, cleanup: 'test draft deleted; the uploaded media stays registered for the real run (media cleanup deletes it after 24 h if unused)' });
    if (back.schedulingType !== b.input.schedulingType) log(`warning: Buffer switched publishing to "${back.schedulingType}"`);
    return;
  }
  if (!flags.yes) { log('rehearsal: nothing was sent. --check validates on the server with a temporary draft; --yes executes'); return; }
  const urls = await uploadAll(b.media); const assets = assetsFor(b.media, urls, b.thumbOffset, null, b.altTexts);
  let post;
  try { post = await createPost({ ...b.input, assets }); }
  catch (e) { for (const [i, m] of b.media.entries()) if (m.file && !urls[i].startsWith('buffer:') && !blobPosts(registry().blobs.find(x => x.url === urls[i]) || {}).length) blobDel(urls[i]); throw e; }
  for (const [i, m] of b.media.entries()) if (m.file) linkBlob(urls[i], post.id);
  if (post.schedulingType && post.schedulingType !== b.input.schedulingType) log(`warning: Buffer switched publishing to "${post.schedulingType}": it will need the mobile app`);
  out({ created: true, id: post.id, status: post.status, schedulingType: post.schedulingType, dueAt: post.dueAt, local: fmtLocal(post.dueAt, b.tz), media: urls });
  if (b.altTexts) failOnLostAlt(assets, await getPost(post.id, ALT_FIELDS), post.id);
}

// editPost replaces whole each field it gets: text, assets and channel metadata are sent again as they were, with the change, so nothing is lost.
const EDIT_FIELDS = `assets{__typename id source ... on VideoAsset{video{thumbnailOffset}} ... on ImageAsset{image{altText userTags{handle x y}}}} ${META_FIELDS}`;
function editInputFrom(cur) {
  const m = cur.metadata || {}; const metadata = {};
  if (m.__typename === 'InstagramPostMetadata') metadata.instagram = { type: m.type, shouldShareToFeed: m.shouldShareToFeed, isAiGenerated: m.isAiGenerated, ...(m.firstComment ? { firstComment: m.firstComment } : {}) };
  if (m.__typename === 'YoutubePostMetadata') metadata.youtube = { title: m.title, ...(m.category?.categoryId ? { categoryId: m.category.categoryId } : {}), privacy: m.privacy, isAiGenerated: m.isAiGenerated, madeForKids: m.madeForKids };
  if (m.__typename === 'TiktokPostMetadata') metadata.tiktok = { isAiGenerated: m.isAiGenerated, ...(m.title ? { title: m.title } : {}) };
  // Media that Buffer keeps as an asset is attached again by its id; the rest, by its URL.
  const same = (a) => a.id ? { id: a.id } : { url: a.source };
  const assets = (cur.assets || []).map(a => a.__typename === 'VideoAsset'
    ? { video: { ...same(a), metadata: a.video?.thumbnailOffset != null ? { thumbnailOffset: a.video.thumbnailOffset } : {} } }
    : { image: { ...same(a), ...imageMetadata(a.image?.altText, a.image?.userTags) } });
  return { id: cur.id, text: cur.text, assets, schedulingType: cur.schedulingType, ...(Object.keys(metadata).length ? { metadata } : {}),
    ...(cur.dueAt ? { mode: 'customScheduled', dueAt: cur.dueAt } : {}) };
}

async function cmdPostEdit(id, flags) {
  if (!id) fail('usage: buffer post edit <id> [--at "YYYY-MM-DD HH:MM" --tz <zone>] [--text … | --text-file …] [--alt-text … | --alt-text-file …] --yes');
  const cur = await getPost(id); const tz = flags.at ? requireTz(flags) : displayTz(flags);
  const curFull = (await gql(`query($i:PostInput!){post(input:$i){id text dueAt schedulingType ${EDIT_FIELDS}}}`, { i: { id } })).post;
  const input = editInputFrom(curFull); let changed = false;
  if (flags.at) { const d = wallToUtc(flags.at, tz); if (d.getTime() < Date.now() + 5 * 60e3) fail('that time has already passed'); input.dueAt = d.toISOString(); input.mode = 'customScheduled'; changed = true; }
  if (flags['text-file']) { input.text = fs.readFileSync(path.resolve(String(flags['text-file'])), 'utf8').replace(/\n$/, ''); changed = true; }
  else if (typeof flags.text === 'string') { input.text = flags.text; changed = true; }
  const images = input.assets.filter(a => a.image); const problems = []; const altTexts = altTextsOf(flags, images.length, problems);
  if (problems.length) fail(problems.join('; '));
  if (altTexts) { images.forEach((a, i) => { a.image.metadata = { ...a.image.metadata, altText: altTexts[i] }; }); changed = true; }
  if (!changed) fail('nothing to change: use --at, --text/--text-file or --alt-text/--alt-text-file');
  out({ plan: { id, channel: cur.channelService, status: cur.status, current_time: fmtLocal(cur.dueAt, tz), new_time: flags.at ? fmtLocal(input.dueAt, tz) : '(unchanged)', time_zone: tz,
    new_text: input.text !== curFull.text ? input.text : '(unchanged)', ...(altTexts ? { new_alt_texts: altTexts } : {}), kept: { media: input.assets.length, alt_texts: altTexts ? 0 : images.filter(a => a.image.metadata?.altText).length, metadata: Object.keys(input.metadata || {}) } } });
  if (!['scheduled', 'draft', 'error'].includes(cur.status)) fail(`the post is "${cur.status}"; only scheduled posts, drafts or posts with an error can be edited`);
  if (!flags.yes) { log('rehearsal: repeat with --yes to edit'); return; }
  const d = await gql(`mutation($i:EditPostInput!){editPost(input:$i){... on PostActionSuccess{post{${POST_FIELDS}}} ${ERR_FRAGMENT}}}`, { i: input });
  const p = unwrap(d.editPost, 'PostActionSuccess').post; out({ edited: true, id: p.id, status: p.status, local: fmtLocal(p.dueAt, tz) });
  if (images.some(a => a.image.metadata?.altText)) failOnLostAlt(input.assets, await getPost(id, ALT_FIELDS), id);
}

async function cmdPostDelete(id, flags) {
  if (!id) fail('usage: buffer post delete <id> --yes');
  const cur = await getPost(id);
  out({ plan: { delete: id, channel: cur.channelService, status: cur.status, time: fmtLocal(cur.dueAt, displayTz(flags)), text: (cur.text || '').slice(0, 120) } });
  if (cur.status === 'sent') log('warning: the post was already sent; deleting it in Buffer does NOT remove it from the social network');
  if (!flags.yes) { log('rehearsal: repeat with --yes to delete'); return; }
  await deletePost(id);
  unlinkPost(id);
  out({ deleted: id });
}

// ---------- read commands ----------
async function cmdDoctor(flags) {
  const a = await account(); const org = await organization(); const list = await channels(); const tz = configuredTz(flags);
  const report = { account: { time_zone: a.timezone, organization: org.id, organizations: a.organizations.length, channels: list.length }, configured_time_zone: tz || '(none: set schedule.timeZone or BUFFER_TIMEZONE, or pass --tz when scheduling)', channels: [], quota: lastRate, warnings: [] };
  for (const c of list) {
    const sched = (await listPosts({ channelIds: [c.id], status: ['scheduled'] }, 100, 'id')).length;
    report.channels.push({ service: c.service, name: c.name, id: c.id, type: c.descriptor, ok: !c.isDisconnected && !c.isLocked, disconnected: c.isDisconnected, locked: c.isLocked, queue_paused: c.isQueuePaused, time_zone: c.timezone, scheduled: queueCount(sched), phone_with_notifications: c.hasActiveMemberDevice });
    if (c.isDisconnected) report.warnings.push(`${c.service}: disconnected, reconnect it in Buffer`);
    if (c.isLocked) report.warnings.push(`${c.service}: locked by the channel limit`);
    if (c.isQueuePaused) report.warnings.push(`${c.service}: queue paused`);
    if (tz && c.timezone !== tz) report.warnings.push(`${c.service}: zone ${c.timezone}; scheduling uses ${tz} (change it in Buffer › channel › Posting schedule if queue slots should follow it)`);
    if (!c.hasActiveMemberDevice) report.warnings.push(`${c.service}: no phone with the Buffer app; a notification post would not go out`);
    if (QUEUE_LIMIT && sched >= QUEUE_LIMIT - 2) report.warnings.push(`${c.service}: queue almost full (${queueCount(sched)})`);
  }
  if (tz && a.timezone !== tz) report.warnings.push(`account in ${a.timezone}; scheduling uses ${tz}`);
  const orphans = registry().blobs.filter(b => !blobPosts(b).length);
  if (orphans.length) report.warnings.push(`${orphans.length} uploaded file(s) without an associated post: buffer media cleanup`);
  report.quota = lastRate; out(report);
  if (report.channels.some(c => !c.ok)) process.exitCode = 1;
}
async function cmdQueue(flags) {
  const list = flags.channel ? [await resolveChannel(flags.channel)] : await channels(); const tz = displayTz(flags); const res = [];
  for (const c of list) {
    const posts = await listPosts({ channelIds: [c.id], status: ['scheduled', 'sending', 'error'] }, 100);
    res.push({ channel: `${c.service} · ${c.name}`, time_zone: tz, scheduled: queueCount(posts.filter(p => p.status === 'scheduled').length), posts: posts.sort((x, y) => String(x.dueAt).localeCompare(String(y.dueAt))).map(p => ({ id: p.id, status: p.status, time: fmtLocal(p.dueAt, tz), publishing: p.schedulingType, text: (p.text || '').split('\n')[0].slice(0, 80), error: p.error?.message })) });
  }
  out(res);
}
async function cmdPostsList(flags) {
  const filter = {}; const tz = displayTz(flags);
  if (flags.status) filter.status = String(flags.status).split(',');
  if (flags.channel) filter.channelIds = [(await resolveChannel(flags.channel)).id];
  if (flags.since) filter.dueAt = { start: wallToUtc(`${flags.since} 00:00`, tz, false).toISOString() };
  const posts = await listPosts(filter, Number(flags.limit) || 20);
  out(posts.map(p => ({ id: p.id, channel: p.channelService, status: p.status, time: fmtLocal(p.dueAt || p.sentAt, tz), sent: fmtLocal(p.sentAt, tz), link: p.externalLink, text: (p.text || '').split('\n')[0].slice(0, 80), error: p.error?.message })));
}
const METRIC_FIELDS = 'metrics{type name value unit} metricsUpdatedAt';
async function cmdMetrics(sub, rest, flags) {
  if (sub === 'post') { const p = await getPost(rest[0] || fail('usage: buffer metrics post <id>'), METRIC_FIELDS); out({ id: p.id, channel: p.channelService, sent: p.sentAt, link: p.externalLink, updated: p.metricsUpdatedAt, metrics: Object.fromEntries((p.metrics || []).map(m => [m.type, m.value])) }); return; }
  if (sub === 'aggregate') {
    const tz = displayTz(flags);
    const end = flags.until ? wallToUtc(`${flags.until} 23:59`, tz, false) : new Date(); const start = flags.since ? wallToUtc(`${flags.since} 00:00`, tz, false) : new Date(end - 7 * 864e5);
    if (Date.now() - start > 31 * 864e5) log('warning: the range starts more than 31 days ago; how far back the aggregate reaches depends on the Buffer plan');
    const i = { organizationId: await orgId(), startDateTime: start.toISOString(), endDateTime: end.toISOString(), ...(flags.channel ? { channelIds: [(await resolveChannel(flags.channel)).id] } : {}) };
    const d = (await gql('query($i:AggregatedPostMetricsInput!){aggregatedPostMetrics(input:$i){metrics{type name value unit} metricsUpdatedAt}}', { i })).aggregatedPostMetrics;
    out({ since: i.startDateTime, until: i.endDateTime, channel: flags.channel || 'all', updated: d.metricsUpdatedAt, metrics: Object.fromEntries(d.metrics.map(m => [m.type, m.value])) }); return;
  }
  fail('usage: buffer metrics post <id> | aggregate [--channel x] [--since YYYY-MM-DD] [--until YYYY-MM-DD]');
}
async function cmdIdeas(sub, flags) {
  if (sub && !['list', 'create'].includes(sub)) fail('usage: buffer ideas list | create --title … --yes');
  if (sub === 'create') {
    const content = { title: flags.title || undefined, text: flags.text || undefined, ...(flags.services ? { services: String(flags.services).split(',') } : {}) };
    if (!content.title && !content.text) fail('usage: buffer ideas create --title … [--text …] [--services instagram,tiktok] --yes');
    out({ plan: { create_idea: content, note: 'the API cannot edit or delete ideas: they can only be deleted in the app' } });
    if (!flags.yes) { log('rehearsal: repeat with --yes'); return; }
    const d = await gql('mutation($i:CreateIdeaInput!){createIdea(input:$i){... on Idea{id} ... on MutationError{message} __typename}}', { i: { organizationId: await orgId(), content } });
    out(unwrap(d.createIdea, 'Idea')); return;
  }
  const d = (await gql('query($i:IdeasInput!){ideas(input:$i,first:100){edges{node{id createdAt content{title text services date}}}}}', { i: { organizationId: await orgId() } })).ideas;
  out(d.edges.map(e => ({ id: e.node.id, created: new Date(e.node.createdAt * 1000).toISOString().slice(0, 10), title: e.node.content.title, text: (e.node.content.text || '').slice(0, 200), services: e.node.content.services })));
}
async function cmdMedia(sub, rest, flags) {
  if (sub === 'list') { out({ registry: rel(REGISTRY), ...registry() }); return; }
  if (sub === 'put') { const f = rest[0] || fail('usage: buffer media put <file>'); if (!fs.existsSync(f)) fail(`${f} does not exist`); const url = await upload(path.resolve(f)); out({ url, note: url.startsWith('buffer:') ? 'uploaded to Buffer, which deletes it after 7 days if no post uses it' : 'recorded without a post; media cleanup deletes it if unused' }); return; }
  if (sub === 'del') {
    const u = rest[0] || fail('usage: buffer media del <url> --yes'); const b = registry().blobs.find(x => x.url === u);
    if (b && blobPosts(b).length) fail(`${u} is used by post(s) ${blobPosts(b).join(', ')}: media cleanup deletes it once they are sent or deleted`, 2);
    out({ plan: { delete: u, registered: !!b } });
    if (!flags.yes) { log('rehearsal: repeat with --yes to delete'); return; }
    blobDel(u); out({ deleted: u }); return;
  }
  if (sub === 'cleanup') {
    // --posts limits it to the files those posts use; without it, the whole registry. A "sent" post that only notified
    // the phone is not out yet, unless --published says so. One Buffer no longer has keeps its files if --scheduled
    // says that a record still gives it as scheduled.
    for (const o of ['posts', 'published', 'scheduled']) if (flags[o] === true || flags[o] === '') fail(`--${o} needs the ids of the posts, separated by commas`);
    const ids = (v) => v && String(v).split(',').map(s => s.trim());
    const only = ids(flags.posts); const published = ids(flags.published) || []; const scheduled = ids(flags.scheduled) || [];
    const plan = []; const asked = new Map();
    const statusOf = async (id) => {
      try { const p = await getPost(id); return p.status === 'sent' && p.schedulingType === 'notification' && !p.externalLink && !published.includes(id) ? 'notified' : p.status; }
      catch (e) { return postGone(e) ? (scheduled.includes(id) ? 'missing' : 'deleted') : `unknown (${e.message.slice(0, 60)})`; }
    };
    for (const b of registry().blobs) {
      if (only && !blobPosts(b).some(id => only.includes(id))) continue;
      if (!blobPosts(b).length) { const ageH = (Date.now() - new Date(b.uploadedAt)) / 36e5; plan.push({ ...b, action: ageH > 24 ? 'delete (no post for more than 24 h)' : 'keep (recently uploaded, no post)', del: ageH > 24 }); continue; }
      const sts = [];
      for (const id of blobPosts(b)) { if (!asked.has(id)) asked.set(id, await statusOf(id)); sts.push(asked.get(id)); }
      const del = sts.every(x => x === 'sent' || x === 'deleted');
      plan.push({ ...b, post_status: sts.join(', '), action: del ? 'delete' : sts.includes('error') ? 'keep (post with an error, can be retried)' : sts.some(x => x.startsWith('unknown')) ? 'keep (Buffer did not say where a post is)' : sts.includes('notified') ? 'keep (the phone was only notified: a person publishes it)' : sts.includes('missing') ? 'keep (Buffer no longer has a post that its record gives as scheduled)' : 'keep (pending publication)', del });
    }
    out(plan.map(({ del, ...x }) => x));
    if (!flags.yes) { if (plan.some(p => p.del)) log('rehearsal: repeat with --yes to delete the marked ones'); return; }
    // One that cannot be deleted does not stop the others, and stays in the registry to be tried again.
    const failed = []; let n = 0;
    for (const p of plan.filter(x => x.del)) { try { blobDel(p.url); n++; } catch (e) { failed.push({ url: p.url, reason: redact(e.message) }); } }
    out({ deleted: n, ...(failed.length ? { failed } : {}) });
    if (failed.length) fail(`${failed.length} not deleted. ${failed[0].reason}`, 1);
    return;
  }
  fail('usage: buffer media list | put <file> | del <url> [--yes] | cleanup [--posts id,id] [--published id,id] [--scheduled id,id] [--yes]');
}
// Tokens of the GraphQL specification. The first group holds what the server skips: white space, commas, the BOM and
// comments. U+0085, U+2028 and U+2029 end no comment there, but other readers take them for a line break: not certain.
const TOKEN = /([\t\n\r ,\uFEFF]+|#[^\n\r\u0085\u2028\u2029]*)|"""(?:\\"""|(?!\\""")[^])*?"""|(?!""")"(?:[^"\\\n\r]|\\(?:["\\/bfnrt]|u[\da-fA-F]{4}|u\{[\da-fA-F]+\}))*"|\.\.\.|[!$&():=@[\]{|}]|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|[_A-Za-z]\w*/y;
// A document of queries, and fragments for them, once the content of every bracket is taken out.
const READS = /^(?:(?:(?:query (?:[^\W\d]\w* )?(?:\(\) )?|fragment (?!on )[^\W\d]\w* on [^\W\d]\w* )(?:@ [^\W\d]\w* (?:\(\) )?)*)?\{\} )+$/;
// True only when the whole document is certainly read-only. A mutation, a subscription, a schema definition or anything
// it cannot read (an unknown character, an open string or bracket) makes it false.
export function isReadOnly(doc) {
  const open = []; let top = '';
  for (TOKEN.lastIndex = 0; TOKEN.lastIndex < doc.length;) {
    const m = TOKEN.exec(doc); if (!m) return false;
    const [t, skipped] = m; const closes = { '(': ')', '[': ']', '{': '}' }[t];
    if (skipped) continue;
    if (closes) { if (!open.length) top += t; open.push(closes); }
    else if (/^[)\]}]$/.test(t)) { if (open.pop() !== t) return false; if (!open.length) top += `${t} `; }
    else if (!open.length) top += `${t} `;
  }
  return !open.length && READS.test(top) && /(?:^|\} )(?:query |\{)/.test(top);
}
async function cmdRaw(query, flags) {
  const q = query ||(flags.file ? fs.readFileSync(String(flags.file), 'utf8') : fail('usage: buffer raw \'query{…}\' [--vars \'{…}\'] (without --yes, only read-only queries are sent)'));
  const vars = flags.vars ? JSON.parse(String(flags.vars)) : {};
  if (!flags.yes && !isReadOnly(q)) { out({ plan: { document: q, variables: vars } }); log('rehearsal: nothing was sent, because this is not certainly a read-only query; --yes sends it'); return; }
  out(await gql(q, vars));
}

// ---------- main ----------
const HELP = `buffer: Buffer API CLI (see SKILL.md)
  whoami | doctor | channels | queue [--channel x]
  posts list [--status scheduled,sent,error,draft] [--channel x] [--since YYYY-MM-DD] [--limit N]
  post get <id>
  post create --channel instagram|tiktok|youtube|<id> (--file f | --files a,b | --url u)
              (--text "…" | --text-file f) [--at "YYYY-MM-DD HH:MM" [--tz <IANA zone>] | --mode queue|next|now]
              [--type reel|post|story] [--title "…"] [--privacy public|unlisted|private] [--category <id>]
              [--made-for-kids] [--first-comment "…"] [--thumb-offset ms] [--ai] [--notify] [--draft]
              [--no-feed] [--alt-text "…" (one image) | --alt-text-file f (a line per image)]
              (no flag: plan · --check: validates with a temporary draft · --yes: executes)
  post edit <id> [--at … --tz …] [--text …|--text-file f] [--alt-text …|--alt-text-file f] --yes
  post delete <id> --yes
  metrics post <id> · metrics aggregate [--channel x] [--since d] [--until d]
  ideas list · ideas create --title … [--text …] --yes
  media list · media put <file> · media del <url> --yes · media cleanup [--posts id,id] [--published id,id] [--scheduled id,id] [--yes]
  raw 'query{…}' [--vars '{…}'] (without --yes, only what is certainly a read-only query is sent)
  --check rules over --yes in every command. An option the command does not take stops it.

Environment: BUFFER_API_KEY (required for API calls); local media goes to Cloudflare R2 with BUFFER_R2_BUCKET
  and BUFFER_R2_PUBLIC_URL (via curl or wrangler; BUFFER_R2_PREFIX, default buffer/), to Vercel Blob with
  BLOB_READ_WRITE_TOKEN (vercel CLI) or, with neither, to Buffer itself (up to 100 MB per file; the key needs the
  assets:write permission); BUFFER_MEDIA=r2|vercel|buffer forces one;
  BUFFER_TIMEZONE (zone of --at when --tz is absent), BUFFER_SECONDARY_TIMEZONE (optional),
  BUFFER_QUEUE_LIMIT (optional: scheduled posts per channel the plan allows, for warnings),
  BUFFER_YOUTUBE_CATEGORY (YouTube category id when --category is absent),
  BUFFER_STATE_DIR (default <workspace>/.buffer-state), WORKSPACE_ROOT (default: the folder with video-assistant.json),
  BUFFER_API_URL (default https://api.buffer.com), BUFFER_UPLOADS_URL (default https://uploads.buffer.com), BUFFER_ORGANIZATION (id or name; default: the account's first).`;

// How many words each command takes after its name, subcommand included. One left over is usually the value of an on-off
// flag ("--yes maybe"): ignoring it would publish or delete.
const WORDS = { whoami: 0, doctor: 0, channels: 0, queue: 0, posts: 1, post: 2, 'post create': 1, metrics: 1, 'metrics post': 2,
  ideas: 1, media: 1, 'media put': 2, 'media del': 2, raw: 1 };
// The options each command takes, subcommand included; none when it is not here.
const OPTIONS = {
  doctor: 'tz', queue: 'channel tz', posts: 'status channel since limit tz', 'post get': 'tz',
  'post create': 'channel file files url text text-file at tz mode type title privacy category made-for-kids first-comment thumb-offset alt-text alt-text-file ai notify draft no-feed check yes',
  'post edit': 'at tz text text-file alt-text alt-text-file check yes', 'post delete': 'tz check yes', 'metrics aggregate': 'channel since until tz',
  'ideas create': 'title text services check yes', 'media put': '', 'media del': 'check yes', 'media cleanup': 'posts published scheduled check yes', raw: 'file vars check yes',
};

async function main() {
  const { pos, flags } = parseArgs(process.argv.slice(2)); const [c1, c2, ...rest] = pos;
  if (flags.help) { console.log(HELP); return; }
  const name = `${c1} ${c2}` in OPTIONS ? `${c1} ${c2}` : c1;
  if (c1 in WORDS) checkOptions(name, flags, OPTIONS[name] || '');
  const extra = pos[1 + (c1 === 'raw' && flags.file ? 0 : WORDS[`${c1} ${c2}`] ?? WORDS[c1] ?? Infinity)];
  if (extra !== undefined) fail(`unexpected "${extra}" in ${c1}: --yes and the other on-off flags take no value, or true or false (buffer help)`);
  // Only post create validates on the server; with --check the other commands that take --yes stay a rehearsal.
  if (flags.check && flags.yes) { delete flags.yes; log('--check rules over --yes: nothing will be published, edited or deleted'); }
  switch (c1) {
    case 'whoami': { const a = await account(); out({ id: a.id, time_zone: a.timezone, organization: (await organization()).id, organizations: a.organizations.map(o => ({ id: o.id, name: o.name, channels: o.channelCount })), quota: lastRate }); break; }
    case 'doctor': await cmdDoctor(flags); break;
    case 'channels': out((await channels()).map(c => ({ id: c.id, service: c.service, name: c.name, type: c.descriptor, time_zone: c.timezone, link: c.externalLink, posting_schedule: c.postingSchedule.filter(d => d.times.length).map(d => `${d.day} ${d.times.join(',')}${d.paused ? ' (paused)' : ''}`) }))); break;
    case 'queue': await cmdQueue(flags); break;
    case 'posts': if (c2 && c2 !== 'list') fail(HELP); await cmdPostsList(flags); break;
    case 'post':
      if (c2 === 'get') { const p = await getPost(rest[0] || fail('usage: buffer post get <id>'), `${ALT_FIELDS} ${META_FIELDS}`); out({ ...p, local: fmtLocal(p.dueAt, displayTz(flags)) }); }
      else if (c2 === 'create') await cmdPostCreate(flags);
      else if (c2 === 'edit') await cmdPostEdit(rest[0], flags);
      else if (c2 === 'delete') await cmdPostDelete(rest[0], flags);
      else fail(HELP);
      break;
    case 'metrics': await cmdMetrics(c2, rest, flags); break;
    case 'ideas': await cmdIdeas(c2, flags); break;
    case 'media': await cmdMedia(c2, rest, flags); break;
    case 'raw': await cmdRaw(c2, flags); break;
    case undefined: case 'help': case '--help': console.log(HELP); break;
    default: fail(`unknown command: ${c1}\n${HELP}`);
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((e) => { console.error(`buffer: ${redact(e.message)}`); process.exit(Number.isInteger(e.code) ? e.code : 1); });
}
