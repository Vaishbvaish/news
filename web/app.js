const $ = id => document.getElementById(id);
const audio = $('audio'), video = $('video');
const PLAY = 'M7 4v16l13-8z', PAUSE = 'M6 4h4v16H6zM14 4h4v16h-4z';
const SPEEDS = [1, 1.25, 1.5, 0.85];
let media = audio, edition, index, speed = +localStorage.speed || 1, shown = '';

const clock = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};
const getJSON = async path => {
  const response = await fetch(path, { cache: 'no-cache' });
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return response.json();
};
const nameOf = e => {
  const day = new Date(e.date + 'T12:00').toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' });
  return `${e.edition[0].toUpperCase() + e.edition.slice(1)}, ${day}`;
};

async function refresh() {
  try {
    index = await getJSON('editions.json');
    const newest = index.editions[0];
    $('editions').replaceChildren(...index.editions.map(e => el('option', { value: e.id, textContent: nameOf(e) })));
    if (!edition || (media.paused && edition.built !== newest.built && !resumePoint(edition.id))) await open(newest.id);
    $('editions').value = edition.id;
  } catch (error) {
    if (!edition) {
      $('headline').textContent = "Couldn't load the bulletin";
      $('caption').textContent = 'Check your internet connection, then reopen the app.';
    }
  }
}

const resumePoint = id => {
  const [saved, at] = (localStorage.place || '').split('|');
  return saved === id ? +at : 0;
};

async function open(id) {
  const data = await getJSON(`editions/${id}/edition.json`);
  media.pause();
  edition = data;
  shown = '';
  document.body.dataset.sky = data.edition;
  document.querySelector('[name=theme-color]').content = getComputedStyle(document.body).getPropertyValue('--sky').trim();
  // The build time in the address stops a phone from reusing an older recording.
  const version = '?v=' + encodeURIComponent(data.built);
  audio.src = `editions/${id}/bulletin.mp3${version}`;
  video.src = `editions/${id}/bulletin.mp4${version}`;
  $('seek').max = Math.floor(data.duration);
  $('total').textContent = clock(data.duration);
  $('collected').textContent = 'News collected ' + new Date(data.built).toLocaleString('en-IN',
    { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  listStories();
  const at = resumePoint(id);
  if (at && at < data.duration - 5) media.currentTime = at;
  applySpeed();
  draw(at);
}

function listStories() {
  const blocks = [];
  for (const [key, name] of Object.entries(index.sections)) {
    const told = edition.segments.filter(s => s.story?.section === key);
    const more = edition.more.filter(s => s.section === key);
    if (!told.length && !more.length) continue;
    const block = el('section', {}, el('h3', { textContent: name }));
    for (const segment of told) {
      const button = el('button', { textContent: segment.headline, onclick: () => playFrom(segment.start) });
      button.dataset.at = clock(segment.start);
      const item = el('article', { className: 'story' }, button,
        el('p', { textContent: segment.story.summary }), source(segment.story));
      item.dataset.start = segment.start;
      block.append(item);
    }
    if (more.length) {
      block.append(el('details', {}, el('summary', { textContent: `${more.length} more headlines` }),
        el('ul', {}, ...more.map(s => el('li', {}, link(s, s.title))))));
    }
    blocks.push(block);
  }
  $('stories').replaceChildren(...blocks);
}
const link = (story, text) => el('a', { href: story.link, target: '_blank', rel: 'noopener', textContent: text });
const source = story => el('p', { className: 'source' }, link(story, `Full story in ${story.paper}`));

const segmentAt = t => edition.segments.findLastIndex(s => s.start <= t + 0.05);

function draw(t = media.currentTime) {
  if (!edition) return;
  const progress = Math.min(1, t / edition.duration), angle = Math.PI * (1 - progress);
  $('sun').setAttribute('cx', 200 + 186 * Math.cos(angle));
  $('sun').setAttribute('cy', 170 - 150 * Math.sin(angle));
  $('done').setAttribute('d', `M14 170 A186 150 0 0 1 ${200 + 186 * Math.cos(angle)} ${170 - 150 * Math.sin(angle)}`);
  $('seek').value = t;
  $('seek').setAttribute('aria-valuetext', clock(t));
  $('now').textContent = clock(t);
  const i = Math.max(0, segmentAt(t)), segment = edition.segments[i];
  const cue = segment.cues.findLast(c => c[0] <= t + 0.05) || segment.cues[0];
  const key = i + cue[1];
  if (key === shown) return;
  shown = key;
  $('label').textContent = segment.label;
  $('headline').textContent = segment.headline;
  $('caption').textContent = cue[1];
  for (const item of document.querySelectorAll('.story')) item.classList.toggle('current', +item.dataset.start === segment.start);
  if ('mediaSession' in navigator) {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: segment.headline, artist: segment.label, album: nameOf(edition),
      artwork: [{ src: 'icon-512.png', sizes: '512x512', type: 'image/png' }],
    });
  }
}

function play() {
  media.play().catch(error => {
    if (error.name !== 'AbortError') $('caption').textContent = "This recording couldn't play. Check your connection and try again.";
  });
}
function playFrom(t) { media.currentTime = t; applySpeed(); play(); draw(t); }
function skip(step) {
  const i = segmentAt(media.currentTime);
  // Like a music player: "previous" restarts the story unless it has only just begun.
  const target = step < 0 && media.currentTime - edition.segments[i].start > 3 ? i : i + step;
  if (edition.segments[target]) { media.currentTime = edition.segments[target].start; draw(edition.segments[target].start); }
}
function applySpeed() {
  audio.defaultPlaybackRate = video.defaultPlaybackRate = audio.playbackRate = video.playbackRate = speed;
  $('speed').textContent = speed + '×';
  $('speed').setAttribute('aria-label', `Playback speed, ${speed} times`);
}
function setMode(next) {
  if (next === media) return;
  const at = media.currentTime, playing = !media.paused;
  media.pause();
  media = next;
  media.currentTime = at;
  const watching = media === video;
  video.hidden = !watching;
  $('stage').hidden = watching;
  $('mode').setAttribute('aria-pressed', watching);
  applySpeed();
  if (playing) play();
}

for (const player of [audio, video]) {
  player.addEventListener('timeupdate', () => {
    if (player !== media || !edition) return;
    draw();
    if (!player.paused) localStorage.place = `${edition.id}|${Math.floor(player.currentTime)}`;
  });
  for (const event of ['play', 'pause', 'ended']) player.addEventListener(event, () => {
    if (player !== media) return;
    $('playicon').setAttribute('d', player.paused ? PLAY : PAUSE);
    $('play').setAttribute('aria-label', player.paused ? 'Play' : 'Pause');
    if (event === 'ended') localStorage.removeItem('place');
  });
}
$('play').onclick = () => edition && (media.paused ? play() : media.pause());
$('previous').onclick = () => edition && skip(-1);
$('next').onclick = () => edition && skip(1);
$('seek').oninput = e => { if (edition) { media.currentTime = +e.target.value; draw(+e.target.value); } };
$('speed').onclick = () => { speed = SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length]; localStorage.speed = speed; applySpeed(); };
$('mode').onclick = () => edition && setMode(media === audio ? video : audio);
$('editions').onchange = e => open(e.target.value).catch(() => { $('editions').value = edition.id; });

if ('mediaSession' in navigator) {
  const on = (name, run) => { try { navigator.mediaSession.setActionHandler(name, run); } catch {} };
  on('play', play);
  on('pause', () => media.pause());
  on('previoustrack', () => skip(-1));
  on('nexttrack', () => skip(1));
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
refresh();
