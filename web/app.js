{
const $ = id => document.getElementById(id);
const clock = s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0');
const video = $('player'), still = matchMedia('(prefers-reduced-motion:reduce)').matches;

if (video) {
  const bar = $('seek'), lines = [...document.querySelectorAll('.lines button')], glow = $('glow').getContext('2d');
  const paint = () => { if (video.readyState > 1) glow.drawImage(video, 0, 0, 18, 32); };
  const play = () => video.paused ? video.play() : video.pause();
  const show = () => {
    const t = video.currentTime, d = video.duration || 1;
    if (document.activeElement !== bar || video.paused === false) bar.value = 1000 * t / d;
    bar.style.setProperty('--at', 100 * t / d + '%');
    $('time').textContent = clock(t) + ' / ' + clock(video.duration || 0);
    lines.forEach(b => b.toggleAttribute('data-on', !(video.paused && !t) && t >= +b.dataset.from - .15 && t < +b.dataset.to));
  };
  video.addEventListener('timeupdate', show);
  video.addEventListener('loadedmetadata', show);
  video.addEventListener('seeked', () => { show(); paint(); });
  video.addEventListener('click', play);
  $('play').onclick = play;
  for (const e of ['play', 'pause', 'ended']) video.addEventListener(e, () => {
    $('phone').toggleAttribute('data-playing', !video.paused);
    $('play').setAttribute('aria-label', video.paused ? 'Play' : 'Pause');
  });
  bar.oninput = () => { video.currentTime = bar.value / 1000 * (video.duration || 0); };
  $('mute').onclick = () => { video.muted = !video.muted; $('mute').textContent = video.muted ? 'Sound off' : 'Sound on'; };
  $('full').onclick = () => video.requestFullscreen();
  $('shorts').onclick = () => {
    const on = $('phone').toggleAttribute('data-shorts');
    $('shorts').setAttribute('aria-pressed', on);
  };
  lines.forEach(b => b.onclick = () => { video.currentTime = +b.dataset.from; video.play(); });
  if (!still) setInterval(() => { if (!video.paused) paint(); }, 200);      // the room takes the light of the film
  document.addEventListener('keydown', e => {
    if (e.target.closest('button,a,input,summary') || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === ' ') { e.preventDefault(); play(); }
    if (e.key === 'ArrowRight') video.currentTime += 2;
    if (e.key === 'ArrowLeft') video.currentTime -= 2;
  });
}

if ($('copy')) $('copy').onclick = async () => {
  await navigator.clipboard.writeText($('caption').textContent);
  $('copy').textContent = 'Copied';
  setTimeout(() => { $('copy').textContent = 'Copy caption'; }, 2000);
};

if ($('job')) setInterval(async () => {
  try {
    const job = (await (await fetch('/status')).json()).sort((a, b) => b.active - a.active)[0];
    if (!job || job.key !== $('job').dataset.key) { if (!video || video.paused) location.reload(); return; }
    $('percent').textContent = job.percent + '%';
    $('jobname').textContent = job.active ? 'Rendering now' : 'Paused';
    $('left').textContent = job.left;
    document.querySelectorAll('#job [data-shot]').forEach((s, i) => s.style.setProperty('--done', job.shots[i].done + '%'));
    document.querySelectorAll('[data-live]').forEach(i => { i.src = '/live/' + i.dataset.live + '?' + Date.now(); });
  } catch { $('jobname').textContent = 'Page is offline'; }
}, 12000);
}
