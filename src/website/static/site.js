const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

// Charts are drawn by the server, so their text and grid colors are set here for light and dark mode
function paintCharts() {
  document.querySelectorAll('.js-plotly-plot').forEach(chart => Plotly.relayout(chart, {
    'font.color': css('--label'), 'xaxis.gridcolor': css('--grid'), 'yaxis.gridcolor': css('--grid'),
    'xaxis.zerolinecolor': css('--grid'), 'yaxis.zerolinecolor': css('--grid'),
  }));
}
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', paintCharts);
// The charts draw in module scripts, which run after this file
addEventListener('DOMContentLoaded', paintCharts);

// After a trip, go to the wrong field, the message or the result
const outcome = document.getElementById('outcome');
if (outcome) {
  outcome.focus({ preventScroll: outcome.tagName === 'SECTION' });
  if (matchMedia('(max-width: 56rem)').matches) (outcome.closest('label') || outcome).scrollIntoView();
}

// An error goes away when its field is changed
document.addEventListener('input', event => {
  if (event.target.getAttribute('aria-invalid') !== 'true') return;
  event.target.removeAttribute('aria-invalid');
  event.target.removeAttribute('aria-describedby');
  document.getElementById('error')?.remove();
});

// A wide table can be scrolled by keyboard only while it overflows
const overflow = new ResizeObserver(entries => entries.forEach(({ target }) => {
  const box = target.closest('.scroll');
  if (box.scrollWidth > box.clientWidth) box.tabIndex = 0;
  else box.removeAttribute('tabindex');
}));
document.querySelectorAll('.scroll, .scroll > table').forEach(element => overflow.observe(element));

// Every slider shows its value and fills its track up to the thumb
const showSlider = input => {
  input.style.setProperty('--at', (input.value - input.min) / (input.max - input.min || 1));
  if (!input.closest('.hero')) input.closest('.slider').querySelector('output').value = input.value;
};
document.querySelectorAll('input[type=range]').forEach(showSlider);
document.addEventListener('input', event => {
  if (event.target.type === 'range') showSlider(event.target);
});

// Real glass bends what is behind its edges. Only Chromium can do that behind an element, others keep the blur.
if (navigator.userAgentData && !matchMedia('(prefers-reduced-transparency: reduce)').matches) {
  const NS = 'http://www.w3.org/2000/svg';
  const lenses = document.createElementNS(NS, 'svg');
  lenses.setAttribute('width', 0);
  lenses.setAttribute('height', 0);
  lenses.style.position = 'absolute';
  document.body.append(lenses);
  const shape = new ResizeObserver(entries => entries.forEach(({ target }) => {
    const { offsetWidth: w, offsetHeight: h } = target;
    if (!w || !h) return;
    const radius = Math.min(parseFloat(getComputedStyle(target).borderRadius) || 0, h / 2);
    const edge = Math.min(18, h / 4);
    // Red moves pixels sideways, blue up and down, and the gray middle leaves them alone
    const map = `<svg xmlns="${NS}" width="${w}" height="${h}"><defs>
      <linearGradient id="x"><stop stop-color="#000"/><stop offset="1" stop-color="#f00"/></linearGradient>
      <linearGradient id="y" x2="0" y2="1"><stop stop-color="#000"/><stop offset="1" stop-color="#00f"/></linearGradient></defs>
      <rect width="${w}" height="${h}" fill="url(#x)"/><rect width="${w}" height="${h}" fill="url(#y)" style="mix-blend-mode:screen"/>
      <rect x="${edge}" y="${edge}" width="${w - 2 * edge}" height="${h - 2 * edge}" rx="${Math.max(radius - edge, 0)}" fill="#800080" style="filter:blur(${edge / 2}px)"/></svg>`;
    const id = target.dataset.lens ||= `lens-${lenses.childElementCount}`;
    const filter = lenses.querySelector(`#${id}`) || lenses.appendChild(document.createElementNS(NS, 'filter'));
    filter.id = id;
    filter.setAttribute('color-interpolation-filters', 'sRGB');
    filter.innerHTML = `<feImage href="data:image/svg+xml,${encodeURIComponent(map)}" width="${w}" height="${h}" result="map"/>
      <feDisplacementMap in="SourceGraphic" in2="map" scale="-60" xChannelSelector="R" yChannelSelector="B"/>`;
    target.style.backdropFilter = `url(#${id}) blur(${target.matches('.panel') ? 10 : 5}px) saturate(1.6)`;
  }));
  document.querySelectorAll('.glass').forEach(element => shape.observe(element));
}

// Liquid sloshes for a moment after it moves
function slosh(battery) {
  battery.classList.add('moving');
  clearTimeout(battery.settle);
  battery.settle = setTimeout(() => battery.classList.remove('moving'), 900);
}

// The fluid follows the cursor
if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
  const release = kept => document.querySelectorAll('.battery.touched').forEach(battery => battery === kept || battery.classList.remove('touched'));
  document.documentElement.addEventListener('pointerleave', () => release());
  document.addEventListener('pointermove', event => {
    const battery = event.target.closest('.stage .battery, .upright');
    release(battery);
    if (!battery) return;
    const { left, top } = battery.querySelector('.fill').getBoundingClientRect();
    const cell = battery.querySelector('.cell');
    cell.style.setProperty('--x', `${event.clientX - left}px`);
    cell.style.setProperty('--y', `${event.clientY - top}px`);
    battery.classList.add('touched');
    slosh(battery);
  });
}

// Home page: age the two lab cells
const hero = document.querySelector('.hero');
if (hero) {
  const slider = hero.querySelector('input');
  const batteries = hero.querySelectorAll('.battery');
  const health = [hero.dataset.stored, hero.dataset.cycled].map(JSON.parse);
  const show = () => {
    ['stored', 'cycled'].forEach((name, i) => {
      const value = health[i][slider.value];
      hero.querySelector(`[data-for=${name}]`).value = value.toFixed(1);
      batteries[i].style.setProperty('--value', value);
      slosh(batteries[i]);
    });
    hero.querySelector('[data-for=day]').value = slider.value * 10;
    const [stored, cycled] = health.map(values => values[slider.value].toFixed(1));
    slider.setAttribute('aria-valuetext', `${slider.value * 10} days, stored ${stored}%, cycled ${cycled}%`);
  };
  slider.addEventListener('input', show);
  show();
}

// Battery page: the readings move the large battery
document.addEventListener('change', event => {
  if (event.target.name !== 'when') return;
  const { value, margin } = event.target.dataset;
  const battery = document.querySelector('.stage .battery');
  battery.style.setProperty('--value', Math.min(value, 100));
  battery.style.setProperty('--margin', margin);
  battery.classList.toggle('forecast', margin > 0);
  battery.classList.toggle('measured', margin <= 0);
});

// Battery page: a new cell or slider position updates the forecast in place
const labForm = document.querySelector('.lab-form');
if (labForm) {
  let latest = 0;
  labForm.addEventListener('change', async () => {
    const known = labForm.known;
    known.max = labForm.cell.selectedOptions[0].dataset.max;
    showSlider(known);
    const url = `?${new URLSearchParams(new FormData(labForm))}`;
    const result = document.getElementById('result');
    const request = ++latest;
    result.setAttribute('aria-busy', 'true');
    try {
      const response = await fetch(url);
      if (!response.ok) throw new Error(response.status);
      const page = new DOMParser().parseFromString(await response.text(), 'text/html');
      if (request !== latest) return;
      const chosen = [...result.querySelectorAll('[name=when]')].findIndex(radio => radio.checked);
      result.replaceChildren(...page.getElementById('result').childNodes);
      // Scripts in inserted HTML only run when they are created again
      result.querySelectorAll('script').forEach(old => {
        const script = document.createElement('script');
        script.textContent = old.textContent;
        old.replaceWith(script);
      });
      history.replaceState(null, '', url);
      paintCharts();
      const reading = result.querySelectorAll('[name=when]')[chosen];
      if (reading) {
        reading.checked = true;
        reading.dispatchEvent(new Event('change', { bubbles: true }));
      }
      const shown = result.querySelector('[name=when]:checked');
      if (shown) {
        const [label, value, margin] = [...shown.parentElement.querySelectorAll('span, strong, small')].map(part => part.textContent);
        const warning = result.querySelector('.notice')?.textContent;
        const status = `${result.querySelector('h2').textContent}. ${label} ${value} ${margin}`;
        document.querySelector('[role=status]').textContent = warning ? `${status}. ${warning}` : status;
      }
    } catch {
      if (request === latest) location.search = url;
    }
    if (request === latest) result.removeAttribute('aria-busy');
  });
}

// Forms that take a while say so, and cannot be sent twice
document.querySelectorAll('form[data-busy]').forEach(form => {
  const button = form.querySelector('button');
  const label = button.textContent;
  form.addEventListener('submit', () => {
    button.disabled = true;
    button.textContent = form.dataset.busy;
  });
  addEventListener('pageshow', () => {
    button.disabled = false;
    button.textContent = label;
  });
});
