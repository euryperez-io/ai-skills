#!/usr/bin/env node
// schedule: schedules in Buffer an approved piece from social/<piece>/, channel by channel,
// from its piece record (piece.md), and keeps the record up to date when Buffer publishes.
//
//   schedule plan <piece> [--channels instagram,tiktok,youtube] [--check] [--now]
//       Reads piece.md, prepares each channel's media (a video with the cover stuck on as the first frames on
//       Instagram, TikTok and YouTube; or, for a carousel, the approved slides slides/01.png… as JPEG for
//       Instagram) and shows the `buffer post create` plan. --check validates on the server
//       with a temporary draft. Schedules nothing.
//   schedule run <piece> [--channels …] [--now] --yes
//       Schedules each channel and writes "Status: scheduled (…)" and "Buffer: <id>" in piece.md. --now publishes
//       right away instead of at the Schedule time, and writes the publishing time in that field.
//   schedule cover <piece> [--channel instagram|tiktok|youtube]
//       Only generates the video with the cover stuck on and a control frame.
//   schedule sync [<piece>] [--write]
//       Checks in Buffer the scheduled posts of the piece records; with --write it moves the sent ones to
//       "published (date)" with the link, writes "error in Buffer (date): …" in the ones that failed and cleans up
//       the media of the published ones: with a piece, only the files of its posts.
//   schedule review [<piece>]
//       Only reads. Says where each channel of the piece records really is, looking for it in Buffer: already
//       published, scheduled, past its time or not in Buffer; and which published ones owe their 7-day results. Exits
//       with 1 when a record is behind (published, past its time or failed).
//
// Rules: only schedules sections with "Status: approved", with at most the date of the approval after it, and
// "Schedule: YYYY-MM-DD HH:MM"; never invents
// captions or titles. Time zone of the schedule, first match wins: a zone written in the field
// ("2026-11-10 19:00 (Europe/London)"), "- Time zone:" in the piece record header, BUFFER_TIMEZONE,
// schedule.timeZone in video-assistant.json.
// Without any of them the channel is blocked.
//
// The YouTube category is "- Category: <id>" in the YouTube section; without it, BUFFER_YOUTUBE_CATEGORY or
// schedule.youtubeCategory; with none the channel is blocked.
//
// When the sibling edit-short-video skill has its compressed-audio test, a video is only scheduled once the user
// listened to that exact export through it, or asked to go on without listening and its measurements passed, which the
// plan says (edit/compressed-audio.json); without that skill and without that file, the plan warns.
//
// Environment: same as buffer.mjs (BUFFER_API_KEY, the media store variables, BUFFER_TIMEZONE,
// BUFFER_SECONDARY_TIMEZONE, BUFFER_QUEUE_LIMIT, BUFFER_YOUTUBE_CATEGORY, BUFFER_STATE_DIR, WORKSPACE_ROOT,
// BUFFER_API_URL, BUFFER_ORGANIZATION). "- AI: yes" in the piece record header flags every channel as AI-generated;
// in a channel's section, only that channel.
// Pieces live in <workspace>/social/.
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { getPost, listPosts, channels as bufferChannels, fmtLocal, wallToUtc, configuredTz, displayTz, parseArgs, checkOptions, WORKSPACE, configFile, config } from '../../buffer-api/scripts/buffer.mjs';

const ROOT = WORKSPACE;
const SCRIPTS = path.dirname(fileURLToPath(import.meta.url));
const BUFFER_CLI = path.resolve(SCRIPTS, '../../buffer-api/scripts/buffer.mjs');
// Optional: edit-short-video's compressed-audio test and the state it leaves in the piece.
const AUDIO_TEST = path.resolve(SCRIPTS, '../../edit-short-video/scripts/compressed-audio-test.py');
function mapped(group, key) {
  const value = config[group]?.[key] ?? key;
  if (typeof value !== 'string' || !value.trim() || /[\r\n]/.test(value) ||
      (group === 'names' && (path.basename(value) !== value || ['.', '..'].includes(value)))) {
    throw new Error(`${configFile}: invalid ${group}.${key}`);
  }
  return value;
}
const fileName = key => mapped('names', key);
const label = key => mapped('fields', key);
const literal = str => str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const fold = text => text.normalize('NFD').replace(/\p{M}/gu, '');
const statusIs = (value, key) => new RegExp(`^${literal(fold(label(key)))}(?=$|[\\s.,;:()])`, 'i').test(fold(value));
// "approved", with at most its date: "approved only the text" approves a part, not the channel.
const isApproved = (value) => new RegExp(`^${literal(fold(label('approved')))}(\\s+\\(?\\d{4}-\\d{2}-\\d{2}\\)?)?\\s*\\.?$`, 'i').test(fold(value).trim());
const AUDIO_STATE = path.join(fileName('edit'), fileName('compressed-audio.json'));
const SOCIAL = path.join(ROOT, fileName('social'));
const RECORD = fileName('piece.md');
const die = (m, c = 1) => { console.error(`schedule: ${m}`); process.exit(Number.isInteger(c) ? c : 1); };
const log = (m) => console.error(`schedule: ${m}`);

// Channels Buffer schedules: section heading in the piece record and file suffixes.
const CHANNELS = {
  instagram: { heading: /^## Instagram\s*$/m, suffixes: ['instagram', 'ig'], coverFrame: true, label: 'Instagram' },
  tiktok: { heading: /^## TikTok\s*$/m, suffixes: ['tiktok', 'tt'], coverFrame: true, label: 'TikTok' },
  youtube: { heading: /^## YouTube( Shorts)?\s*$/m, suffixes: ['youtube', 'shorts', 'yt'], coverFrame: true, label: 'YouTube' },
};
// Networks this script does not schedule: a video named for one is not another channel's, and `review` names their sections.
const OTHER_NETWORKS = ['LinkedIn', 'Facebook', 'Threads', 'X'];
const COVER_FRAMES = 2;
const AAC_PRIMING = 1024; // samples ffmpeg's native AAC encoder adds at the start
const BT709 = 'setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709';

function pieceDir(arg) {
  const c = [arg, path.join(ROOT, arg), path.join(SOCIAL, arg)].find(d => fs.existsSync(path.join(d, RECORD)));
  if (!c) die(`cannot find ${RECORD} in ${arg} (nor in ${SOCIAL}/${arg})`, 2);
  return path.resolve(c);
}
// Area/City or UTC only: Node also takes abbreviations, and reads some as another place's time (AST as Alaska's).
const validTz = (tz) => { if (!/^(UTC|[A-Za-z_]+(\/[A-Za-z0-9_+-]+)+)$/.test(tz)) return false; try { new Intl.DateTimeFormat('en-US', { timeZone: tz }); return true; } catch { return false; } };

// ---------- piece record ----------
function section(text, heading) {
  const i = text.search(heading); if (i < 0) return null;
  const rest = text.slice(i + 1); const j = rest.search(/^## /m);
  return { start: i + 1, body: j < 0 ? rest : rest.slice(0, j) };
}
const yes = (v) => statusIs(v || '', 'yes') || /^true\b/i.test(v || '');
const field = (body, name) => (new RegExp(`^- ${literal(label(name))}:[ \\t]*(.*)$`, 'mi').exec(body) || [])[1]?.trim() ?? null;
// The alternative texts of the images, one per image and in their order: the list under "- Alt text:", numbered or not, or
// what follows it on its line when there is a single image. A line of the list can go on, indented, on the next ones.
function altTexts(body) {
  const m = new RegExp(`^(- )?${literal(label('Alt text'))}:[ \\t]*(.*)$`, 'mi').exec(body); if (!m) return [];
  if (m[2].trim()) return [m[2].trim()];
  const texts = [];
  for (const line of body.slice(m.index + m[0].length + 1).split('\n')) {
    const item = /^(\s*)(\d+[.)]|[-*])\s+(.+)$/.exec(line);
    if (item && (item[1] || !m[1] || /\d/.test(item[2]))) texts.push(item[3].trim());
    else if (!item && texts.length && /^\s+\S/.test(line)) texts.push(`${texts.pop()} ${line.trim()}`);
    else if (texts.length || line.trim()) break;
  }
  return texts;
}
function readChannel(text, key, pieceTz) {
  const s = section(text, CHANNELS[key].heading); if (!s) return null;
  const cap = new RegExp(literal(label('Caption')) + /:\s*\n```[^\n]*\n([\s\S]*?)\n```/.source, 'm').exec(s.body);
  const sched = field(s.body, 'Schedule');
  let when = null, tz = pieceTz;
  // Whatever follows the time is its zone, whole: one that is not valid blocks the channel instead of leaving the piece's.
  if (sched) { const m = /^(\d{4}-\d{2}-\d{2}[ T]\d{1,2}:\d{2})(?!\d)\s*(.*)$/.exec(sched); if (m) { when = m[1]; tz = m[2].replace(/^\((.*)\)$/, '$1').trim() || pieceTz; } }
  // "- Cover: none", "- Caption: none" and "- Alt text: none": the user said this channel goes without them.
  const without = (name) => statusIs(field(s.body, name) || '', 'none');
  return { key, noCover: without('Cover'), noCaption: without('Caption'), noAlt: without('Alt text'), altTexts: altTexts(s.body), body: s.body, status: field(s.body, 'Status') || '', schedule: sched, when, tz, title: field(s.body, 'Title'), privacy: field(s.body, 'Privacy'), category: field(s.body, 'Category'), file: field(s.body, 'File'), cover: field(s.body, 'Cover'), bufferId: (field(s.body, 'Buffer') || '').split(/\s/)[0] || null, link: field(s.body, 'Link'), ai: yes(field(s.body, 'AI')), caption: cap ? cap[1] : '' };
}
function readPiece(dir) {
  const file = path.join(dir, RECORD); const text = fs.readFileSync(file, 'utf8');
  const slug = path.basename(dir).replace(/^\d{4}-\d{2}-\d{2}-/, '');
  // Header = everything before the first "## " section.
  const header = text.split(/^## /m)[0];
  const pieceTz = field(header, 'Time zone') || configuredTz();
  const channels = Object.fromEntries(Object.keys(CHANNELS).map(k => [k, readChannel(text, k, pieceTz)]).filter(([, v]) => v));
  // A step the progress marks as not applying ("- [-] 13 Cover: …") counts for the whole piece. A line that names a
  // channel does not: which channels go without it is said in their sections.
  const skips = (step) => { const line = new RegExp(`^\\s*- \\[-\\] ${step}\\b.*$`, 'm').exec(text); return !!line && !/\b(instagram|tiktok|youtube|shorts)\b/i.test(line[0]); };
  return { file, text, noCover: skips(13), noCaption: skips(14), slides: Number(/^\d+/.exec(field(text, 'Slides') || '')?.[0] || 0), title: (/^# (.+)$/m.exec(text) || [])[1] || slug, slug, tz: pieceTz, channels, ai: yes(field(header, 'AI')) };
}
// Rewrites fields in a channel's section (adds the missing ones under "Status").
function writeFields(file, key, fields) {
  const text = fs.readFileSync(file, 'utf8'); const s = section(text, CHANNELS[key].heading);
  if (!s) die(`${RECORD} has no ${CHANNELS[key].label} section`, 2);
  let body = s.body;
  for (const [name, value] of Object.entries(fields)) {
    const re = new RegExp(`^- ${literal(label(name))}:.*$`, 'mi');
    const line = `- ${label(name)}: ${value}`;
    if (re.test(body)) body = body.replace(re, () => line);
    else body = body.replace(new RegExp(`^- ${literal(label('Status'))}:.*$`, 'mi'), match => `${match}\n${line}`);
  }
  fs.writeFileSync(file, text.slice(0, s.start) + body + text.slice(s.start + s.body.length));
}

// ---------- files ----------
const ls = (d) => fs.existsSync(d) ? fs.readdirSync(d).filter(f => !f.startsWith('.')).map(f => path.join(d, f)) : [];
const ends = (file, suffix) => file.toLowerCase().endsWith(fileName(suffix).toLowerCase());
const exportedVideos = (dir) => ls(path.join(dir, fileName('export'))).filter(f =>
  /\.(mp4|mov)$/i.test(f) && !ends(f, '-buffer.mp4') && !ends(f, '-light.mp4'));
// Named after the piece and one of these suffixes, or after the piece alone with ''.
const isNamed = (file, slug, suffixes) => suffixes.some(s => new RegExp(`^${literal(slug)}${s && `-${s}`}\\.(mp4|mov)$`, 'i').test(path.basename(file)));
function namedVideo(dir, slug, key) {
  const ex = exportedVideos(dir);
  for (const s of [...CHANNELS[key].suffixes, '']) { const hit = ex.find(f => isNamed(f, slug, [s])); if (hit) return { file: hit }; }
  return null;
}
// Named for another network ("item-tiktok.mp4", "tiktok-v2.mp4"), whatever the piece's own name says.
function isAnothers(file, slug, key) {
  const name = path.basename(file).toLowerCase().replace(slug.toLowerCase(), '').replace(/\.(mp4|mov)$/, '');
  const says = (names) => names.some(n => new RegExp(`(^|[-_. ])${n.toLowerCase()}(?=$|[-_. ])`).test(name));
  const others = Object.keys(CHANNELS).filter(k => k !== key).flatMap(k => CHANNELS[k].suffixes);
  return !says(CHANNELS[key].suffixes) && says([...others, ...OTHER_NETWORKS]);
}
// The file a channel's section names ("- File:", "- Cover:"), relative to the piece folder: the path in backticks, which
// a note can follow, or the whole line. One that cannot be used is a problem, never a reason to publish another file.
function recordFile(dir, name, value, types, kind) {
  if (!value) return null;
  const written = (/`([^`]+)`/.exec(value)?.[1] ?? value).trim(); const file = path.resolve(dir, written);
  const wrong = !fs.statSync(file, { throwIfNoEntry: false })?.isFile() ? 'there is no file there (the path starts at the piece folder and goes in backticks when text follows it)'
    : !types.test(file) ? `it is not ${kind}` : ends(file, '-buffer.mp4') ? 'that copy already has a cover stuck on: name the export' : null;
  return wrong ? { problem: `"- ${label(name)}: ${written}": ${wrong}` } : { file };
}
function findVideo(dir, slug, key, written) {
  const own = recordFile(dir, 'File', written, /\.(mp4|mov)$/i, 'a video (.mp4 or .mov)'); if (own) return own;
  const named = namedVideo(dir, slug, key); if (named) return named;
  const all = exportedVideos(dir); if (!all.length) return null;
  const usable = all.filter(f => !isAnothers(f, slug, key)); const masters = usable.filter(f => !ends(f, '-archive.mp4'));
  const wanted = `${slug}-${CHANNELS[key].suffixes[0]}.mp4`; const names = (files) => files.map(f => path.basename(f)).join(', ');
  const choose = `name the approved one ${wanted} or write it in "- ${label('File')}:" of the ${CHANNELS[key].label} section`;
  if (!usable.length) return { problem: `${fileName('export')}/ only has the video of another network (${names(all)}): ${choose}` };
  const found = masters.length ? masters : usable;
  if (found.length > 1) return { problem: `${fileName('export')}/ has several videos and none is named for ${CHANNELS[key].label} (${names(found)}): ${choose}` };
  return masters.length ? { file: found[0] } : { file: found[0], warning: `only the archive copy ${path.basename(found[0])} exists (recompressed); better export ${wanted}` };
}
function findCover(dir, key, written) {
  const own = recordFile(dir, 'Cover', written, /\.(png|jpe?g)$/i, 'an image (.png or .jpg)'); if (own) return own;
  for (const k of [key, 'instagram']) for (const ext of ['png', 'jpg', 'jpeg']) { const p = path.join(dir, `${fileName('cover-')}${k}.${ext}`); if (fs.existsSync(p)) return { file: p, warning: k !== key ? `no ${fileName('cover-')}${key}; using ${fileName('cover-')}${k}` : null }; }
  return null;
}
function probe(file) {
  const r = spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration:stream=codec_type,width,height,r_frame_rate,sample_rate,channels', '-of', 'json', file], { encoding: 'utf8' });
  if (r.status !== 0) die(`ffprobe could not read ${file}`);
  const j = JSON.parse(r.stdout); const v = j.streams.find(s => s.codec_type === 'video'); const a = j.streams.find(s => s.codec_type === 'audio');
  const [n, d] = v.r_frame_rate.split('/').map(Number);
  return { duration: Number(j.format.duration), width: v.width, height: v.height, fps: n / (d || 1), fpsStr: v.r_frame_rate, audio: !!a };
}
const newer = (out, ...ins) => fs.existsSync(out) && ins.every(i => fs.statSync(out).mtimeMs > fs.statSync(i).mtimeMs);

// JPEG at quality 92: sips on macOS; elsewhere Pillow through uv, with the same quality.
function toJpeg(src, out) {
  const r = process.platform === 'darwin'
    ? spawnSync('sips', ['-s', 'format', 'jpeg', '-s', 'formatOptions', '92', src, '--out', out], { encoding: 'utf8' })
    : spawnSync('uv', ['run', '-q', '--with', 'pillow', 'python', '-c',
      "import sys; from PIL import Image; Image.open(sys.argv[1]).convert('RGB').save(sys.argv[2], 'JPEG', quality=92)", src, out], { encoding: 'utf8' });
  if (r.error) die(`converting slides to JPEG needs ${process.platform === 'darwin' ? 'sips' : 'uv (https://docs.astral.sh/uv/)'}: ${r.error.message}`, 2);
  if (r.status !== 0) die(`could not convert ${path.relative(ROOT, src)} to JPEG: ${(r.stderr || '').trim().slice(-300)}`);
}

// The approved slides of a carousel in order: slides/01.png, 02.jpg… or slide-01.png…, PNG and JPEG mixed or not.
const slideNumber = (file) => { const m = /^(?:slide-)?(\d{2})\.(png|jpe?g)$/i.exec(path.basename(file)); return m && Number(m[1]); };
const slideFiles = (dir) => ls(path.join(dir, fileName('slides'))).filter(f => slideNumber(f) !== null).sort((a, b) => slideNumber(a) - slideNumber(b) || (a < b ? -1 : 1));
// A missing number, also the last one, would publish the carousel without that slide, and a repeated one leaves unclear
// which file is approved. `declared` is the number of slides the record gives.
function slideProblems(files, declared) {
  const byNumber = {}; for (const f of files) (byNumber[slideNumber(f)] ||= []).push(path.basename(f));
  const problems = []; const where = `${fileName('slides')}/`; const two = (n) => String(n).padStart(2, '0');
  const last = Math.max(...Object.keys(byNumber)); const missing = [];
  for (let n = byNumber[0] ? 0 : 1; n <= last; n++) if (!byNumber[n]) missing.push(two(n));
  if (missing.length) problems.push(`${where} goes up to ${two(last)} and has no ${missing.join(', ')}: add the missing slides or number them in a row`);
  const count = Object.keys(byNumber).length;
  if (declared && count !== declared) problems.push(`${RECORD} says ${declared} slides ("- ${label('Slides')}:") and ${where} has ${count}: add the missing ones or correct the number`);
  for (const [n, names] of Object.entries(byNumber)) if (names.length > 1) problems.push(`slide ${two(n)} is repeated in ${where} (${names.join(', ')}): leave only the approved file`);
  return problems;
}
// PNG slides become JPEG in export/ with the same name (regenerated when a PNG changes), because Instagram only takes
// JPEG images. Slides already in JPEG are used as they are.
function carouselSlides(dir, files) {
  fs.mkdirSync(path.join(dir, fileName('export')), { recursive: true });
  return files.map(f => {
    if (!/\.png$/i.test(f)) return f;
    const out = path.join(dir, fileName('export'), path.basename(f).replace(/\.png$/i, '.jpg'));
    if (!newer(out, f)) toJpeg(f, out);
    return out;
  });
}

// The compressed-audio listening of an export (edit-short-video's compressed-audio test, when that skill is
// installed): platforms can serve a low-bitrate HE-AAC stream where effects under the voice come out garbled. A video is
// scheduled only when the user listened and approved that exact file, or when it was accepted by measurements, which is
// never told as a listening: the plan carries it as a warning.
const listened = new Map();
function compressedAudioCheck(dir, file) {
  if (!listened.has(file)) {
    let res = {};
    const noTest = !fs.existsSync(AUDIO_TEST) && !fs.existsSync(path.join(dir, AUDIO_STATE));
    // An installation with only the skills of this one goes on with a warning; edit-short-video without its test is broken.
    if (noTest && fs.existsSync(path.resolve(AUDIO_TEST, '../..'))) res.problem = `edit-short-video is installed without its compressed-audio test (${path.basename(AUDIO_TEST)}): install the skill again`;
    else if (noTest) res.warning = 'no compressed-audio test available (edit-short-video is not installed beside this skill): listen to the export at a low bitrate before approving';
    else {
      const state = path.join(dir, AUDIO_STATE);
      const fix = `run python3 ${path.relative(ROOT, AUDIO_TEST)} ${path.relative(ROOT, dir)} --export ${path.relative(ROOT, file)} from ${ROOT}, let the user listen and, with their approval, repeat it with --listened (or with --measured, if they asked to go on without listening)`;
      if (!fs.existsSync(state)) res.problem = `the export has no compressed-audio listening: ${fix}`;
      else {
        // One test per export; a file with a single test at the top level is read too.
        const st = JSON.parse(fs.readFileSync(state, 'utf8'));
        const tests = st.exports ?? { [path.normalize(st.export ?? '')]: st };
        const sha1 = crypto.createHash('sha1').update(fs.readFileSync(file)).digest('hex');
        const same = Object.values(tests).filter((t) => t.sha1 === sha1);
        if (!same.length) res.problem = tests[path.relative(dir, file)] ? `the export changed after its compressed-audio test: ${fix}` : `the export has no compressed-audio listening: ${fix}`;
        else if (!same.some((t) => t.listened)) {
          const hasMeasure = (t) => Object.values(t.measured.measures ?? {}).some(Number.isFinite);
          const byMeasures = same.find((t) => t.measured?.date && hasMeasure(t));
          if (byMeasures) res.warning = `the compressed audio was accepted by measurements on ${byMeasures.measured.date}: nobody has listened to it`;
          else if (same.some((t) => t.measured?.date)) res.problem = `the compressed audio was accepted by measurements without a single measure: ${fix}`;
          else res.problem = `the compressed-audio test is not listened and approved: ${fix}`;
        }
      }
    }
    listened.set(file, res);
  }
  return listened.get(file);
}

// Video with the cover stuck on as the first COVER_FRAMES frames; Buffer takes frame 0 as the cover.
function coverVideo(dir, slug, key, video, cover) {
  const outFile = path.join(dir, fileName('export'), `${slug}-${key}${fileName('-buffer.mp4')}`);
  const check = path.join(dir, fileName('edit'), fileName('tests'), `buffer-${key}-frame0.jpg`);
  // What the copy was made from: the dates alone would keep it when the record names another file, older than the copy.
  const madeFrom = path.join(path.dirname(check), `buffer-${key}-from.txt`); const inputs = [video, cover].map(x => path.relative(dir, x)).join('\n');
  const p = probe(video);
  if (!newer(outFile, video, cover) || !fs.existsSync(madeFrom) || fs.readFileSync(madeFrom, 'utf8') !== inputs) {
    for (const x of [outFile, madeFrom]) fs.mkdirSync(path.dirname(x), { recursive: true });
    fs.rmSync(madeFrom, { force: true });
    const dur = (COVER_FRAMES / p.fps).toFixed(6);
    const args = ['-v', 'error', '-y', '-loop', '1', '-framerate', p.fpsStr, '-t', dur, '-i', cover, '-i', video, '-f', 'lavfi', '-t', dur, '-i', 'anullsrc=r=48000:cl=stereo',
      // The cover goes to YUV with the BT.709 matrix the file is tagged with; setparams writes the tags on every ffmpeg version.
      '-filter_complex', `[0:v]scale=${p.width}:${p.height}:force_original_aspect_ratio=increase,crop=${p.width}:${p.height},setsar=1,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,${BT709},fps=${p.fpsStr}[c];[1:v]setsar=1,format=yuv420p,${BT709},fps=${p.fpsStr}[v];` +
        (p.audio ? `[2:a]aformat=sample_rates=48000:channel_layouts=stereo[s];[1:a]aformat=sample_rates=48000:channel_layouts=stereo[a];[c][s][v][a]concat=n=2:v=1:a=1[ov][ca];[ca]atrim=start_sample=${AAC_PRIMING},asetpts=PTS-STARTPTS[oa]` : `[c][v]concat=n=2:v=1:a=0[ov]`),
      // Instagram Reels spec, which TikTok and YouTube also accept: AAC at 128 kbps and 48 kHz at most, no edit lists,
      // moov atom at the front. Without an edit list the player would play the AAC encoder priming and the B-frame
      // delay: the audio is trimmed by the priming samples and the video uses negative composition offsets, so both
      // start at 0 and stay in sync.
      '-map', '[ov]', ...(p.audio ? ['-map', '[oa]', '-c:a', 'aac', '-b:a', '128k', '-ar', '48000'] : []),
      '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-r', p.fpsStr,
      '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
      '-use_editlist', '0', '-movflags', '+faststart+negative_cts_offsets', outFile];
    log(`generating ${path.relative(ROOT, outFile)} (cover in the first ${COVER_FRAMES} frames)…`);
    const r = spawnSync('ffmpeg', args, { encoding: 'utf8' });
    if (r.status !== 0) die(`ffmpeg failed: ${(r.stderr || '').slice(-400)}`);
    fs.writeFileSync(madeFrom, inputs);
  }
  spawnSync('ffmpeg', ['-v', 'error', '-y', '-i', outFile, '-frames:v', '1', '-q:v', '2', check]);
  const q = probe(outFile);
  const expected = p.duration + COVER_FRAMES / p.fps;
  if (Math.abs(q.duration - expected) > 0.1) die(`the generated video lasts ${q.duration.toFixed(3)} s and should last ${expected.toFixed(3)} s`);
  return { file: outFile, frame0: check, duration: q.duration, original: p.duration };
}

// ---------- call the buffer CLI ----------
function bufferCli(args) {
  const r = spawnSync('node', [BUFFER_CLI, ...args], { encoding: 'utf8', maxBuffer: 32e6, env: { ...process.env, WORKSPACE_ROOT: ROOT } });
  const objs = []; const s = r.stdout || ''; let depth = 0, start = -1, inStr = false, esc = false;
  for (let i = 0; i < s.length; i++) { const ch = s[i]; if (inStr) { if (esc) esc = false; else if (ch === '\\') esc = true; else if (ch === '"') inStr = false; continue; } if (ch === '"') inStr = true; else if (ch === '{' || ch === '[') { if (!depth++) start = i; } else if (ch === '}' || ch === ']') { if (!--depth) { try { objs.push(JSON.parse(s.slice(start, i + 1))); } catch { /* ignore */ } } } }
  return { status: r.status, objs, stderr: (r.stderr || '').trim() };
}

function channelArgs(dir, f, ch, media, flags) {
  const capFile = path.join(os.tmpdir(), `schedule-${f.slug}-${ch.key}-${process.pid}.txt`);
  fs.writeFileSync(capFile, ch.caption);
  const files = media.images ? ['--files', media.images.join(','), '--type', 'post'] : ['--file', media.video, '--thumb-offset', '0'];
  const altFile = `${capFile}.alt`; const alt = media.images && !ch.noAlt;
  if (alt) fs.writeFileSync(altFile, ch.altTexts.join('\n'));
  const args = ['post', 'create', '--channel', ch.key, ...files, ...(alt ? ['--alt-text-file', altFile] : []), '--text-file', capFile, ...(flags.now ? ['--mode', 'now'] : ['--at', ch.when, '--tz', ch.tz])];
  if (ch.key === 'youtube') { if (ch.title) args.push('--title', ch.title); args.push('--privacy', (ch.privacy || 'public').toLowerCase()); if (ch.category) args.push('--category', ch.category.split(/\s/)[0]); }
  if (ch.key === 'instagram' && flags.type && !media.images) args.push('--type', flags.type);
  if (f.ai || ch.ai || flags.ai) args.push('--ai');
  return { args, texts: [capFile, altFile] };
}

function prepare(dir, flags) {
  const f = readPiece(dir);
  // Each channel once, also when the list repeats it: twice would create two posts.
  const wanted = flags.channels ? [...new Set(String(flags.channels).split(',').map(s => s.trim().toLowerCase()))] : Object.keys(f.channels);
  const slides = slideFiles(dir);
  const items = []; const skipped = [];
  for (const key of wanted) {
    if (!CHANNELS[key]) die(`unknown channel: ${key} (instagram, tiktok, youtube)`, 2);
    const ch = f.channels[key];
    if (!ch) { skipped.push({ channel: key, reason: `${RECORD} has no section for it` }); continue; }
    if (!isApproved(ch.status)) { skipped.push({ channel: key, reason: `status "${ch.status || 'empty'}": only "${label('approved')}", with at most its date after it, is scheduled` }); continue; }
    if (ch.bufferId && !flags.force) { skipped.push({ channel: key, reason: `already has a Buffer post (${ch.bufferId}); use --force to create another` }); continue; }
    const problems = []; const story = key === 'instagram' && /^story$/i.test(flags.type);
    if (!flags.now) {
      if (!ch.when) problems.push('missing "- Schedule: YYYY-MM-DD HH:MM" in the section');
      else if (!ch.tz) problems.push('no time zone: write it in the field ("YYYY-MM-DD HH:MM (Area/City)"), add "- Time zone: Area/City" to the piece record header or set schedule.timeZone in video-assistant.json');
    }
    if (ch.tz && !validTz(ch.tz)) problems.push(`unknown time zone: ${ch.tz} (write Area/City, such as Europe/London, or UTC)`);
    else if (!flags.now && ch.when && ch.tz) { try { wallToUtc(ch.when, ch.tz); } catch (e) { problems.push(e.message); } }
    if (key === 'youtube' && !ch.title) problems.push('missing "- Title:" in the YouTube section');
    if (key === 'youtube' && !ch.category && !String(process.env.BUFFER_YOUTUBE_CATEGORY || config.schedule?.youtubeCategory || '').trim()) problems.push('missing "- Category: <YouTube category id>" in the YouTube section (or set schedule.youtubeCategory in video-assistant.json)');
    // On Instagram the approved slides are the piece unless a video carries its name. Beside any other video nothing
    // says which of the two is approved, so the plan stops instead of choosing.
    const carousel = key === 'instagram' && slides.length && !ch.file && !namedVideo(dir, f.slug, key);
    const found = carousel ? null : findVideo(dir, f.slug, key, ch.file); const v = found?.file ? found : null; const warnings = [];
    if (found?.problem) problems.push(found.problem);
    const goesWithout = (step, name) => `(if the user said the piece goes without one, mark step ${step} as [-] in the progress of ${RECORD}; if only this channel does, write "- ${label(name)}: ${label('none')}" in its section)`;
    if (ch.caption.trim()) { if (ch.noCaption) problems.push(`the section says "- ${label('Caption')}: ${label('none')}" and has a caption: leave only one`); }
    else if (ch.noCaption || f.noCaption) warnings.push('no caption: the post goes out without text');
    else if (!(story && v)) problems.push(`missing caption ${goesWithout(14, 'Caption')}`);
    let images = !found && slides.length ? slides : null;
    if (carousel) {
      const wrong = slideProblems(slides, f.slides); const channelNames = Object.values(CHANNELS).flatMap(c => c.suffixes);
      const loose = exportedVideos(dir).filter(x => !isNamed(x, f.slug, channelNames)).map(x => path.basename(x));
      if (loose.length) wrong.push(`${fileName('slides')}/ has a carousel and ${fileName('export')}/ a video without the name of the piece (${loose.join(', ')}): to publish the video, write it in "- ${label('File')}:" or name it ${f.slug}-instagram.mp4; to publish the carousel, take the video out of ${fileName('export')}/`);
      if (!f.slides) warnings.push(`${RECORD} does not say how many slides there are ("- ${label('Slides')}: ${slides.length}"): check that none is missing at the end`);
      if (wrong.length) problems.push(...wrong); else if (!story) images = carouselSlides(dir, slides);
    } else if (key === 'instagram' && slides.length) warnings.push(`${fileName('slides')}/ also has a carousel: what is scheduled is the video`);
    if (!found && !images) problems.push(`no video in ${fileName('export')}/ (expected ${f.slug}-${CHANNELS[key].suffixes[0]}.mp4) and no slides in ${fileName('slides')}/ (01.png…)`);
    else if (v?.warning) warnings.push(v.warning);
    if (v) { const a = compressedAudioCheck(dir, v.file); if (a.problem) problems.push(a.problem); if (a.warning) warnings.push(a.warning); }
    if (images && story) problems.push(`--type story: a Story takes a video, not slides. Without --type, ${fileName('slides')}/ goes as a carousel post`);
    if (images && key !== 'instagram') problems.push('a carousel is only scheduled on Instagram');
    if (images && ch.noAlt) warnings.push('no alternative text: whoever uses a screen reader will not know what the slides say');
    else if (images && ch.altTexts.length !== images.length) problems.push(`${ch.altTexts.length} alternative texts for ${images.length} slides: write one per slide, in their order, in a list under "- ${label('Alt text')}:" of the ${CHANNELS[key].label} section (or "- ${label('Alt text')}: ${label('none')}" if the user said they go without it)`);
    let cover = null; let video = v?.file;
    if (v && CHANNELS[key].coverFrame && !story) {
      const c = ch.noCover ? null : findCover(dir, key, ch.cover);
      if (!c && (ch.noCover || f.noCover)) warnings.push('no cover: the thumbnail will be the first frame of the video');
      else if (!c) problems.push(`missing ${fileName('cover-')}${key}.png or .jpg ${goesWithout(13, 'Cover')}`);
      else if (c.problem) problems.push(c.problem);
      else { if (c.warning) warnings.push(c.warning); cover = c.file; }
    }
    items.push({ key, ch, video, images, cover, problems, warnings });
  }
  return { f, items, skipped };
}

async function cmdPlan(dir, flags, execute) {
  const { f, items, skipped } = prepare(dir, flags);
  if (!items.length) { console.log(JSON.stringify({ piece: f.title, skipped }, null, 2)); die('no channels ready to schedule', 2); }
  const blocked = items.filter(i => i.problems.length);
  if (blocked.length) { console.log(JSON.stringify({ piece: f.title, problems: blocked.map(i => ({ channel: i.key, problems: i.problems })), skipped }, null, 2)); die('fix what is missing before continuing', 2); }
  // Room in every channel's queue, before any file is prepared or any channel is scheduled.
  if (!flags.now) {
    const full = [];
    for (const it of items) {
      const r = bufferCli(['queue', '--channel', it.key]); const q = r.objs.flat()[0];
      if (r.status !== 0 || !q) die(`Buffer did not give the ${it.key} queue (${r.stderr.split('\n').pop() || 'empty answer'}): nothing was prepared or scheduled on any channel`, r.status || 1);
      const [used, limit] = String(q.scheduled ?? '').split('/').map(Number);
      if (limit && used >= limit) full.push({ channel: it.key, queue: q.scheduled, posts: (q.posts || []).map(p => `${p.time} ${p.text}`) });
    }
    if (full.length) { console.log(JSON.stringify({ piece: f.title, full_queues: full, skipped }, null, 2)); die('a queue is full: nothing was prepared or scheduled on any channel', 2); }
  }
  const results = []; const made = new Map();
  for (const it of items) {
    let cv = null;
    if (it.cover) {
      // Channels with the same video and the same cover share a file, and so its upload.
      const k = `${it.video}|${it.cover}`;
      const shared = items.filter(x => x.cover && `${x.video}|${x.cover}` === k).length > 1;
      cv = made.get(k) || coverVideo(dir, f.slug, shared ? 'social' : it.key, it.video, it.cover);
      made.set(k, cv); it.video = cv.file;
    }
    const { args, texts } = channelArgs(dir, f, it.ch, { video: it.video, images: it.images }, flags);
    const mode = execute ? ['--yes'] : flags.check ? ['--check'] : [];
    const r = bufferCli([...args, ...mode]); for (const x of texts) fs.rmSync(x, { force: true });
    const plan = r.objs.find(o => o.plan)?.plan; const created = r.objs.find(o => o.created); const check = r.objs.find(o => o.check);
    const res = { channel: it.key, schedule: flags.now ? 'now' : `${it.ch.when} (${it.ch.tz})`, ...(it.images ? { slides: `${it.images.length} in ${path.relative(ROOT, path.dirname(it.images[0]))}/` } : { video: path.relative(ROOT, it.video) }), cover: it.cover ? path.relative(ROOT, it.cover) : null, frame0: cv ? path.relative(ROOT, cv.frame0) : null, warnings: [...it.warnings, ...(plan?.warnings || [])], plan, ...(check ? { check: check.check, server: check.server?.schedulingType } : {}), ...(r.status !== 0 ? { error: r.stderr.split('\n').pop() } : {}) };
    if (execute && created) {
      const tz = it.ch.tz || displayTz();
      const local = fmtLocal(created.dueAt || new Date().toISOString(), tz);
      // With --now the publishing time goes into Schedule, with its zone when the record has none.
      writeFields(f.file, it.key, { Status: `${label('scheduled')} (${local}, ${tz}).`, Buffer: created.id, ...(flags.now ? { Schedule: it.ch.tz ? local : `${local} (${tz})` } : {}) });
      Object.assign(res, { scheduled: true, id: created.id, publishing: created.schedulingType });
    }
    results.push(res);
    if (r.status !== 0) { console.log(JSON.stringify({ piece: f.title, results }, null, 2)); die(`${it.key} failed (code ${r.status}); the previous channels ${execute ? 'are already scheduled and recorded in ' + RECORD : 'passed the plan'}`, r.status); }
  }
  console.log(JSON.stringify({ piece: f.title, record: path.relative(ROOT, f.file), results, skipped }, null, 2));
  if (!execute) log(flags.check ? 'validated on the server with temporary drafts; nothing was scheduled' : 'rehearsal: nothing was sent. --check validates on the server; run --yes schedules');
}

async function cmdSync(arg, flags) {
  const dirs = arg ? [pieceDir(arg)] : ls(SOCIAL).filter(d => fs.existsSync(path.join(d, RECORD)));
  const report = []; let anySent = false;
  for (const dir of dirs) {
    const f = readPiece(dir);
    for (const ch of Object.values(f.channels)) {
      if (!ch.bufferId || !statusIs(ch.status, 'scheduled')) continue;
      // Display zone: the one recorded in "Status: scheduled (…, zone)" or the piece's zone.
      const tz = [(/,\s*([A-Za-z_]+(?:\/[A-Za-z_+-]+)+|UTC)\)/.exec(ch.status) || [])[1], ch.tz, f.tz].find(z => z && validTz(z));
      let p; try { p = await getPost(ch.bufferId); } catch (e) { report.push({ piece: f.title, channel: ch.key, id: ch.bufferId, status: 'not found in Buffer', detail: e.message.slice(0, 120) }); continue; }
      const row = { piece: f.title, channel: ch.key, id: p.id, status: p.status, time: fmtLocal(p.dueAt, tz), publishing: p.schedulingType };
      if (p.status === 'sent') {
        if (p.schedulingType === 'notification' && !p.externalLink) { row.note = 'notification sent to the phone; the real publication is done in the app and marked by hand'; report.push(row); continue; }
        const date = fmtLocal(p.sentAt || p.dueAt, tz).slice(0, 10); const link = p.externalLink ? p.externalLink.replace(/\/?$/, p.externalLink.includes('?') ? '' : '/') : '';
        row.link = link; row.published = date; anySent = true;
        if (flags.write) { writeFields(f.file, ch.key, { Status: `${label('published')} (${date}).`, Link: link }); row.record = 'updated'; }
      }
      if (p.status === 'error') {
        // A post that failed stays in Buffer with that status: the record says so, with the message, so it is not
        // taken for scheduled.
        row.error = p.error?.message;
        const date = fmtLocal(p.dueAt, tz).slice(0, 10);
        if (flags.write) { writeFields(f.file, ch.key, { Status: `${label('error in Buffer')} (${date}): ${(row.error || 'no detail').replace(/\s+/g, ' ').trim()} Reschedule with buffer post edit ${p.id} --at "YYYY-MM-DD HH:MM".` }); row.record = 'updated'; }
      }
      report.push(row);
    }
    if (flags.write && report.some(r => r.record && r.piece === f.title)) {
      const idx = path.join(SOCIAL, fileName('index.md')); const relPath = path.relative(SOCIAL, f.file);
      if (fs.existsSync(idx) && !fs.readFileSync(idx, 'utf8').includes(relPath)) log(`warning: ${relPath} is not in ${idx}; add its row`);
    }
  }
  console.log(JSON.stringify(report, null, 2));
  if (!report.length) log('no scheduled posts in the piece records');
  // For one piece, only the files its posts used; for all of them, the whole registry.
  const only = arg ? ['--posts', Object.values(readPiece(dirs[0]).channels).map(ch => ch.bufferId).filter(Boolean).join(',')] : [];
  if (flags.write && anySent) { const r = bufferCli(['media', 'cleanup', ...only, '--yes']); log(`media cleanup: ${JSON.stringify(r.objs.find(o => 'deleted' in o) || {})}`); }
  else if (!flags.write && report.some(r => r.status === 'sent')) log('repeat with --write to update the piece records and clean up the media');
}

// ---------- review: where each channel really is ----------
const RESULTS_AFTER = 7, RESULTS_UNTIL = 37; // days after publishing in which the results are asked for
// A line of results, with a note in parentheses after its name or without a dash: "7-day metrics (day 9): …".
const noted = (text, name) => (new RegExp(`^(?:- )?${literal(label(name))}(?: \\([^)\\n]*\\))?:[ \\t]*(.*)$`, 'mi').exec(text) || [])[1]?.trim() || '';
const start = (text) => text.normalize('NFC').replace(/\s+/g, ' ').trim().toLowerCase().slice(0, 80);
async function cmdReview(arg) {
  const pieces = arg ? [pieceDir(arg)] : ls(SOCIAL).filter(d => fs.statSync(d).isDirectory() && (fs.existsSync(path.join(d, RECORD)) || /^\d{4}-\d{2}-\d{2}-/.test(path.basename(d))));
  const rows = []; const open = []; const today = Date.now(); const lookThere = 'look for it in the account before counting it as pending';
  for (const dir of pieces) {
    const folder = path.basename(dir);
    if (!fs.existsSync(path.join(dir, RECORD))) { rows.push({ piece: folder, state: 'no record', note: `create ${RECORD}: its state is written nowhere` }); continue; }
    const f = readPiece(dir);
    for (const name of OTHER_NETWORKS) {
      const s = section(f.text, new RegExp(`^## ${name}\\s*$`, 'm')); const status = s && field(s.body, 'Status');
      if (status && !statusIs(status, 'published')) rows.push({ piece: folder, channel: name.toLowerCase(), record: status, state: 'not in Buffer', note: `this script does not read that network: ${lookThere}` });
    }
    for (const ch of Object.values(f.channels)) {
      if (!statusIs(ch.status, 'published')) { open.push({ folder, f, ch }); continue; }
      const date = /\d{4}-\d{2}-\d{2}/.exec(ch.status)?.[0]; const days = date ? Math.floor((today - Date.parse(date)) / 864e5) : -1;
      const missing = [/\d/.test(noted(ch.body, 'Metrics')) ? null : 'Metrics', noted(f.text, 'Decision') ? null : 'Decision'].filter(Boolean);
      if (days >= RESULTS_AFTER && days <= RESULTS_UNTIL && missing.length) rows.push({ piece: folder, channel: ch.key, record: ch.status, state: 'results due', note: `published ${days} days ago without ${missing.map(m => `"- ${label(m)}:"`).join(' and ')}` });
    }
  }
  // The posts of each network since the oldest open piece, sent or waiting. Buffer also has some it did not publish.
  const since = open.map(o => /^\d{4}-\d{2}-\d{2}/.exec(o.folder)?.[0]).filter(Boolean).sort()[0]; const LIMIT = 500; const posts = {};
  for (const key of new Set(open.map(o => o.ch.key))) {
    const ids = (await bufferChannels()).filter(c => c.service.toLowerCase() === key).map(c => c.id);
    posts[key] = ids.length ? await listPosts({ channelIds: ids, status: ['sent', 'sending', 'scheduled', 'error'], ...(since ? { dueAt: { start: `${since}T00:00:00.000Z` } } : {}) }, LIMIT) : [];
    if (posts[key].length === LIMIT) log(`warning: Buffer has more than ${LIMIT} ${key} posts since ${since}: review one piece at a time`);
  }
  for (const { folder, f, ch } of open) {
    const row = { piece: folder, channel: ch.key, record: ch.status || 'empty' }; rows.push(row);
    const tz = [ch.tz, f.tz].find(z => z && validTz(z)) || displayTz();
    // Without a Buffer id, or published another way, its caption tells the post: the same first words, since the piece began.
    const began = /^\d{4}-\d{2}-\d{2}/.exec(folder)?.[0] || ''; const words = start(ch.caption);
    const same = posts[ch.key].filter(p => words && start(p.text || '') === words && String(p.dueAt || p.sentAt) >= began);
    let p = posts[ch.key].find(x => x.id === ch.bufferId);
    if (!p && ch.bufferId) { try { p = await getPost(ch.bufferId); } catch (e) { if (!/not.?found/i.test(e.message)) throw e; } }
    // One that already went out counts over one that waits: the same piece published by hand and still in the queue.
    p = [p, ...same].filter(Boolean).sort((a, b) => (b.status === 'sent') - (a.status === 'sent'))[0];
    let due = null; try { due = p ? new Date(p.dueAt) : ch.when && ch.tz ? wallToUtc(ch.when, ch.tz) : null; } catch { /* plan explains a time that does not exist */ }
    if (p) row.id = p.id;
    if (due && !Number.isNaN(due.getTime())) row.time = `${fmtLocal(due, tz)} (${tz})`;
    const past = due && due.getTime() < today && p?.status !== 'sending';
    if (ch.link || (p?.status === 'sent' && (p.externalLink || p.schedulingType !== 'notification'))) Object.assign(row, { state: 'published', link: ch.link || p.externalLink || null, note: `it is already out: write "${label('published')} (YYYY-MM-DD)" and its link in ${RECORD}` });
    else if (p?.status === 'error') Object.assign(row, { state: 'error', note: p.error?.message || 'Buffer could not publish it' });
    else if (p?.status === 'sent') Object.assign(row, { state: 'past its time', note: `Buffer only sent the notification to finish it in the app: ${lookThere}` });
    else if (past) Object.assign(row, { state: 'past its time', note: `nothing in Buffer shows it published: ${lookThere}` });
    else if (p) row.state = 'scheduled';
    else Object.assign(row, { state: 'not in Buffer', note: lookThere });
  }
  console.log(JSON.stringify(rows, null, 2));
  const count = (state) => rows.filter(r => r.state === state).length; const behind = ['published', 'past its time', 'error'];
  log(rows.length ? [...behind, 'scheduled', 'not in Buffer', 'results due', 'no record'].filter(count).map(s => `${s}: ${count(s)}`).join(' · ') : 'every record is up to date');
  if (behind.some(count)) process.exitCode = 1;
}

const USAGE = `schedule: schedules an approved piece from social/<piece>/ in Buffer (see SKILL.md)
  schedule plan <piece> [--channels instagram,tiktok,youtube] [--type post|story] [--check] [--now]
  schedule run <piece> [--channels …] [--force] [--now] --yes
  schedule cover <piece> [--channel instagram|tiktok|youtube]
  schedule sync [<piece>] [--write]
  schedule review [<piece>]          where each channel really is, before counting it as pending (only reads)

Environment: BUFFER_API_KEY; the media goes to BUFFER_R2_BUCKET and BUFFER_R2_PUBLIC_URL (via curl or wrangler), to
  BLOB_READ_WRITE_TOKEN (with the vercel CLI) or, with neither, to Buffer itself; BUFFER_TIMEZONE (when piece.md sets no zone),
  BUFFER_SECONDARY_TIMEZONE, BUFFER_QUEUE_LIMIT, BUFFER_YOUTUBE_CATEGORY (when the YouTube section has no
  "- Category:"), BUFFER_STATE_DIR, WORKSPACE_ROOT (default: the folder with video-assistant.json), BUFFER_API_URL, BUFFER_ORGANIZATION.`;

// The options each command takes.
const OPTIONS = { plan: 'channels type ai force now check', run: 'channels type ai force now check yes', cover: 'channel', sync: 'write check', review: '' };

try {
  const { pos, flags } = parseArgs(process.argv.slice(2)); const cmd = pos[0];
  if (cmd in OPTIONS && !flags.help) checkOptions(cmd, flags, OPTIONS[cmd]);
  if (!cmd || cmd === 'help' || flags.help) { console.log(USAGE); }
  // Every command takes one piece at most. A word left over is usually the value of an on-off flag ("--yes maybe").
  else if (pos.length > 2) die(`unexpected "${pos[2]}": --yes and the other on-off flags take no value, or true or false`, 2);
  // --check rules over --yes and --write: run only validates, like plan, and sync only reads.
  else if (cmd === 'plan') await cmdPlan(pieceDir(pos[1] || die('missing the piece', 2)), flags, false);
  else if (cmd === 'run') { if (!flags.yes) die('run really schedules: add --yes after approval (or use plan to rehearse)', 2); await cmdPlan(pieceDir(pos[1] || die('missing the piece', 2)), flags, !flags.check); }
  else if (cmd === 'cover') {
    const dir = pieceDir(pos[1] || die('missing the piece', 2)); const f = readPiece(dir); const key = String(flags.channel === undefined || flags.channel === true ? 'instagram' : flags.channel).toLowerCase();
    if (!CHANNELS[key]) die(`unknown channel: ${key} (instagram, tiktok, youtube)`, 2);
    if (f.channels[key]?.noCover) die(`the ${CHANNELS[key].label} section says it goes without a cover`, 2);
    const v = findVideo(dir, f.slug, key, f.channels[key]?.file) || die(`no video in ${fileName('export')}/`, 2); const c = findCover(dir, key, f.channels[key]?.cover) || die(`no ${fileName('cover-')}${key}.png/jpg`, 2);
    if (v.problem || c.problem) die(v.problem || c.problem, 2);
    console.log(JSON.stringify({ ...coverVideo(dir, f.slug, key, v.file, c.file), warnings: [v.warning, c.warning].filter(Boolean) }, (k, val) => typeof val === 'string' && val.startsWith(ROOT) ? path.relative(ROOT, val) : val, 2));
  }
  else if (cmd === 'sync') await cmdSync(pos[1], { ...flags, write: flags.write && !flags.check });
  else if (cmd === 'review') await cmdReview(pos[1]);
  else die(`unknown command: ${cmd}\n${USAGE}`, 2);
} catch (e) { die(e.message, e.code); }
