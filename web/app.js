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
  drawScene();
  listStories();
  const at = resumePoint(id);
  if (at && at < data.duration - 5) media.currentTime = at;
  applySpeed();
  draw(at);
}

// The same scene is drawn for the video by draw_scene in media.py.
const BIRDS = [[92, 52, 8], [112, 42, 6], [300, 64, 7]];
const KITES = [[84, 62, '#e5482f'], [322, 48, '#10324a']];
const STARS = [[38, 40, 1.4], [70, 88, 1], [104, 24, 1.2], [150, 56, .9], [186, 16, 1.4], [232, 70, 1], [262, 30, 1.3],
  [300, 82, 1], [330, 22, 1.1], [366, 60, 1.4]];
function drawScene() {
  const sky = {
    morning: () => `<g class="flock">${BIRDS.map(([x, y, r]) =>
      `<path class="bird" stroke-width="1.4" d="M${x - 2 * r} ${y}q${r} ${-r} ${2 * r} 0q${r} ${-r} ${2 * r} 0"/>`).join('')}</g>`,
    afternoon: () => KITES.map(([x, y, colour]) =>
      `<g class="kite"><path class="string" d="M${x} ${y + 11}l5 11l-6 10l5 10"/><path fill="${colour}" d="M${x} ${y - 12}l10 12l-10 12l-10 -12z"/></g>`).join(''),
    evening: () => STARS.map(([x, y, r], i) =>
      `<path class="star" stroke-width="${2 * r}" style="animation-delay:-${i * 1.3}s" d="M${x} ${y}h.01"/>`).join(''),
  }[edition.edition]();
  const towers = (edition.skyline || []).map(([from, to, height, roof]) => {
    const left = 21 + 360 * from, right = 19 + 360 * to, width = right - left;
    const top = 190 - 88 * height, middle = (left + right) / 2;
    let shape = `<rect x="${left}" y="${top}" width="${width}" height="${190 - top}"/>`;
    if (roof === 1) shape += `<path d="M${left} ${top + .3}a${width / 2} ${width / 2} 0 0 1 ${width} 0z"/>`;
    if (roof === 2) for (const n of [1, 2, 3]) shape += `<rect x="${left + width * n / 8}" y="${top - 4 * n}" width="${width * (1 - n / 4)}" height="${4 * n + .3}"/>`;
    if (roof === 3) shape += `<rect x="${middle - .75}" y="${top - 16}" width="1.5" height="16.3"/>`;
    if (roof === 4) shape += `<path d="M${left} ${top + .3}L${right} ${top - 9}V${top + .3}z"/>`;
    const columns = Math.max(1, Math.floor((width - 3) / 6)), edge = middle - (columns * 6 - 3) / 2;
    for (let row = 0; row < Math.floor((190 - top - 8) / 9); row++)
      for (let column = 0; column < columns; column++)
        shape += `<rect class="pane" x="${edge + column * 6}" y="${top + 6 + row * 9}" width="3" height="4"/>`;
    return `<g class="tower" data-from="${from}" data-to="${to}">${shape}</g>`;
  });
  $('scene').innerHTML = `${sky}<circle id="sun" r="17"/>${towers.join('')}`;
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
      if (segment.story.image) item.prepend(picture(segment.story));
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
// Photos come straight from the newspaper's website. If one is missing, the page simply closes the gap.
const picture = story => {
  const image = el('img', { src: story.image, alt: '', loading: 'lazy', referrerPolicy: 'no-referrer' });
  image.onerror = () => image.remove();
  return image;
};
const link = (story, text) => el('a', { href: story.link, target: '_blank', rel: 'noopener', textContent: text });
const source = story => el('p', { className: 'source' }, link(story, `Full story in ${story.paper}`), `, ${published(story)}`);

const published = story => {
  const when = new Date(story.time), zone = { timeZone: 'Asia/Kolkata' };
  const day = when.toLocaleDateString('en-CA', zone) === edition.date ? '' : when.toLocaleDateString('en-IN', { ...zone, weekday: 'short' }) + ' ';
  return day + when.toLocaleTimeString('en-IN', { ...zone, hour: 'numeric', minute: '2-digit' });
};

const segmentAt = t => edition.segments.findLastIndex(s => s.start <= t + 0.05);

function draw(t = media.currentTime) {
  if (!edition) return;
  const progress = Math.min(1, t / edition.duration);
  $('sun').setAttribute('cx', 20 + 360 * progress);
  $('sun').setAttribute('cy', 165 - 135 * Math.sin(Math.PI * progress));
  for (const tower of document.querySelectorAll('.tower')) {
    tower.classList.toggle('heard', progress >= +tower.dataset.from && t > 0);
    tower.classList.toggle('now', progress >= +tower.dataset.from && progress < +tower.dataset.to);
  }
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
  const image = segment.story?.image || '';
  if ($('photo').dataset.of !== image) {
    $('photo').dataset.of = image;
    $('photo').hidden = !image;
    if (image) $('photo').src = image; else $('photo').removeAttribute('src');
  }
  $('caption').textContent = cue[1];
  for (const item of document.querySelectorAll('.story')) item.classList.toggle('current', +item.dataset.start === segment.start);
  if ('mediaSession' in navigator) {
    navigator.mediaSession.metadata = new MediaMetadata({
      title: segment.headline, artist: segment.label, album: nameOf(edition),
      artwork: [image ? { src: image, sizes: '640x360' } : { src: 'icon-512.png', sizes: '512x512', type: 'image/png' }],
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
$('photo').onerror = () => { $('photo').hidden = true; };
$('play').onclick = () => edition && (media.paused ? play() : media.pause());
$('previous').onclick = () => edition && skip(-1);
$('next').onclick = () => edition && skip(1);
// Tap a building, or the sky above it, to hear that story.
$('scene').onclick = e => {
  if (!edition) return;
  const box = $('scene').getBoundingClientRect();
  const spot = ((e.clientX - box.left) / box.width * 400 - 20) / 360;
  const story = edition.segments.findLast(s => s.start / edition.duration <= Math.max(0, spot));
  if (story) playFrom(story.start);
};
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
