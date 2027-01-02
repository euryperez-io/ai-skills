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
//       "published (date)" with the link and the time they went out, writes "error in Buffer (date): …" in the ones
//       that failed and deletes the uploaded copies of the published ones: with a piece, only the files of its posts.
//       It says of every copy that stays why, tries again the ones an earlier sync left, and exits with 1 when one
//       could not be deleted or Buffer did not answer for a post.
//   schedule review [<piece>]
//       Only reads. Says where each channel of the piece records really is, looking for it in Buffer: already
//       published, scheduled, past its time or not in Buffer; and which published ones owe their 7-day results. Exits
//       with 1 when a record is behind (published, past its time or failed).
//   schedule cleanup [<piece>] [--in <repository>,…] [--material] [--by-record] [--list] [--yes]
//       What the pieces of any worktree already out on every network, or discarded, no longer need, with its size: first the
//       tests and intermediates, and cleanup.materialAfterHours later the recordings, the project, the final video and what
//       cleanup.folders has of them. Only lists; --yes deletes it, for good and not to the trash. See "Clean up a finished piece" in SKILL.md.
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
// in a channel's section, only that channel. No line, one that is neither a yes nor a plain no, or a yes that nothing reads
// blocks it.
// Pieces live in <workspace>/social/.
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { getPost, postGone, listPosts, channels as bufferChannels, fmtLocal, wallToUtc, configuredTz, displayTz, parseArgs, checkOptions, WORKSPACE, configFile, config } from '../../buffer-api/scripts/buffer.mjs';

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
// The states of a channel, in the words of the workspace. With any other word the channel would be left out without saying why.
const STATES = ['draft', 'approved', 'scheduled', 'published', 'error in Buffer', 'discarded'];
function unknownState(status) {
  if (STATES.some(key => statusIs(status, key))) return null;
  const own = STATES.find(key => new RegExp(`^${literal(key)}(?=$|[\\s.,;:()])`, 'i').test(status));
  return own ? `"${own}" is written "${label(own)}" in this workspace`
    : `${status ? `"${status}"` : 'an empty status'} is none of the states of this workspace (${STATES.map(label).join(', ')})`;
}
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
const yes = (v) => statusIs(v || '', 'yes') || /^(yes|true)(?=$|[\s.,;:()])/i.test(v || '');
// Alone, or closed by a full stop with its reason after it: "no, only the voice" and "no (the voice is cloned)" are not a no.
const no = (v) => new RegExp(`^(${literal(fold(label('no')))}|no|false)\\s*(?=$|\\.)`, 'i').test(fold(v || ''));
const field = (body, name) => (new RegExp(`^- ${literal(label(name))}:[ \\t]*(.*)$`, 'mi').exec(body) || [])[1]?.trim() ?? null;
// The AI label, read whatever the bullet, the indent or the marks around it, in the plugin's words and in the workspace's ("IA" is
// also how a workspace that has not translated it may write it). A line that names AI and says yes in any other shape is not
// guessed: it blocks. So does a yes where nothing reads it, and a channel without any line: whether to label it is said, never supposed.
const AI = [...new Set([label('AI'), 'AI', 'IA'])].map(literal).join('|');
const AI_LINE = new RegExp(`^[ \\t]*(?:[-*+][ \\t]+)?(?:\\[[ x]\\][ \\t]+)?[*_\`]*(?:${AI})[*_\`]*[ \\t]*[:=](.*)$`, 'iu');
// "AI label: yes", "AI — yes", "| AI | yes |": AI, up to three words, and a yes. "AI on Instagram, TikTok and YouTube: yes", "AI (Veo 3): yes":
// up to twelve words or figures when a colon, a dash, a cell or a question mark comes before the yes, since a sentence can also end in one.
// Each is looked for on its own: in a line that names AI twice, what one finds first may not be the yes the other finds.
const AI_LOOSE = ['(?:[^\\p{L}\\p{N}]+\\p{L}+){0,3}?', '(?:[^\\p{L}\\p{N}]+[\\p{L}\\p{N}]+){1,12}?(?=[^\\p{L}\\p{N}]*(?:[:=|?—–]|\\s-+\\s))'].map(between =>
  new RegExp(`(?<![\\p{L}\\p{N}])(?:${AI})(?![\\p{L}\\p{N}])${between}([^\\p{L}\\p{N}]+)(${[...new Set([label('yes'), fold(label('yes')), 'yes', 'true'])].map(literal).join('|')})(?![\\p{L}\\p{N}])(.*)$`, 'iu'));
// With more words after it, it is a yes only behind a colon ("AI sí puede…" is a sentence), and never without its accent ("si" is "if").
const looseYes = (line) => AI_LOOSE.some(re => { const m = re.exec(line); return !!m && (!/^\s+[\p{L}\p{N}]/u.test(m[3]) || (/[:=]/.test(m[1]) && (m[2].toLowerCase() === label('yes').toLowerCase() || m[2].toLowerCase() !== fold(label('yes')).toLowerCase()))); });
const AI_NAMED = new RegExp(`^[^:=]*(?<![\\p{L}\\p{N}])(?:${AI})(?![\\p{L}\\p{N}])`, 'iu');
const AI_FIRST = new RegExp(`^\\s*(?:(?:\\d+[.)]|[-*+])\\s+)?[^\\p{L}\\p{N}]*(?:${AI})(?![\\p{L}\\p{N}])`, 'iu');
const FENCED = /^[ \t]*(`{3,}|~{3,})(?![`~])[^\n]*\n[\s\S]*?^[ \t]*\1[`~]*[ \t]*$/gm;
function aiLines(text) {
  // A caption may talk about AI, or hold a "## " line, and what is commented out is not said.
  const blank = (block) => block.replace(/[^\n]/g, ' '); const outside = text.replace(FENCED, blank).replace(/^[ \t]*<!--[\s\S]*?-->/gm, blank).split('\n');
  const title = outside.findIndex(l => /^# /.test(l));
  const described = new Set(Object.values(CHANNELS).flatMap(c => { const s = section(text, c.heading); return s ? altTexts(text, s).lines : []; }));
  let heading = null; const found = [];
  text.split('\n').forEach((raw, i) => {
    if (/^## /.test(outside[i])) heading = outside[i];
    const line = raw.trimEnd(); const quoted = !outside[i].trim();
    const said = AI_LINE.exec(line)?.[1].replace(/^[\s*_`]+|[\s*_`]+$/g, ''); const loose = said === undefined && !quoted && looseYes(line);
    if (said === undefined && !loose) return;
    // What talks about AI without being its label, told by its place and never by its shape: a caption, the title of the record, an
    // alternative text of a channel's list (unless it starts with AI, as a label would) or a field that names AI after its own name.
    const talk = quoted || (loose && ((i === title && !heading) || (described.has(i + 1) && !AI_FIRST.test(line)) || !AI_NAMED.test(line)));
    found.push({ at: `line ${i + 1} of ${RECORD}, "${line.trim()}",`, heading, quoted, talk, loose, yes: !loose && yes(said), no: !loose && no(said) });
  });
  return found;
}
const [AI_YES, AI_NO] = ['yes', 'no'].map(key => `"- ${label('AI')}: ${label(key)}"`);
const OWN_SECTION = [...Object.values(CHANNELS).map(c => c.heading), new RegExp(`^## (${OTHER_NETWORKS.join('|')})\\b`)];
// The label of the header (without heading) or of a channel's section, and what keeps the piece from going out until it is clear.
function aiMark(text, heading) {
  const lines = aiLines(text); const inHeader = (l) => !l.heading; const inPlace = heading ? (l) => !!l.heading && heading.test(l.heading) : inHeader;
  const here = lines.filter(l => !l.quoted && inPlace(l)); const read = lines.filter(l => !l.quoted && (inPlace(l) || inHeader(l)));
  const marked = read.some(l => l.yes); const refused = read.some(l => l.no);
  const problems = here.filter(l => !l.yes && !l.no && !l.loose).map(l =>
    `${l.at} is neither a yes nor a plain no, so nothing tells whether the platforms have to label it as made with AI: write ${AI_YES} or ${AI_NO}, with any reason after a full stop`);
  // A plain no settles what only talks about AI, never a line that names the label and says yes.
  const open = (l) => !marked && !(refused && l.talk);
  problems.push(...here.filter(l => l.loose && open(l)).map(l => refused
    ? `${l.at} says yes about AI and there is also a ${AI_NO}: leave only what is true, as ${AI_YES} or ${AI_NO}`
    : `${l.at} says yes about AI, but not as the label that is read: write ${AI_YES} or ${AI_NO}${heading ? '' : ' in the header, before the first "## "'}`));
  // In a code block, or in a section that is not a network's.
  const unread = (l) => (l.yes || l.loose) && (inPlace(l) || inHeader(l) ? l.quoted : !OWN_SECTION.some(re => re.test(l.heading)));
  if (heading) problems.push(...lines.filter(l => unread(l) && open(l)).map(l =>
    `${l.at} says yes about AI where nothing reads it: write ${AI_YES} or ${AI_NO} in the header, before the first "## ", or in the channel's section`));
  // What the no settles is still named in the plan: a label written inside a title or an alternative text would be one of these.
  const settled = marked ? [] : here.filter(l => l.loose && !open(l)).map(l => `${l.at} says yes about AI and goes out without the label, because of ${AI_NO}: check that it only talks about it`);
  return { ai: here.some(l => l.yes), aiSaid: marked || refused, aiProblems: problems, aiWarnings: settled };
}
// An alternative text still to be written, as the whole text: only marks, a placeholder in <> or [] or a word that says so.
const UNWRITTEN = [
  /^(<[^<>]*>|\[[^\]]*\]|none|ningun[oa]?|no|n\/?a|no aplica|not applicable|no lleva|(no|sin|without) (alt text|alternative text|texto alternativo)|missing|falta|dato pendiente|to ?do|tbd|pending|pendiente|(to be|por) (defined|written|definir|escribir)|pendiente de (definir|escribir|redactar|hacer|aprobar|revisar))?[^\p{L}\p{N}]*$/iu,
  /^(TODO|TBD)\s*:/,
];
// On the line itself, also what announces the texts or says how they go. A description it takes for a note goes in the list,
// where only what is still to be written is refused.
const NOTE = [
  ...UNWRITTEN, /^[([<].*[)\]>]\.?$/, /(:|\.\.\.|…)$/, /^(TODO|TBD)\b/, /^(pending|pendiente)( approval| de \w+)[^\p{L}\p{N}]*$/iu,
  /\b(one|an?|una?|uno)( (text|line|description|texto|linea|frase|descripcion))? (per|for (each|every)|por|para)( cada)? (slide|image|photo|picture|lamina|imagen|foto|diapositiva)\b/i,
  /\b(in (their|its)|en su) order?n?\b/i, /\b(list|texts) below\b|\b(lista|textos) de (abajo|debajo)\b/i, /^(see|ver) .*\b(list|lista|below|abajo|debajo)\b/i,
];
const looksLike = (patterns, text) => patterns.some(re => re.test(fold(text)));
const isField = (line) => [...['Status', 'Schedule', 'File', 'Cover', 'Buffer', 'Link', 'AI', 'Title', 'Category', 'Privacy', 'Caption', 'Slides', 'Metrics'].map(label), ...Object.values(config.fields || {})]
  .some(name => line.toLowerCase().startsWith(`- ${String(name).toLowerCase()}:`));
// The alternative texts of the images, one per image and in their order: the list under "- Alt text:", numbered or not, or,
// without a list, what follows it on its line. Both can go on, indented, on the next lines. `line` is the one of the record,
// `lines` those the list takes, and `blank` has the texts of the list that are not written.
function altTexts(text, { start: from, body }) {
  const m = new RegExp(`^(- )?${literal(label('Alt text'))}:[ \\t]*(.*)$`, 'mi').exec(body); if (!m) return { listed: false, texts: [], lines: [] };
  const at = text.slice(0, from + m.index).split('\n').length; const list = [], lines = []; let behind = m[2].trim(), apart = !behind;
  for (const [i, line] of body.slice(m.index + m[0].length + 1).split('\n').entries()) {
    const item = isField(line) ? null : /^(\s*)(\d+[.)]|[-*])(?:\s+(.*))?$/.exec(line);
    if (item && (item[1] || !m[1] || /\d/.test(item[2]))) { list.push({ line: at + i + 1, text: (item[3] || '').trim() }); lines.push(at + i + 1); }
    else if (!item && /^\s+\S/.test(line) && list.length) { list.at(-1).text = `${list.at(-1).text} ${line.trim()}`.trim(); lines.push(at + i + 1); }
    else if (!item && /^\s+\S/.test(line) && !apart) behind += ` ${line.trim()}`;
    else if (list.length || line.trim()) break;
    else apart = true;
  }
  return { listed: !!list.length, texts: list.length ? list.map(x => x.text) : behind ? [behind] : [], blank: list.filter(x => looksLike(UNWRITTEN, x.text)), behind, line: at, lines, says: m[0].trim() };
}
// What keeps the alternative texts of a channel from being sent with these many images.
function altProblems({ key, alt, noAlt }, images) {
  const name = `"- ${label('Alt text')}:"`; const without = `or "- ${label('Alt text')}: ${label('none')}" if the user said they go without it`;
  if (noAlt) return alt.listed ? [`line ${alt.line} of ${RECORD} says "${alt.says}" and has a list below: leave only one`] : [];
  if (alt.behind && !alt.listed && looksLike(NOTE, alt.behind)) return [`line ${alt.line} of ${RECORD}, "${alt.says}", looks like a note and would be published as the alternative text: write what each image shows in a list below that line, one per image and in their order ("  1. …"), ${without}`];
  const problems = [];
  if (alt.blank?.length) problems.push(`alternative texts of ${RECORD} still to be written, which would be published as they are: ${alt.blank.map(x => `line ${x.line} ("${x.text}")`).join(', ')}: write what each image shows, ${without}`);
  if (alt.texts.length !== images) problems.push(`${alt.texts.length} alternative texts for ${images} slides: write one per slide, in their order, in a list under ${name} of the ${CHANNELS[key].label} section (${without})`);
  return problems;
}
function readChannel(text, key, pieceTz, heading = CHANNELS[key].heading) {
  const s = section(text, heading); if (!s) return null;
  const cap = new RegExp(literal(label('Caption')) + /:\s*\n```[^\n]*\n([\s\S]*?)\n```/.source, 'm').exec(s.body);
  const sched = field(s.body, 'Schedule');
  let when = null, tz = pieceTz;
  // Whatever follows the time is its zone, whole: one that is not valid blocks the channel instead of leaving the piece's.
  if (sched) { const m = /^(\d{4}-\d{2}-\d{2}[ T]\d{1,2}:\d{2})(?!\d)\s*(.*)$/.exec(sched); if (m) { when = m[1]; tz = m[2].replace(/^\((.*)\)$/, '$1').trim() || pieceTz; } }
  // "- Cover: none", "- Caption: none" and "- Alt text: none": the user said this channel goes without them.
  const without = (name) => statusIs(field(s.body, name) || '', 'none'); const alt = altTexts(text, s);
  return { key, noCover: without('Cover'), noCaption: without('Caption'), noAlt: statusIs(alt.behind || '', 'none'), alt, altTexts: alt.texts, body: s.body, status: field(s.body, 'Status') || '', schedule: sched, when, tz, title: field(s.body, 'Title'), privacy: field(s.body, 'Privacy'), category: field(s.body, 'Category'), file: field(s.body, 'File'), cover: field(s.body, 'Cover'), bufferId: (field(s.body, 'Buffer') || '').split(/\s/)[0] || null, link: field(s.body, 'Link'), ...aiMark(text, heading), caption: cap ? cap[1] : '' };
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
  return { file, text, noCover: skips(13), noCaption: skips(14), slides: Number(/^\d+/.exec(field(text, 'Slides') || '')?.[0] || 0), title: (/^# (.+)$/m.exec(text) || [])[1] || slug, slug, tz: pieceTz, channels, ...aiMark(text, null) };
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
    if (!isApproved(ch.status)) { skipped.push({ channel: key, reason: `status "${ch.status || 'empty'}": ${ch.status && unknownState(ch.status) ? `${unknownState(ch.status)}; ` : ''}only "${label('approved')}", with at most its date after it, is scheduled` }); continue; }
    if (ch.bufferId && !flags.force) { skipped.push({ channel: key, reason: `already has a Buffer post (${ch.bufferId}); use --force to create another` }); continue; }
    const problems = []; const story = key === 'instagram' && /^story$/i.test(flags.type);
    if (!flags.now) {
      if (!ch.when) problems.push('missing "- Schedule: YYYY-MM-DD HH:MM" in the section');
      else if (!ch.tz) problems.push('no time zone: write it in the field ("YYYY-MM-DD HH:MM (Area/City)"), add "- Time zone: Area/City" to the piece record header or set schedule.timeZone in video-assistant.json');
    }
    if (ch.tz && !validTz(ch.tz)) problems.push(`unknown time zone: ${ch.tz} (write Area/City, such as Europe/London, or UTC)`);
    else if (!flags.now && ch.when && ch.tz) { try { wallToUtc(ch.when, ch.tz); } catch (e) { problems.push(e.message); } }
    problems.push(...f.aiProblems, ...ch.aiProblems);
    if (key === 'youtube' && !ch.title) problems.push('missing "- Title:" in the YouTube section');
    if (key === 'youtube' && !ch.category && !String(process.env.BUFFER_YOUTUBE_CATEGORY || config.schedule?.youtubeCategory || '').trim()) problems.push('missing "- Category: <YouTube category id>" in the YouTube section (or set schedule.youtubeCategory in video-assistant.json)');
    // On Instagram the approved slides are the piece unless a video carries its name. Beside any other video nothing
    // says which of the two is approved, so the plan stops instead of choosing.
    const carousel = key === 'instagram' && slides.length && !ch.file && !namedVideo(dir, f.slug, key);
    const found = carousel ? null : findVideo(dir, f.slug, key, ch.file); const v = found?.file ? found : null; const warnings = [];
    if (!flags.ai && !f.ai && !ch.ai) warnings.push(...f.aiWarnings, ...ch.aiWarnings);
    if (!ch.aiSaid && !flags.ai && !f.aiProblems.length && !ch.aiProblems.length) problems.push(`no "- ${label('AI')}:" line in the header, before the first "## ", or in this section: write ${AI_YES} or ${AI_NO}`);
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
    if (images) problems.push(...altProblems(ch, images.length));
    if (images && ch.noAlt) warnings.push('no alternative text: whoever uses a screen reader will not know what the slides say');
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
      // With --now the publishing time goes into Schedule, always with its zone.
      writeFields(f.file, it.key, { Status: `${label('scheduled')} (${local}, ${tz}).`, Buffer: created.id, ...(flags.now ? { Schedule: `${local} (${tz})` } : {}) });
      Object.assign(res, { scheduled: true, id: created.id, publishing: created.schedulingType });
    }
    results.push(res);
    if (r.status !== 0) { console.log(JSON.stringify({ piece: f.title, results }, null, 2)); die(`${it.key} failed (code ${r.status}); the previous channels ${execute ? 'are already scheduled and recorded in ' + RECORD : 'passed the plan'}`, r.status); }
  }
  console.log(JSON.stringify({ piece: f.title, record: path.relative(ROOT, f.file), results, skipped }, null, 2));
  if (!execute) log(flags.check ? 'validated on the server with temporary drafts; nothing was scheduled' : 'rehearsal: nothing was sent. --check validates on the server; run --yes schedules');
}

// Deletes the uploaded copies of what is published, and says of each one that stays why. With posts sent just now: for one
// piece, the files its posts used; for all of them, the whole registry. Without them, the copies an earlier sync left.
// "gone" are the posts that Buffer no longer has and their record gives as scheduled, and "waiting", the reason of each
// post that is not out. Returns what failed, for the caller to say it.
function deleteCopies(dirs, onePiece, sent, gone, waiting) {
  const failures = []; const lastLine = (r) => r.stderr.split('\n').pop() || `buffer exited with ${r.status}`;
  const list = bufferCli(['media', 'list']); const registry = list.objs.find(o => o.blobs);
  if (!registry) return [`no copy was deleted: the registry of uploaded media cannot be read (${lastLine(list)})`];
  const hasCopy = (id) => registry.blobs.some(b => b.postIds.includes(id));
  const channels = dirs.flatMap(dir => Object.values(readPiece(dir).channels)).filter(ch => ch.bufferId);
  const left = channels.filter(ch => statusIs(ch.status, 'published') && hasCopy(ch.bufferId)).map(ch => ch.bufferId);
  for (const ch of channels) if (statusIs(ch.status, 'error in Buffer')) waiting[ch.bufferId] = 'its record says that its post failed in Buffer: it can be rescheduled';
  for (const id of sent.filter(x => !hasCopy(x))) log(`no copy of post ${id} in ${registry.registry}: nothing to delete, unless it was scheduled from another folder with its own registry`);
  const named = new Set(); const ids = (name, list) => list.length ? [name, list.join(',')] : [];
  if (sent.length || left.length) {
    const posts = !sent.length ? left : onePiece ? channels.map(ch => ch.bufferId) : [];
    const r = bufferCli(['media', 'cleanup', ...ids('--posts', posts), ...ids('--published', left), ...ids('--scheduled', gone), '--yes']);
    const done = r.objs.find(o => 'deleted' in o);
    for (const c of r.objs.find(Array.isArray) || []) {
      named.add(c.url); if (!c.action.startsWith('keep')) continue;
      const kept = `copy kept: ${c.url}: ${c.action}${c.post_status ? `, its posts are ${c.post_status}` : ''}`;
      if (/\bunknown \(/.test(c.post_status)) failures.push(kept); else log(kept);
    }
    if (done) log(`media cleanup: ${JSON.stringify({ deleted: done.deleted })}`); else failures.push(`no copy was deleted: ${lastLine(r)}`);
    for (const c of done?.failed || []) failures.push(`copy not deleted: ${c.url}: ${c.reason}`);
  }
  for (const b of registry.blobs) { const id = b.postIds.find(x => waiting[x]); if (id && !named.has(b.url)) log(`copy kept: ${b.url}: ${waiting[id]}`); }
  return failures;
}

async function cmdSync(arg, flags) {
  const dirs = arg ? [pieceDir(arg)] : ls(SOCIAL).filter(d => fs.existsSync(path.join(d, RECORD)));
  const report = []; const sent = []; const gone = []; const waiting = {};
  for (const dir of dirs) {
    const f = readPiece(dir);
    for (const ch of Object.values(f.channels)) {
      // A post whose record cannot be read would never be marked as published.
      const unknown = ch.bufferId && unknownState(ch.status);
      if (unknown) { report.push({ piece: f.title, channel: ch.key, id: ch.bufferId, status: 'not checked', note: `${unknown}: correct "- ${label('Status')}:" in ${path.relative(ROOT, f.file)}` }); continue; }
      if (!ch.bufferId || !statusIs(ch.status, 'scheduled')) continue;
      // Display zone: the one recorded in "Status: scheduled (…, zone)" or the piece's zone.
      const tz = [(/,\s*([A-Za-z_]+(?:\/[A-Za-z_+-]+)+|UTC)\)/.exec(ch.status) || [])[1], ch.tz, f.tz].find(z => z && validTz(z));
      let p; try { p = await getPost(ch.bufferId); } catch (e) {
        const detail = e.message.slice(0, 120); if (postGone(e)) gone.push(ch.bufferId);
        report.push({ piece: f.title, channel: ch.key, id: ch.bufferId, status: postGone(e) ? 'not found in Buffer' : 'Buffer did not answer', detail });
        waiting[ch.bufferId] = postGone(e) ? 'Buffer no longer has its post: schedule it again or correct its record' : `Buffer did not say where its post is: ${detail}`;
        continue;
      }
      const row = { piece: f.title, channel: ch.key, id: p.id, status: p.status, time: fmtLocal(p.dueAt, tz), publishing: p.schedulingType };
      if (p.status === 'sent') {
        if (p.schedulingType === 'notification' && !p.externalLink) { row.note = 'notification sent to the phone; the real publication is done in the app and marked by hand'; waiting[p.id] = 'the phone was only notified: mark the channel as published in its record once it is out'; report.push(row); continue; }
        const date = fmtLocal(p.sentAt || p.dueAt, tz).slice(0, 10); const link = p.externalLink ? p.externalLink.replace(/\/?$/, p.externalLink.includes('?') ? '' : '/') : '';
        row.link = link; row.published = date; sent.push(p.id);
        // The hour of the plan is not the one it went out at: only Buffer's own goes in the record.
        if (p.sentAt) row.published_at = `${fmtLocal(p.sentAt, tz)} (${tz || displayTz()})`;
        if (flags.write) { writeFields(f.file, ch.key, { Status: `${label('published')} (${date}).`, ...(p.sentAt ? { 'Published at': row.published_at } : {}), Link: link }); row.record = 'updated'; }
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
  if (!flags.write && report.some(r => r.status === 'sent')) log('repeat with --write to update the piece records and clean up the media');
  // What failed goes last, where whoever reads only the end of a log finds it.
  const failures = flags.write ? deleteCopies(dirs, !!arg, sent, gone, waiting) : [];
  const unread = report.filter(r => r.status === 'not checked').length; if (unread) failures.push(`${unread} not checked: the status in the record is none of this workspace's`);
  const silent = report.filter(r => r.status === 'Buffer did not answer'); if (silent.length) failures.push(`${silent.length} not checked: Buffer did not answer: ${silent[0].detail}`);
  for (const f of failures) log(f);
  if (failures.length) process.exitCode = 1;
}

// ---------- review: where each channel really is ----------
const RESULTS_AFTER = 7, RESULTS_UNTIL = 37; // days after publishing in which the results are asked for
// A line of results, with a note in parentheses after its name or without a dash: "7-day metrics (day 9): …".
const noted = (text, name) => (new RegExp(`^(?:- )?${literal(label(name))}(?: \\([^)\\n]*\\))?:[ \\t]*(.*)$`, 'mi').exec(text) || [])[1]?.trim() || '';
// The posts of these networks since a day, sent or waiting. Buffer also has some it did not publish.
async function postsSince(keys, since, status = ['sent', 'sending', 'scheduled', 'error']) {
  const LIMIT = 500; const posts = {};
  for (const key of new Set(keys)) {
    const ids = (await bufferChannels()).filter(c => c.service.toLowerCase() === key).map(c => c.id);
    posts[key] = ids.length ? await listPosts({ channelIds: ids, status, ...(since ? { dueAt: { start: `${since}T00:00:00.000Z` } } : {}) }, LIMIT) : [];
    if (posts[key].length === LIMIT) log(`warning: Buffer has more than ${LIMIT} ${key} posts since ${since}: ask for one piece at a time`);
  }
  return posts;
}
const beganOn = (folder) => /^\d{4}-\d{2}-\d{2}/.exec(folder)?.[0] || '';
// The post of a channel. Without a Buffer id, or published another way, its caption tells it: the same first words, since
// the piece began. One that already went out counts over one that waits: published by hand and still in the queue.
async function postOf(folder, ch, posts) {
  const words = start(ch.caption); const same = posts.filter(p => words && start(p.text || '') === words && String(p.dueAt || p.sentAt) >= beganOn(folder));
  let p = posts.find(x => x.id === ch.bufferId);
  if (!p && ch.bufferId) { try { p = await getPost(ch.bufferId); } catch (e) { if (!postGone(e)) throw e; } }
  return [p, ...same].filter(Boolean).sort((a, b) => (b.status === 'sent') - (a.status === 'sent'))[0];
}
const wentOut = (p) => p?.status === 'sent' && !!(p.externalLink || p.schedulingType !== 'notification');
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
  const posts = await postsSince(open.map(o => o.ch.key), open.map(o => beganOn(o.folder)).filter(Boolean).sort()[0]);
  for (const { folder, f, ch } of open) {
    const row = { piece: folder, channel: ch.key, record: ch.status || 'empty' }; rows.push(row);
    const tz = [ch.tz, f.tz].find(z => z && validTz(z)) || displayTz();
    const p = await postOf(folder, ch, posts[ch.key]);
    let due = null; try { due = p ? new Date(p.dueAt) : ch.when && ch.tz ? wallToUtc(ch.when, ch.tz) : null; } catch { /* plan explains a time that does not exist */ }
    if (p) row.id = p.id;
    if (due && !Number.isNaN(due.getTime())) row.time = `${fmtLocal(due, tz)} (${tz})`;
    const past = due && due.getTime() < today && p?.status !== 'sending';
    if (ch.link || wentOut(p)) Object.assign(row, { state: 'published', link: ch.link || p.externalLink || null, note: `it is already out: write "${label('published')} (YYYY-MM-DD)" and its link in ${RECORD}` });
    else if (p?.status === 'error') Object.assign(row, { state: 'error', note: p.error?.message || 'Buffer could not publish it' });
    else if (p?.status === 'sent') Object.assign(row, { state: 'past its time', note: `Buffer only sent the notification to finish it in the app: ${lookThere}` });
    else if (past) Object.assign(row, { state: 'past its time', note: `nothing in Buffer shows it published: ${lookThere}` });
    else if (p) row.state = 'scheduled';
    else Object.assign(row, { state: 'not in Buffer', note: lookThere });
    if (ch.status && unknownState(ch.status)) row.note = [unknownState(ch.status), row.note].filter(Boolean).join('; ');
  }
  console.log(JSON.stringify(rows, null, 2));
  const count = (state) => rows.filter(r => r.state === state).length; const behind = ['published', 'past its time', 'error'];
  log(rows.length ? [...behind, 'scheduled', 'not in Buffer', 'results due', 'no record'].filter(count).map(s => `${s}: ${count(s)}`).join(' · ') : 'every record is up to date');
  if (behind.some(count)) process.exitCode = 1;
}

// ---------- cleanup: what a finished piece no longer needs ----------
const IMAGE = /\.(png|jpe?g|webp|avif|gif|heic|tiff?|svg|pdf)$/i; // a PDF too: a carousel for LinkedIn is one
const MEDIA = /\.(mp4|mov|m4v|mkv|webm|avi|wav|mp3|m4a|aac|flac|ogg|png|jpe?g|webp|gif|heic|tiff?|exr|hdr|psd)$/i;
const git = (dir, ...args) => spawnSync('git', ['-C', dir, '-c', 'core.quotePath=false', ...args], { encoding: 'utf8', maxBuffer: 256e6, env: { ...process.env, LC_ALL: 'C' } });
const fromHome = (dir) => dir.replace(/^~(?=\/|$)/, os.homedir());
const isFolder = (dir) => !!fs.lstatSync(dir, { throwIfNoEntry: false })?.isDirectory();
const withoutDay = (piece) => piece.replace(/^\d{4}-\d{2}-\d{2}-/, '');
const dayIn = (text) => /\d{4}-\d{2}-\d{2}/.exec(text)?.[0] || null;
const inside = (file, folder) => file === folder || file.startsWith(folder + path.sep);
function* walk(dir, rel = '') {
  for (const e of fs.readdirSync(path.join(dir, rel), { withFileTypes: true })) {
    const own = path.join(rel, e.name);
    if (e.isDirectory()) yield* walk(dir, own); else yield own; // a link is a file: what it leads to is not followed
  }
}
function cleanupSettings() {
  const { materialAfterHours: hours = null, since = null, folders = [], ignoreSections = [] } = config.cleanup || {};
  if (hours !== null && !(Number.isFinite(hours) && hours >= 0)) throw new Error(`${configFile}: cleanup.materialAfterHours is a number of hours`);
  if (since !== null && !/^\d{4}-\d{2}-\d{2}$/.test(since)) throw new Error(`${configFile}: cleanup.since is a date, YYYY-MM-DD`);
  const list = (value) => Array.isArray(value) && value.every(x => typeof x === 'string' && x.trim());
  if (!list(folders)) throw new Error(`${configFile}: cleanup.folders is a list of folders`);
  if (!list(ignoreSections)) throw new Error(`${configFile}: cleanup.ignoreSections is a list of headings`);
  return { hours, since, folders, ignored: ignoreSections.map(sameHeading) };
}
// The workspace in every checkout of its repository, and of the ones --in names: a piece leaves files where it was made.
// `gone` has the worktrees git lists whose folder is not there. One that cannot be read stops everything.
function checkouts(others) {
  const top = git(ROOT, 'rev-parse', '--show-toplevel'); const sub = top.status === 0 ? path.relative(top.stdout.trim(), fs.realpathSync(ROOT)) : '';
  const found = new Set([fs.realpathSync(ROOT)]), gone = new Set();
  for (const repo of [ROOT, ...others]) {
    const r = git(repo, 'worktree', 'list', '--porcelain');
    if (r.status !== 0) { if (repo === ROOT) continue; die(`--in ${repo}: it is not a git repository`, 2); }
    for (const m of r.stdout.matchAll(/^worktree (.+)$/gm)) {
      let there; try { there = fs.statSync(m[1], { throwIfNoEntry: false }) && fs.readdirSync(m[1]); } catch (e) { die(`the worktree ${m[1]} cannot be read, and it may have the record of a piece: ${e.message}`); }
      if (!there) { gone.add(m[1]); continue; }
      const dir = path.join(m[1], sub); if (fs.existsSync(path.join(dir, fileName('social')))) found.add(fs.realpathSync(dir));
    }
  }
  return { dirs: [...found], gone: [...gone] };
}
// Every network of a record, with its section: the ones this script schedules and the others.
const networksOf = (f) => [...Object.entries(f.channels), ...OTHER_NETWORKS.map(n => [n.toLowerCase(), readChannel(f.text, n.toLowerCase(), f.tz, new RegExp(`^## ${n}\\s*$`, 'm'))]).filter(([, ch]) => ch)];
const inBuffer = (network) => network === 'x' ? 'twitter' : network;
const sameHeading = (heading) => fold(heading).trim().toLowerCase();
const NETWORK = /(?<![\p{L}\p{N}])(instagram|tik ?tok|you ?tube|shorts|linked ?in|facebook|threads|twitter|bluesky|mastodon|pinterest|snapchat|whatsapp|telegram|reddit|twitch)(?![\p{L}\p{N}])/iu;
// The headings of a record that may be a network and that nothing here reads: several networks in one, a network it does not
// know, the second section of the same one, and any other section with its own status. The ones of cleanup.ignoreSections are none.
function unreadIn(text, ignored) {
  const read = new Set(); const unread = [];
  for (const part of text.split(/^(?=#{2,6} )/m)) {
    const m = /^(#{2,6}) (.*)/.exec(part); if (!m) continue;
    const line = `${m[1]} ${m[2]}`; const heading = m[2].trim(); if (ignored.includes(sameHeading(heading))) continue;
    const network = Object.keys(CHANNELS).find(k => CHANNELS[k].heading.test(line)) || OTHER_NETWORKS.find(n => line.trimEnd() === `## ${n}`);
    if (network && !read.has(network)) read.add(network);
    else if (field(part, 'Status') !== null || (m[1] === '##' && NETWORK.test(heading))) unread.push(heading);
  }
  return unread;
}
// A piece as every checkout tells it: its records, this checkout's first and then the last one changed, and for each
// network what each of them says. A network, a publication or a "Keep: yes" written in only one of them also counts, and so
// does a section that cannot be read.
function pieceIn(piece, folders, ignored) {
  const isHere = (dir) => path.dirname(path.dirname(dir)) === fs.realpathSync(ROOT); const changed = (dir) => fs.statSync(path.join(dir, RECORD)).mtimeMs;
  const records = [...folders].sort((a, b) => isHere(b) - isHere(a) || changed(b) - changed(a)).map(dir => ({ ...readPiece(dir), dir })); const { tz } = records[0];
  const networks = new Map();
  for (const r of records) for (const [name, ch] of networksOf(r)) {
    const said = networks.get(name) || []; networks.set(name, said);
    if (!said.some(x => ['status', 'link', 'bufferId', 'caption'].every(k => x[k] === ch[k]))) said.push({ ...ch, from: r.dir });
  }
  const unread = new Map(); for (const r of records) for (const heading of unreadIn(r.text, ignored)) if (!unread.has(heading)) unread.set(heading, r.dir);
  return { piece, records, networks, unread, zone: tz && validTz(tz) ? tz : displayTz() };
}
// Where each network of a piece is: `out` with the instant and the day it went out, `discarded` with its day, or what it
// waits for. The hour is Buffer's; the record only has the day, which counts until it ends. A network this script
// schedules is out only when Buffer says so; another one, also when a record has its date and its link. It is discarded only
// when every copy of the record that has it says so.
const isDropped = (ch) => statusIs(ch.status, 'discarded');
async function whereItIs({ piece, records, networks, unread, zone }, posts, byRecord) {
  const states = []; const asks = !!process.env.BUFFER_API_KEY; const recordOf = (dir) => path.join(dir, RECORD);
  const ended = (day) => { try { return wallToUtc(`${day} 23:59`, zone, false).getTime(); } catch { return null; } };
  for (const [name, said] of networks) {
    const { status, from } = said[0]; const dropped = said.find(isDropped), alive = said.find(ch => !isDropped(ch));
    if (!alive) { states.push({ name, discarded: said.map(ch => dayIn(ch.status)).filter(Boolean).sort().pop() || null }); continue; }
    if (dropped) { states.push({ name, waits: `the copies of its record do not agree: "${dropped.status}" in ${recordOf(dropped.from)} and "${alive.status || 'no status'}" in ${recordOf(alive.from)}` }); continue; }
    const day = said.filter(ch => statusIs(ch.status, 'published') && ch.link).map(ch => dayIn(ch.status)).find(d => d && ended(d));
    const found = []; for (const ch of asks ? said : []) { const p = await postOf(piece, ch, posts[inBuffer(name)] || []); if (p) found.push(p); }
    const p = found.find(wentOut) || found[0];
    const enough = byRecord || (CHANNELS[name] ? !asks && config.flow?.schedule !== true : !p || p.status === 'sent');
    if (wentOut(p)) { const at = Date.parse(p.sentAt || p.dueAt); states.push({ name, out: at, day: fmtLocal(at, zone).slice(0, 10) }); }
    else if (day && enough) states.push({ name, out: ended(day), day });
    else states.push({ name, waits: (day && CHANNELS[name] ? 'its record says published and Buffer does not show it: open its link and repeat for this piece with --by-record'
      : `${status || 'no status'}${p ? `, ${p.status} in Buffer` : ''}${CHANNELS[name] && status && unknownState(status) ? `: ${unknownState(status)}` : ''}${CHANNELS[name] || p ? '' : `: its record needs "${label('published')} (YYYY-MM-DD)" and its link`}`) + (from === records[0].dir ? '' : ` (${recordOf(from)})`) });
  }
  for (const [heading, dir] of unread) states.push({ name: `"${heading}"`, waits: `it counts as not published, because this section cannot be read as one network: give each network its own, once, or add the heading to cleanup.ignoreSections if it is none (${recordOf(dir)})` });
  return states;
}
// What the piece keeps besides its text: its covers, the slides of a carousel and every other approved image. The record names
// them, with their path or only their name; the others are told by their place.
const pathsIn = (text) => [...text.matchAll(/`([^`\n]+)`|\]\(([^)\n]+)\)|([^\s`"'()<>[\],;|]+)/g)].map(m => (m[1] || m[2] || m[3]).trim().replace(/[.:]+$/, '')).filter(x => IMAGE.test(x)).map(x => path.normalize(x));
// Names are compared without accents or capitals, since a text may write them in other ways than the disk.
const key = (text) => fold(text).toLowerCase();
// What a name with wildcards, a list in braces, a variable or "%20" may be, or null when it says nothing of a name, such as "*". After
// four wildcards it may be anything that begins like that: more of them would take forever to compare.
const WILD = /\$?\{([^{}]*)\}|\[[^\]]*\]|\$\w*|%(?:[0-9a-f]{2})?|\\.|[*?]/gi;
function namesLike(text) {
  let at = 0, own = '', source = '';
  const plain = (to) => { const x = text.slice(at, to); own += x; source += literal(key(x)); };
  for (const m of text.matchAll(WILD)) {
    plain(m.index); at = m.index + m[0].length; const list = m[1]?.includes(',') && m[1].split(',');
    if (list) own += m[1]; const like = list ? `(?:${list.map(x => namesLike(x.trim())?.source.slice(1, -1) ?? '.*').join('|')})` : '.*';
    if (like !== '.*' || !source.endsWith('.*')) source += like;
    if (source.split('.*').length > 4) { source += '.*'; own += text.slice(at).replace(WILD, ''); at = text.length; break; }
  }
  plain(); return /[\p{L}\p{N}]/u.test(own.replace(IMAGE, '')) ? new RegExp(`^${source}$`, 'su') : null;
}
// The images a text names, by their path (`given`) or by their name alone (`called`), also with spaces, "%20", "?v=" or wildcards.
function imagesIn(text, isFile = IMAGE) {
  const paths = pathsIn(text); const decoded = text.replace(/(?:%[0-9a-f]{2})+/gi, x => { try { return decodeURIComponent(x); } catch { return x; } });
  const texts = [...new Set([key(text), key(decoded)])];
  const says = (name) => texts.some(t => { for (let i = t.indexOf(name); i >= 0; i = t.indexOf(name, i + 1)) if (/(?:^|[^\p{L}\p{N}_-])_*$/u.test(t.slice(Math.max(0, i - 4), i)) && !/^[\p{L}\p{N}]/u.test(t.slice(i + name.length, i + name.length + 2))) return true; return false; });
  const wild = [...text.matchAll(/`([^`\n]+)`|\]\(([^)\n]+)\)|([^\s`"'()<>;|]+)/g)].map(m => m[1] || m[2] || m[3]).filter(x => /[*?{[]/.test(x) && (isFile.test(x) || /\.(?:\*|\{[^{}]*\}|\[[^\]]*\])$/.test(x)))
    .flatMap(x => x.split('/').map((_, n, parts) => namesLike(parts.slice(n).join('/')))).filter(Boolean); // the path may start above the piece
  const like = (name) => wild.some(w => w.test(key(name))) || says(key(name));
  return { given: (rel) => paths.some(n => n === rel || n.endsWith(path.sep + rel)) || like(rel), called: (base) => paths.some(n => path.basename(n) === base) || like(base) };
}
function imagesNamed(f) {
  const s = section(f.text, /^## Cover\s*$/m); const lines = [...networksOf(f).map(([, ch]) => ch.cover), s && field(s.body, 'File')];
  return { covers: imagesIn(lines.filter(Boolean).join('\n')), named: imagesIn(f.text) };
}
const isSlide = (rel) => slideNumber(rel) !== null && [fileName('slides'), fileName('export')].includes(path.dirname(rel));
// 'cover', 'slide' or 'image' when that file is one of them. A test is only when the record gives its path; what is in edit/ or
// cover-src/ and is called like a cover stays too, but it may be what the cover is made from: the piece still needs its own.
function approvedAs(rel, { covers, named }, isTest, loose) {
  if (!IMAGE.test(rel)) return null;
  const base = path.basename(rel), folder = path.dirname(rel);
  const given = (texts) => texts.some(t => t.given(rel)); const called = (texts) => !isTest && texts.some(t => t.called(base)); const likeCover = !isTest && base.startsWith(fileName('cover-'));
  if (given(covers) || ((called(covers) || likeCover) && ![fileName('edit'), fileName('cover-src')].includes(rel.split(path.sep)[0]))) return 'cover';
  if (isSlide(rel) || folder === fileName('slides')) return 'slide';
  return folder === fileName('export') || (folder === '.' && !loose) || given(named) || called(named) || likeCover ? 'image' : null;
}
// 'draft': a test or something made on the way. 'material': the recordings, the project and the finished video. null: it stays.
// Of a checkout only what git does not have goes, and never the text of the piece; of the media folder, everything else.
function kindOf(rel, scratch) {
  const edit = fileName('edit'); const project = path.join(edit, fileName('project')); const under = (...folders) => folders.some(x => inside(rel, x));
  if (/\.license\.json$/i.test(rel)) return null;
  if (under(path.join(fileName('cover-src'), fileName('frames')), ...['renders', 'snapshots', '.hyperframes', '.transcode-cache', '.thumbnails'].map(x => path.join(project, x))) ||
    path.dirname(rel).split(path.sep).some(x => [fileName('tests'), fileName('candidates'), '.levels'].includes(x)) || ends(rel, '-buffer.mp4') || (MEDIA.test(rel) && under(path.join(edit, fileName('analysis')), path.join(edit, fileName('takes'))))) return 'draft';
  return scratch || MEDIA.test(rel) || under(fileName('source'), fileName('export'), project) ? 'material' : null;
}
// What a text names of a folder whose name ends there: null when that was only the beginning of another name, '.' when it names
// the folder alone and, otherwise, how the path goes on until it ends or until something that the disk may have written in another way: a
// space, "%20", "?v=", a wildcard, a brace, "...", an "NN" for a number, a word in another writing right behind. All that begins like
// that is named, so '' is the whole folder: it goes on and nothing can be read.
const PLAIN = /^[\p{L}\p{N}\p{M}._/-]*/u;
const ENDS = /^(?:$|[\s"'`)\]}>,;|:!·«»“”‘’–—]|<\/)/;
const UNREAD = /\.{3}|(?<=\d)\.\.(?=\d)|(?<![\p{L}\p{N}])(?:N+|X+)(?![\p{L}\p{N}])|(?<=[\p{Script=Latin}\p{N}])(?=[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Hangul}\p{Script=Thai}])/u;
function restOf(text, at) {
  const after = text.slice(at, at + 2000).split('\n', 1)[0];
  if (/^[._-]*[\p{L}\p{N}\p{M}]/u.test(after)) return null;
  if (/^(?:\\|%25)/.test(after)) return '';
  if (after[0] !== '/') return '.';
  let read = PLAIN.exec(after.slice(1))[0], next = after.slice(1 + read.length); const stop = UNREAD.exec(read);
  if (stop && !(stop[0] === '...' && ENDS.test(next) && stop.index + 3 === read.length)) { next = read.slice(stop.index) + next; read = read.slice(0, stop.index); }
  const ends = ENDS.test(next); if (/^(?:\.\.|…)/.test(next)) read = read.replace(/\d+$/, ''); // "shot-1...9.png" is also the ones between
  // Behind what cannot be read, ".." may lead to any other place of the folder.
  if ((!ends && /(?:^|\/)\.+$/.test(read)) || ((!ends || /^\s/.test(next)) && /^[^"'`<>|]*[^\s./]\/\.\.(?:\/|$)/.test(next))) return '';
  const rel = path.normalize(read || '.'); if (/^\.\.(?:\/|$)/.test(rel)) return null;
  return rel.replace(/^\.\/?$/, '').replace(/[._-]+$/, '') || (ends ? '.' : '');
}
// A page may name a folder and take nothing from it in a comment or in its text, and a stylesheet in a comment. Everything else
// counts: the tags, the scripts, the styles, the text of a field, a comment that is not closed, and the whole of a page that is
// a template or that cannot be read. So does a name written as code writes it, wherever it is: in quotes, after "=" or in a call.
const PART = /<!--(?:-?>|[\s\S]*?(?:--!?>|$))|<title(?=[\s>])(?:[^>]*[^>/])?>[\s\S]*?<\/title\s*>|<(script|style|option|textarea)(?=[\s/>])[\s\S]*?(?:<\/\1\s*>|$)|<[a-z/](?:"[^"]*"|'[^']*'|[^'">])*>|<[a-z/][^>]*/gi;
const TEMPLATE = /^\s*(?:---|\+\+\+|\{)|\{\{|\{%|<%|<\?(?!xml)|<!--#|<!entity|@let\b/i;
const IN_STYLES = /"(?:\\[\s\S]|[^"\\\n])*"|'(?:\\[\s\S]|[^'\\\n])*'|url\([^"')]*\)|\/\*[\s\S]*?\*\//gi; // a "/*" in a text or an address opens no comment
const AS_CODE = /["'`=]|[\w$][([{]/;
function takesFrom(text, page, name) {
  const named = () => [...text.matchAll(new RegExp(literal(name), 'g'))].filter(m => restOf(text, m.index + name.length) === '.');
  if (TEMPLATE.test(text) || named().some(m => AS_CODE.test(text.slice(Math.max(0, m.index - 300), m.index).split(/[\s>]/).pop()) || /^[./]*["'`]/.test(text.slice(m.index + name.length, m.index + name.length + 9)))) return true;
  const styles = (css) => css.replace(IN_STYLES, x => (x.startsWith('/*') ? ' ' : x));
  if (/\.css$/i.test(page)) text = styles(text);
  else text = (text.match(PART) || []).filter(x => !/^<!--(-?>|[\s\S]*--!?>$)|^<title[\s/>][\s\S]*<\/title\s*>$/i.test(x)).map(x => (/^<style/i.test(x) ? styles(x) : x)).join('\n');
  return named().length > 0;
}
// Whether a text that has the folder of the loose ones names this one apart from it, as in a list: "in `deliveries/`: bread, rolls". Of a
// document or a page it reads the line that has the folder and the list below it; of anything else, all. `assets/bread` is another one.
const LISTED = `(?:\\n(?:[ \\t]+|[-*+•>|<]|\\d+[.)]).*|\\n(?=\\n|$))*`;
function listed(text, base, entry, isText) {
  const has = `(?<![\\p{L}\\p{N}-])${literal(base)}["'\`/\\\\]`;
  const block = isText ? (text.match(new RegExp(`^.*${has}.*${LISTED}`, 'gmu')) || []).join('\n\n') : new RegExp(has, 'u').test(text) ? text : '';
  return [...block.matchAll(new RegExp(`(?<![\\p{L}\\p{N}\\p{M}-])${literal(entry)}(?=[_-]*(?:$|[^\\p{L}\\p{N}\\p{M}_-]))`, 'gu'))].some(m => {
    const before = block.slice(Math.max(0, m.index - 300), m.index); const folder = /[\p{L}\p{N}\p{M}._/-]*\/$/u.exec(before);
    return !folder || !/[\p{L}\p{N}]/u.test(folder[0]) || /[$}*\\]/.test(before[folder.index - 1] || '');
  });
}
// The files of a piece that a text names apart from its folder: "from `../bread/`: `crust-1.png` and `crust-2`", "all of `broll/`", a "cd".
// It takes them from the whole text, wherever they are, except from the paths of another piece: what a sentence, a heading or a row refers
// to cannot be told for sure. A name that cannot be read whole ("crust-*", "crust-NN.png") is all that begins like it or, without a
// beginning ("*.png"), all that ends like it. Two files of a series also name the ones between them.
const FILE = /\.[\p{L}\p{N}]+$/u; const SAYS = /[\p{L}\p{N}]/u; const QUOTES = /[«»“”„‘’]/g; const straight = (x) => x.replace(QUOTES, '"');
const WORD = /(?:\{[^{}\n]*\}|\[[^\]\n]{0,200}\]|[^\s`"'()<>|,;:+→])+/gu;
const ALL = /\$\{?\w+\}?["']?\/(?:\*{1,2}|\.)(?![\p{L}\p{N}_*./{[?$%-])/u; // "$P/*": all that is in a folder that is not known
const FIELD = /<[\p{L}\p{N}_-]+>/gu; const TAG = /<[\p{L}\p{N}_-]+>(?=[\p{L}\p{N}$]|\*[-_.]|\.{1,2}\/|<[\p{L}\p{N}_-]+>[-_.\/])/gu; // the "<n>" of "shot-<n>.png" and the "<br>" of "map.png<br>shot-<n>.png"
const MARK = /\*+|\.{3}|(?<=\d)\.\.(?=\d)|\?(?=[\p{L}\p{N}_.-])|…|<[\p{L}\p{N}_-]+>|\$\{?\w+\}?|%\d*d|\{[^{}\n]*\}|\[[^\]\n]{0,200}\]|(?<![\p{L}\p{N}])(?:N+|X+)(?![\p{L}\p{N}])/gu; const NAME = /[\p{L}\p{N}\p{M}_.-]/u;
// What is joined to each mark that stands for something else, whatever is around the name: "_shot-*.png_", "F=*.mov", "¿shot-<n>.png?". Gives its beginnings and its endings.
function besideMarks(text) {
  const starts = new Set(), ends = new Set();
  for (const m of text.matchAll(MARK)) {
    const at = m.index, end = at + m[0].length; let from = at, to = end;
    if (/^[[{]/.test(m[0])) { const inner = besideMarks(m[0].slice(1, -1)); for (const x of inner.starts) starts.add(x); for (const x of inner.ends) ends.add(x); } // "[shot-*.png](a.md)"
    while (from > 0 && at - from < 255 && NAME.test(text[from - 1])) from--; while (to < text.length && to - end < 255 && NAME.test(text[to])) to++;
    const before = text.slice(from, at).replace(/^[_.-]+/, '').replace(/^(?:\.\.|…)/.test(m[0]) ? /\d+$/ : '', ''), after = text.slice(end, to).replace(/[_.-]+$/, ''); const around = text[from - 1] || '';
    let dir = from; if (around === '/') while (dir > 0 && at - dir < 255 && (NAME.test(text[dir - 1]) || text[dir - 1] === '/')) dir--;
    const folder = text.slice(dir, from).replace(/^[_./-]+/, '').replace(text[dir - 1] === '$' ? /^[^/]*\// : '', ''); // of "$B/shot-*", no folder
    if (!SAYS.test(before) && /^[_.-]/.test(after)) { const first = /\d+$/.exec(text.slice(from, at)); if (first) starts.add(folder + first[0]); } // "1…-take"
    if (SAYS.test(before)) { if (/[_-]$/.test(before) || /^[_.-]/.test(after) || (m[0] === '*' && around !== '*')) starts.add(folder + before); }
    else if (FILE.test(after) && (m[0][0] === '*' || /^[_.-]/.test(after))) ends.add(after);
    else if (text[to - 1] === '.' && text[to] === '{') for (const x of (/^\{([^{}\n]{1,200})\}/.exec(text.slice(to, to + 202))?.[1] || '').split(',')) if (x.trim()) ends.add(`.${x.trim()}`);
  }
  return { starts, ends };
}
const withoutPaths = (text, isOther) => text.replace(/[^\s`"'()<>|,;:+→]+/g, x => (isOther(x) ? ' ' : x));
function namesIn(text) {
  const whole = text; const kinds = new Set(ALL.test(text) ? [''] : []), starts = new Set(), known = new Map(); text = text.replace(/\\(?=[^\S\n])/g, '').replace(/\*\*/g, ' ');
  const bare = straight(text); const texts = [...new Set([text, bare, bare.replace(FIELD, '*'), bare.replace(TAG, ' ').replace(FIELD, '*')])]; const plain = straight(key(text)); // a name may have a curly quote of its own
  const words = new Set(texts.flatMap(x => x.match(WORD) || []));
  const read = [...new Set([text, bare, [...words].map(x => { const last = x.slice(x.lastIndexOf('/') + 1); return /\.\*$|[}\]]$/.test(x) ? x : last !== x && last.includes('*') ? last : ''; }).join('\n')])].map(x => imagesIn(x, FILE)); const called = (name) => read.some(x => x.called(name));
  const readable = (x) => { const at = [x.search(/[*?$%{[\\…<]|#+(?!\d)/), x.search(UNREAD)].filter(n => n >= 0); if (!at.length) return null; const n = Math.min(...at); return /^(?:\.\.|…)/.test(x.slice(n)) ? x.slice(0, n).replace(/\d+$/, '') : x.slice(0, n); };
  for (const word of words) {
    const x = word.includes('/') ? word.replace(/^(?:\.{0,2}\/)+/, '') : word.replace(/(?<=[\p{L}\p{N}])[.!?…%$#]+$/u, ''); const start = readable(x); if (start === null) continue;
    const last = x.split('/').pop(); const from = [start, readable(last) || ''].find(s => SAYS.test(s));
    if (from) starts.add(`/${key(from)}`); else if (last === '*.*') kinds.add(''); else if (FILE.test(last)) kinds.add(key((/[$%\\…<#]/.test(last) || last.search(UNREAD) >= 0 ? FILE : /[^*?}\]]*$/).exec(last)[0])); // of "*-end.png", "-end.png"
  }
  const quoted = straight(whole); const unquoted = quoted.replace(/(?<=[\p{L}\p{N}_.-])["'](?=[*?$])|(?<=[\p{L}\p{N}*?}])["'](?=[_.-])/gu, ''); // "$B/shot-"* and shot-"$n".png
  for (const beside of [...new Set([quoted, unquoted])].map(x => besideMarks(x))) { for (const x of beside.starts) starts.add(`/${key(x)}`); for (const x of beside.ends) kinds.add(key(x)); }
  const parts = new Set([...whole.matchAll(/```[\s\S]*?```|`[^`\n]*`/g)].flatMap(m => [...m[0].matchAll(/(?<![\p{L}\p{N}_)\]*])\*([\p{L}\p{N}\p{M}_.-]+)\*(?![\p{L}\p{N}_(*])/gu)].map(x => key(x[1]))).filter(x => SAYS.test(x))); // `*shot*` in code, where it is no emphasis
  const byName = (base) => { const stem = base.replace(FILE, ''); return ((stem !== base || /\d/.test(base)) && called(base)) || (/\p{L}.*\d|\d.*\p{L}/u.test(stem) && called(stem)) || (stem && ['`', '"', "'"].some(q => [q, '/'].some(before => plain.includes(before + straight(key(stem)) + q)))); };
  const begins = (name) => { // a name with spaces is several words: "Take 2026-*"
    const base = straight(key(name)), first = base.search(/\s/) + 1; if (!first) return false; const start = base.slice(0, first);
    for (let i = plain.indexOf(start); i >= 0; i = plain.indexOf(start, i + 1)) { let n = first; while (n < base.length && plain[i + n] === base[n]) n++; if (!SAYS.test(plain[i - 1] || '') && /^(?:[*?$%{[\\…<#]|\.{3}|(?:n+|x+)(?![\p{L}\p{N}]))/u.test(plain.slice(i + n, i + n + 20))) return true; }
    return false;
  };
  const file = (rel) => { const base = path.basename(rel), at = `/${key(rel)}`; if (!known.has(base)) known.set(base, byName(base) || begins(base)); return known.get(base) || [...parts].some(x => key(base).includes(x)) || [...kinds].some(x => at.endsWith(x)) || [...starts].some(x => at.includes(x)); };
  const folder = (dir) => { const base = straight(key(path.basename(dir))); if (!plain.includes(base)) return false; const b = literal(base); return new RegExp(`(?<![\\p{L}\\p{N}-]|[\\p{L}\\p{N}-]_{1,3})(?:${literal(straight(key(dir)))}${dir.includes('/') ? '/?' : '/'}|${b}/|(?<=[\\p{L}\\p{N}]/)${b}|(?<=[\`"'])${b}(?=[\`"']))(?=[._]{0,3}(?:[^\\p{L}\\p{N}\\p{M}/._-]|$))`, 'u').test(plain); };
  return { file, folder };
}
function alongside(texts, rels) {
  const folders = [...new Set(rels.flatMap(rel => rel.split(path.sep).slice(0, -1).map((_, i, parts) => parts.slice(0, i + 1).join('/'))))].filter(d => texts.some(t => t.folder(d)));
  const found = new Set(rels.filter(rel => folders.some(d => inside(rel, d)) || texts.some(t => t.file(rel)))); const series = new Map();
  const numberOf = (rel) => { const m = /^(.*?)(\d+)(\D*)$/s.exec(rel); return m && { of: `${m[1]}\0${m[3]}`, n: Number(m[2]) }; };
  for (const x of [...found].map(numberOf).filter(Boolean)) { const [a, b] = series.get(x.of) || [x.n, x.n]; series.set(x.of, [Math.min(a, x.n), Math.max(b, x.n)]); }
  return rels.filter(rel => { const x = numberOf(rel), s = x && series.get(x.of); return found.has(rel) || (s && s[0] < x.n && x.n < s[1]); });
}
// The files of these pieces that the site, another piece still open or anything else in the workspace names or links to:
// what names each one, when it is of another piece, which one, and `loose` when only that loose folder is held. `over` has the
// pieces that need nothing any more, by Buffer or by their record.
function usedElsewhere(pieces, dirs, places, finished, over, common) {
  const used = new Map(pieces.map(p => [p, new Map()])); if (!pieces.length) return used;
  const index = path.join(fileName('social'), fileName('index.md')); const registry = config.paths?.bufferRegistry;
  const note = (piece, rel, by, owner, loose) => used.get(piece).set(`${loose || ''}\0${rel}`, { rel, by, owner, loose }); const nested = new Set(); const nestedIn = (file) => [...nested].some(d => file.startsWith(d));
  const ownerOf = (file) => places.find(p => inside(file, p.dir))?.piece || (nestedIn(file) && places.find(p => file.includes(`/${fileName('social')}/${p.piece}/`))?.piece) || undefined;
  const files = new Map(); const filesOf = (name) => { if (!files.has(name)) files.set(name, [...new Set(places.filter(p => (called.has(name) ? p.called?.includes(name) : p.piece === name)).flatMap(p => [...walk(p.dir)]))]); return files.get(name); };
  // How a text names each folder: the piece's by its own name, a loose one with the folder it is in. `folders` has what is in each of those.
  const called = new Map(places.filter(p => p.called && used.has(p.piece)).flatMap(p => p.called.map(c => [c, p.piece]))); const names = new Map([...pieces.map(p => [p, p]), ...called]); const named = new Map([...names.keys()].map(n => [n.toUpperCase(), n]));
  const folders = new Map(); const add = (base, entry, name) => folders.set(base.toUpperCase(), [...(folders.get(base.toUpperCase()) || []), { entry, name }]);
  for (const base of new Set(['..', fileName('social'), ...places.filter(p => p.media).map(p => path.basename(path.dirname(p.dir)))])) for (const p of pieces) add(base, p, p);
  for (const name of called.keys()) add(path.dirname(name), path.basename(name), name);
  const some = (list) => [...list].sort((a, b) => b.length - a.length).map(literal).join('|'); const bases = some(folders.keys());
  const DAY = '[0-9]{4}-[0-9]{2}-[0-9]{2}';
  const whole = new RegExp(some(names.keys()), 'gi'); const any = new RegExp(some(new Set(places.map(p => p.piece))), 'gi');
  const wild = new RegExp(`(?<![\\p{L}\\p{N}_-])(?:(${bases})/|(?=\\{?${DAY}))(?=((?:\\\\.|\\$?\\{[^{}\\n]*\\}|\\[[^\\]\\n/]*\\]|[^\\s"'\`/()<>,;|{}[\\]\\\\])+))`, 'giu');
  const wanted = `${some(names.keys())}|(${bases})/[^[:space:]/]*[][*?{%$\\]|${DAY}[^[:space:]/]*[][*?{}%$\\]${called.size ? `|(${some(new Set([...called.keys()].map(c => path.dirname(c))))})["'\`/%\\]` : ''}`;
  const read = (r, where, dir) => {
    if (r.status === null || r.status > 1) die(`could not look for other uses of the files in ${where}: ${(r.stderr || r.error?.message || '').trim().slice(-200)}`);
    for (const by of r.stdout.split('\0').filter(Boolean).map(x => x.replace(/^\.\//, ''))) {
      const file = path.resolve(dir, by); const owner = ownerOf(file); if (finished.has(owner) || [index, registry].some(x => x && (by === x || (nestedIn(file) && by.endsWith(`/${x}`))))) continue;
      let text; try { text = fs.readFileSync(file, 'utf8').replace(/\r\n?/g, '\n').replace(/%2f|(?<!\\)\\+\//gi, '/').replace(/(?<!:)\/(?:\.?\/)+/g, '/'); } catch (e) { if (e.code === 'ENOENT') continue; die(`could not look for other uses of the files in ${file}: ${e.message}`); }
      // The bare folder says nothing in a text; in code it may take any file from it.
      const isText = /\.(md|txt|log|csv|tsv|srt)$/i.test(by), isPage = /\.(html?|svg|css)$/i.test(by); const asCode = new Map();
      const takes = (name) => { if (!asCode.has(name)) asCode.set(name, !isText && (!isPage || takesFrom(text, by, name))); return asCode.get(name); };
      // A loose folder is also of the piece still open that names it or one of its files, in a text too: all of it stays.
      const isOpen = owner && !over.has(owner); const hold = (name) => { if (isOpen && called.has(name) && called.get(name) !== owner) note(called.get(name), '.', by, owner, name); };
      const said = new Map(); // how the text writes the folder of each piece
      const uses = (name, rel, written) => {
        if (rel === null) return; hold(name); if (names.get(name) === owner) return;
        if (rel !== '.' || takes(written)) note(names.get(name), rel, by, owner);
        if (isText) said.set(name, (said.get(name) || new Set()).add(written));
      };
      for (const m of text.matchAll(whole)) {
        const at = m.index + m[0].length, name = named.get(m[0].toUpperCase()); uses(name, restOf(text, at), m[0]);
        if (called.has(name) && /^[_-]*(?:$|[^\p{L}\p{N}_-])/u.test(text.slice(at, at + 20))) hold(name);
      }
      for (const m of text.matchAll(wild)) {
        const like = m[2].search(WILD) >= 0 && namesLike(m[2]); if (!like) continue;
        for (const { entry, name } of folders.get((m[1] || '..').toUpperCase()) || [...folders.values()].flat()) if (like.test(key(entry))) uses(name, restOf(text, m.index + m[0].length + m[2].length), m[2]);
      }
      // What is in no path of a piece is read once for all of them; the lines with the folder of each one, for it.
      const lines = said.size ? text.split('\n').map(line => [line, line.toUpperCase()]) : []; const common = said.size && namesIn(withoutPaths(text, x => x.search(any) >= 0));
      for (const [name, written] of said) {
        const mine = names.get(name).toUpperCase(); const isOther = (x) => [...x.matchAll(any)].some(m => m[0].toUpperCase() !== mine) && ![...written].some(w => x.includes(w));
        const own = lines.filter(([line, upper]) => upper.includes(mine) || [...written].some(w => line.includes(w))).map(([line]) => line).join('\n');
        for (const x of alongside([common, namesIn(withoutPaths(own, isOther))], filesOf(name))) note(names.get(name), x, by, owner);
      }
      for (const [name, piece] of called) if (piece !== owner && (isOpen || !owner) && listed(text, path.dirname(name), path.basename(name), isText || isPage) && (isOpen || takes(path.basename(name)))) note(piece, '.', by, owner, name);
    }
  };
  const links = [], more = [...common];
  for (const dir of dirs) {
    let r = git(dir, 'grep', '--untracked', '-iIlzE', '-e', wanted);
    if (r.status === null || r.status > 1) r = spawnSync('grep', ['-riIlZE', '--exclude-dir=.git', '--exclude-dir=node_modules', '-e', wanted, '.'], { cwd: dir, encoding: 'utf8', maxBuffer: 256e6 });
    read(r, dir, dir);
    for (const [, file] of (git(dir, 'ls-files', '-s', '-z').stdout || '').matchAll(/120000 [^\t]*\t([^\0]+)/g)) links.push(path.join(dir, file));
    const inner = (file) => { if (!dirs.includes(file)) { more.push(file); nested.add(file + path.sep); } };
    for (const [, file] of (git(dir, 'ls-files', '-s', '-z').stdout || '').matchAll(/160000 [^\t]*\t([^\0]+)/g)) inner(path.join(dir, file));
    // Git does not look into another repository that is inside this one, nor say which of the files it does not have yet are links.
    for (const file of (git(dir, 'ls-files', '--others', '--exclude-standard', '-z').stdout || '').split('\0').filter(Boolean)) {
      if (file.endsWith('/')) inner(path.join(dir, file).slice(0, -1)); else if (fs.lstatSync(path.join(dir, file), { throwIfNoEntry: false })?.isSymbolicLink()) links.push(path.join(dir, file));
    }
  }
  // What git ignores of a piece still open, such as its project, is read in its folders. So is what the media folder has of no piece.
  const open = [...new Set([...places.filter(p => !finished.has(p.piece)).map(p => p.dir), ...more.filter(isFolder)])];
  if (open.length) read(spawnSync('grep', ['-riIlZE', '--exclude-dir=.git', '--exclude-dir=node_modules', '-e', wanted, ...open], { encoding: 'utf8', maxBuffer: 256e6 }), 'the pieces still open and the media folder', path.sep);
  for (const dir of open) for (const rel of walk(dir)) if (fs.lstatSync(path.join(dir, rel)).isSymbolicLink()) links.push(path.join(dir, rel));
  for (const file of links) {
    const owner = ownerOf(file); if (finished.has(owner)) continue;
    let to; try { to = fs.realpathSync(file); } catch { continue; }
    const hit = places.find(p => used.has(p.piece) && p.piece !== owner && inside(to, p.dir)); if (!hit) continue;
    if (hit.called && owner && !over.has(owner)) note(hit.piece, '.', file, owner, hit.called[0]);
    note(hit.piece, path.relative(hit.dir, to) || '.', file, owner);
  }
  return used;
}
// The folders of these pieces: in every checkout, in the media folder and, named as the piece with or without its day, in
// each of cleanup.folders. The day says whose it is; without it the name is a subject, and `also` has the other pieces with
// that name in theirs. A name that several pieces share is nobody's: it goes to `shared`. `others` has, for each of those
// folders, the names that are of no piece.
function placesOf(pieces, dirs, work, folders) {
  const social = fileName('social'); const places = [], shared = [], others = new Map();
  for (const piece of pieces) {
    for (const dir of dirs) places.push({ piece, dir: path.join(dir, social, piece), root: path.join(dir, social, piece) });
    if (work) places.push({ piece, dir: path.join(work, piece), root: path.join(work, piece), scratch: true, media: true });
  }
  // A text names a loose folder with the one it is in, which may be a link with another name.
  const loose = new Map();
  for (const x of folders) for (const dir of path.isAbsolute(fromHome(x)) ? [fromHome(x)] : dirs.map(d => path.join(d, x))) {
    if (!fs.existsSync(dir)) continue;
    const real = fs.realpathSync(dir); loose.set(real, (loose.get(real) || new Set([path.basename(real)])).add(path.basename(dir)));
  }
  if (work && fs.existsSync(work)) others.set(work, fs.readdirSync(work, { withFileTypes: true }).filter(e => e.isDirectory() && !pieces.includes(e.name)).map(e => e.name));
  for (const [folder, called] of loose) {
    if (folder === work) continue;
    if (dirs.some(d => inside(folder, path.join(d, social)))) throw new Error(`${configFile}: cleanup.folders is for folders outside ${social}/: ${folder}`);
    for (const e of fs.readdirSync(folder, { withFileTypes: true })) {
      if (!e.isDirectory()) continue;
      const dir = path.join(folder, e.name); const mine = pieces.includes(e.name) ? [e.name] : pieces.filter(p => withoutDay(p) === e.name);
      const also = withoutDay(e.name) === e.name ? pieces.filter(p => !mine.includes(p) && `-${withoutDay(p)}-`.includes(`-${e.name}-`)) : null;
      if (mine.length === 1) places.push({ piece: mine[0], dir, root: folder, scratch: true, also, called: [...called].map(x => `${x}/${e.name}`) });
      else if (mine.length) shared.push({ dir, pieces: mine });
      else others.set(folder, [...(others.get(folder) || []), e.name]);
    }
  }
  return { places: places.filter(p => isFolder(p.dir)), shared, others };
}
// The other pieces that the files of a loose folder are called like, however the name is written and wherever it is in theirs.
// A name that is part of another one found there does not count: "crust-rye-01.png" is not of the piece "crust".
const asName = (text) => `-${fold(text).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-')}-`;
function alsoOf(files, piece, pieces) {
  const names = pieces.map(p => ({ p, name: asName(withoutDay(p)) })); const found = new Set();
  for (const part of new Set(files.flatMap(f => f.split(path.sep)))) {
    const like = names.filter(({ name }) => asName(part).includes(name)); const whole = like.filter(x => !like.some(y => y.name !== x.name && y.name.includes(x.name)));
    if (!whole.some(x => x.p === piece)) for (const { p } of whole) found.add(p);
  }
  return [...found].sort();
}
// What git has of a folder: nothing outside a repository, and no guess when git does not answer.
function inGit(dir) {
  const r = git(dir, 'ls-files', '-z', '--', '.');
  if (r.status !== 0 && !/not a git repository/i.test(r.stderr || '')) die(`git did not say what it has of ${dir}: ${(r.stderr || r.error?.message || '').trim().slice(-200)}`);
  return new Set(r.stdout.split('\0').filter(Boolean));
}
const mb = (bytes) => Math.round(bytes / 1e4) / 100;
async function cmdCleanup(arg, flags) {
  const { hours, since, folders, ignored } = cleanupSettings(); const now = Date.now(); const social = fileName('social');
  const { dirs, gone } = checkouts(String(flags.in || '').split(',').filter(Boolean).map(d => path.resolve(fromHome(d))));
  let work = config.paths?.workMedia ? path.resolve(ROOT, fromHome(config.paths.workMedia)) : null; if (work && fs.existsSync(work)) work = fs.realpathSync(work);
  const rows = []; const row = (piece, state, more = {}) => rows.push({ piece, state, ...more }); const before = [], empty = [];
  // The pieces of every checkout: many are written in a worktree and their record takes days to reach this one.
  const kept = new Map();
  for (const dir of dirs) for (const d of ls(path.join(dir, social))) if (fs.existsSync(path.join(d, RECORD))) kept.set(path.basename(d), [...(kept.get(path.basename(d)) || []), d]);
  const only = arg && path.basename(path.resolve(arg)); if (arg && !kept.has(only)) die(`cannot find ${RECORD} of ${only} in the ${fileName('social')}/ of any checkout`, 2);
  const pieces = [];
  const over = new Set(); // out or discarded in every copy of their record, or finished before the first day: they need nothing
  for (const piece of [...kept.keys()].sort()) {
    const one = pieceIn(piece, kept.get(piece), ignored); const { records, networks } = one;
    const days = [...networks].filter(([name]) => CHANNELS[name]).map(([, [ch]]) => statusIs(ch.status, 'published') && dayIn(ch.status));
    const old = since && days.length && days.every(d => d && d < since); const said = [...networks.values()].flat();
    const keep = records.find(r => yes(field(r.text.split(/^## /m)[0], 'Keep')));
    if (!keep && (old || (said.length && !one.unread.size && said.every(ch => isDropped(ch) || (statusIs(ch.status, 'published') && dayIn(ch.status)))))) over.add(piece);
    if (arg ? piece !== only : old) { if (!arg) before.push(piece); continue; }
    if (keep) row(piece, 'kept', { note: `${path.join(keep.dir, RECORD)} says "- ${label('Keep')}: ${label('yes')}"` }); else pieces.push(one);
  }
  // A folder without a record is never finished: it is said, so that its files are not forgotten.
  const all = [...new Set([...dirs.map(d => path.join(d, social)), ...(work ? [work] : [])].filter(d => fs.existsSync(d)).flatMap(d => fs.readdirSync(d)).filter(n => beganOn(n) || kept.has(n)))].sort();
  for (const piece of arg ? [] : all) if (!kept.has(piece)) row(piece, 'waiting', { note: `it has no ${RECORD} in any checkout` });
  const asked = pieces.flatMap(({ networks }) => [...networks].filter(([, said]) => !said.every(isDropped)).map(([name]) => name));
  if (config.flow?.schedule === true && !process.env.BUFFER_API_KEY && asked.some(name => CHANNELS[name])) die('BUFFER_API_KEY is missing: without asking Buffer nothing is given as published', 3);
  const posts = asked.length && process.env.BUFFER_API_KEY ? await postsSince(asked.map(inBuffer), pieces.map(p => beganOn(p.piece)).filter(Boolean).sort()[0], ['sent', 'scheduled', 'sending', 'error']) : {};
  const done = [];
  for (const one of pieces) {
    const { piece } = one; const states = await whereItIs(one, posts, !!flags['by-record'] && !!arg); const open = states.filter(s => s.waits);
    const last = states.filter(s => s.out).sort((a, b) => a.out - b.out).pop();
    if (!states.length) row(piece, 'waiting', { note: 'its record has no channel' });
    else if (open.length) row(piece, 'waiting', { note: open.map(s => `${s.name}: ${s.waits}`).join(' · ') });
    else if (!last && states.some(s => !s.discarded)) row(piece, 'waiting', { note: `write the day in "${label('discarded')} (YYYY-MM-DD)"` });
    else {
      const day = last ? last.day : states.map(s => s.discarded).sort().pop();
      if (!arg && since && day < since) { before.push(piece); over.add(piece); } else done.push({ ...one, day, last: last ? last.out : null });
    }
  }
  const finished = new Set(done.map(d => d.piece)); const { places, shared, others } = placesOf(all, dirs, work, folders);
  const used = usedElsewhere([...finished], dirs, places, finished, new Set([...finished, ...over]), work ? (others.get(work) || []).map(n => path.join(work, n)) : []);
  const tracked = new Map(places.filter(p => finished.has(p.piece)).map(p => [p.dir, inGit(p.dir)]));
  let freed = 0, failed = 0;
  for (const { piece, records, networks, zone, day, last } of done) {
    const names = records.map(imagesNamed); const images = { covers: names.map(n => n.covers), named: names.map(n => n.named) };
    const found = { draft: [], material: [] }; const stays = new Map(), waitsFor = new Set(); const keep = [], changes = []; const has = new Set(), behind = new Set(); let film = false;
    const stay = (why, n = 1) => stays.set(why, (stays.get(why) || 0) + n);
    for (const s of shared.filter(s => s.pieces.includes(piece))) stay(`${s.dir} may be of ${s.pieces.join(' or ')}`, [...walk(s.dir)].length);
    for (const { dir, root, scratch, media, also, called } of places.filter(p => p.piece === piece)) {
      // Somebody's clone or worktree may hold work that is nowhere else.
      const files = [...walk(dir)]; const clones = new Set(files.map(f => f.split(path.sep)).filter(f => f.includes('.git')).map(f => f.slice(0, f.indexOf('.git')).join(path.sep)));
      const cloneOf = (rel) => [...clones].find(c => !c || inside(rel, c)); const more = also ? [...new Set([...also, ...alsoOf(files.filter(f => cloneOf(f) === undefined), piece, all)])].sort() : [];
      for (const rel of files) {
        if (rel === RECORD) continue;
        const kind = kindOf(rel, scratch); const approved = approvedAs(rel, images, kind === 'draft', !!called); const file = path.join(dir, rel);
        film ||= path.dirname(rel) === fileName('export') && /\.(mp4|mov)$/i.test(rel);
        if (approved && fs.lstatSync(file).isSymbolicLink()) { try { behind.add(fs.realpathSync(file)); } catch { continue; } } // what it shows is the approved image
        if (tracked.get(dir).has(rel)) { has.add(approved); continue; } // git has it: it stays, and a cover or a slide counts
        const clone = cloneOf(rel); if (clone !== undefined) { stay(`${path.join(dir, clone)} is a git repository`); continue; }
        if (approved) { has.add(approved); keep.push({ file, media, to: approved === 'slide' ? path.join(fileName('slides'), path.basename(rel)) : rel }); continue; }
        if (!kind) continue;
        const uses = [...used.get(piece).values()].filter(u => u.rel === '.' || key(rel).startsWith(key(u.rel)) || key(u.rel).startsWith(key(rel))); const use = uses.find(u => !u.loose);
        if (use) { stay(use.by); if (use.owner) waitsFor.add(use.owner); continue; }
        // What is held only because its loose folder is also of another piece still tells how recent the work is.
        const s = fs.lstatSync(file); const held = uses.find(u => called?.includes(u.loose));
        if (held || more.length) { stay(held ? held.by : `${dir} may be of ${[piece, ...more].join(' or ')}`); if (held?.owner) waitsFor.add(held.owner); if (kind === 'material') changes.push(s.mtimeMs); continue; }
        found[kind].push({ file, size: s.isSymbolicLink() ? 0 : s.size, changed: s.mtimeMs, root });
      }
    }
    const from = last !== null && hours !== null ? last + hours * 36e5 : null; const [draft, material] = [found.draft, found.material].map(list => list.filter(x => !behind.has(x.file)));
    const video = [...networks].filter(([name]) => CHANNELS[name]); const noCover = records[0].noCover || (video.length ? video : [...networks]).every(([, [ch]]) => ch.noCover); const touched = Math.max(0, ...changes, ...material.map(x => x.changed));
    const wait = !material.length ? null : flags.material && arg ? null
      : last === null ? 'the piece was discarded: they stay until the user asks (--material)'
      : from === null ? 'they stay until the user asks (--material), or cleanup.materialAfterHours says when'
      : now < from ? `from ${fmtLocal(new Date(from), zone)}`
      : now < touched + hours * 36e5 ? `something changed on ${fmtLocal(new Date(touched), zone)}: somebody may be using them` : null;
    const coverless = !wait && material.length && !has.has('cover') && (film || !has.has('slide')) && !noCover ? `no cover was found: name it in "- ${label('File')}:" of "## Cover"` : null;
    const go = [...draft, ...(wait || coverless ? [] : material)]; const total = (list) => ({ files: list.length, mb: mb(list.reduce((n, x) => n + x.size, 0)) });
    // Outside git they may be only in a checkout that will be deleted: the media folder gets each one it does not have.
    const same = (a, b) => fs.statSync(a).size === fs.statSync(b).size && fs.readFileSync(a).equals(fs.readFileSync(b)); const copies = new Map(), versions = [];
    if (work && go.some(x => material.includes(x))) for (const k of keep.filter(k => !k.media && !keep.some(m => m.media && same(m.file, k.file)))) {
      const to = path.join(work, piece, k.to); const there = copies.get(to) || (fs.existsSync(to) && to);
      if (!there) copies.set(to, k.file); else if (!same(there, k.file)) versions.push(k.file);
    }
    const inUse = { ...(waitsFor.size ? { waits_for: [...waitsFor].sort() } : {}), ...(stays.size ? { in_use: Object.fromEntries(stays) } : {}) };
    if (!draft.length && !material.length) {
      if (stays.size) row(piece, 'waiting', { [last === null ? 'discarded' : 'published']: day, ...inUse }); else empty.push(piece);
      continue;
    }
    const report = { [last === null ? 'discarded' : 'published']: day, tests: total(draft), material: { ...total(material), ...(wait || coverless ? { waits: wait || coverless } : {}) },
      ...(inside(records[0].dir, path.join(dirs[0], social)) ? {} : { record: records[0].dir }), ...inUse, ...(copies.size ? { copies: [...copies.keys()] } : {}), ...(versions.length ? { not_copied: versions } : {}), ...(flags.list ? { files: go.map(x => x.file), stays: keep.map(k => k.file) } : {}) };
    if (flags.yes) {
      for (const [to, file] of copies) { fs.mkdirSync(path.dirname(to), { recursive: true }); fs.copyFileSync(file, to); }
      const errors = [];
      for (const x of go) { try { fs.rmSync(x.file, { force: true }); freed += x.size; for (let d = path.dirname(x.file); d !== x.root && !fs.readdirSync(d).length; d = path.dirname(d)) fs.rmdirSync(d); } catch (e) { errors.push(e.message); } }
      if (errors.length) { failed += errors.length; report.errors = errors.slice(0, 5); }
    }
    row(piece, go.length ? (flags.yes ? 'cleaned' : 'to clean') : 'waiting', report);
  }
  const levels = path.resolve(SCRIPTS, '../../edit-short-video/scripts/stream_levels.py');
  if (flags.yes && !arg && fs.existsSync(levels)) for (const d of dirs) { const r = spawnSync('python3', [levels, 'clean', path.join(d, social)], { encoding: 'utf8', cwd: ROOT }); if (r.status !== 0) { failed++; log(`stream_levels.py: ${(r.stderr || '').trim().slice(-200)}`); } }
  // What was left out is said too: nothing is passed over in silence.
  if (before.length) rows.push({ state: 'not touched', note: `finished before ${since} (cleanup.since): each one is cleaned by its name`, pieces: before.sort() });
  if (empty.length) rows.push({ state: 'nothing left', note: 'finished, with nothing to delete', pieces: empty });
  for (const dir of gone) rows.push({ state: 'not seen', folder: dir, note: 'git lists this worktree and its folder is not there: if it had the record of a piece, it was not read' });
  if (!arg) for (const [folder, names] of others) if (names.length) rows.push({ state: 'not seen', folder, note: 'not named like a piece: never touched', names: names.sort() });
  console.log(JSON.stringify(rows, null, 2));
  const sum = (state) => rows.filter(r => r.state === state).length;
  log(`${sum('cleaned') ? `cleaned: ${sum('cleaned')}, ${mb(freed)} MB freed` : `to clean: ${sum('to clean')}`} · waiting: ${sum('waiting')} · kept: ${sum('kept')}${before.length ? ` · finished before ${since}, not touched: ${before.length}` : ''}${sum('not seen') ? ` · not seen: ${rows.reduce((n, r) => n + (r.state === 'not seen' ? r.names?.length || 1 : 0), 0)}` : ''}${flags.yes ? '' : ' · nothing was deleted: --yes does it'}`);
  if (failed) die(`${failed} files could not be deleted`);
}

const USAGE = `schedule: schedules an approved piece from social/<piece>/ in Buffer (see SKILL.md)
  schedule plan <piece> [--channels instagram,tiktok,youtube] [--type post|story] [--check] [--now]
  schedule run <piece> [--channels …] [--force] [--now] --yes
  schedule cover <piece> [--channel instagram|tiktok|youtube]
  schedule sync [<piece>] [--write]
  schedule review [<piece>]          where each channel really is, before counting it as pending (only reads)
  schedule cleanup [<piece>] [--in <repository>,…] [--material] [--by-record] [--list] [--yes]   what finished pieces no longer need

Environment: BUFFER_API_KEY; the media goes to BUFFER_R2_BUCKET and BUFFER_R2_PUBLIC_URL (via curl or wrangler), to
  BLOB_READ_WRITE_TOKEN (with the vercel CLI) or, with neither, to Buffer itself; BUFFER_TIMEZONE (when piece.md sets no zone),
  BUFFER_SECONDARY_TIMEZONE, BUFFER_QUEUE_LIMIT, BUFFER_YOUTUBE_CATEGORY (when the YouTube section has no
  "- Category:"), BUFFER_STATE_DIR, WORKSPACE_ROOT (default: the folder with video-assistant.json), BUFFER_API_URL, BUFFER_ORGANIZATION.`;

// The options each command takes.
const OPTIONS = { plan: 'channels type ai force now check', run: 'channels type ai force now check yes', cover: 'channel', sync: 'write check', review: '', cleanup: 'in material by-record list yes check' };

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
  else if (cmd === 'cleanup') await cmdCleanup(pos[1], { ...flags, yes: flags.yes && !flags.check });
  else die(`unknown command: ${cmd}\n${USAGE}`, 2);
} catch (e) { die(e.message, e.code); }
