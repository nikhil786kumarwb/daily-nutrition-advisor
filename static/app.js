'use strict';
/* Daily Nutrition Advisor - front end. All calculations come from the Flask API (/api/calculate). */
const $ = (id) => document.getElementById(id);
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
const LETTER = { breakfast: 'b', lunch: 'l', snack: 's', dinner: 'd' };
const MEAL_NAMES = { b: 'Breakfast', l: 'Lunch', s: 'Snack', d: 'Dinner' };
const DIET_LABEL = { veg: 'Vegetarian', nonveg: 'Non-vegetarian', vegan: 'Vegan' };
const GOAL_LABEL = { loss: 'aiming to lose weight', maintain: 'staying at the same weight', gain: 'aiming to gain weight' };
const SOURCES = { veg: 'paneer, dal, curd, chana, sprouts and milk', nonveg: 'eggs, chicken, fish, dal and curd', vegan: 'tofu, soya chunks, lentils, chickpeas and peanuts' };

let user = null, photos = {}, plan = null, profile = null;
let eaten = new Set(), glasses = 0, seen = {}, extraKcal = 0;
let aiAvailable = false, history = [], lastScan = null, grocery = null;
const dishName = (o) => (L.lang === 'hi' && o.name_hi) || o.name;

/* ---------- helpers ---------- */
async function api(path, body, method) {
  const res = await fetch(path, { method: method || (body ? 'POST' : 'GET'), headers: body ? { 'Content-Type': 'application/json' } : undefined, body: body ? JSON.stringify(body) : undefined });
  let data = {};
  try { data = await res.json(); } catch (e) { /* empty body */ }
  if (!res.ok) throw Object.assign(new Error(data.error || 'Something went wrong. Please try again.'), { status: res.status });
  return data;
}
let toastTimer;
function toast(msg, isErr) {
  const t = $('toast');
  t.textContent = msg; t.className = 'toast' + (isErr ? ' err' : ''); t.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => { t.hidden = true; }, 3800);
}
const isUser = () => user && user.role === 'user';

/* Pictures: a real photo in static/img/food/photos wins, otherwise the drawing, otherwise a default plate */
function foodImg(slug, name) {
  const src = photos[slug] ? `/static/img/food/photos/${slug}${photos[slug]}` : `/static/img/food/${slug}.svg`;
  return `<img src="${src}" alt="${esc(name)}" loading="lazy" data-slug="${esc(slug)}">`;
}
document.addEventListener('error', (e) => {
  const img = e.target;
  if (!(img instanceof HTMLImageElement) || !img.dataset.slug) return;
  const step = Number(img.dataset.step || 0);
  if (step === 0) { img.dataset.step = 1; img.src = `/static/img/food/${img.dataset.slug}.svg`; }
  else if (step === 1) { img.dataset.step = 2; img.src = '/static/img/food/default.svg'; }
}, true);

/* ---------- theme ---------- */
function setTheme(t) {
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem('theme', t); } catch (e) { /* private mode */ }
  $('themeBtn').textContent = t === 'dark' ? 'Light' : 'Dark';
  $('themeBtn').setAttribute('aria-label', t === 'dark' ? 'Switch to light mode' : 'Switch to dark mode');
}
$('themeBtn').addEventListener('click', () => setTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'));
setTheme(document.documentElement.dataset.theme || 'light');

/* ---------- form ---------- */
const radio = (n) => document.querySelector(`input[name="${n}"]:checked`).value;
function readForm() {
  return { age: $('age').value, gender: radio('gender'), height: $('height').value, weight: $('weight').value,
           activity: $('activity').value, goal: radio('goal'), diet: radio('diet') };
}
function fillForm(p) {
  if (!p) return;
  if (p.name !== undefined) $('name').value = p.name;
  ['age', 'height', 'weight'].forEach((k) => { if (p[k] !== undefined && p[k] !== null) $(k).value = p[k]; });
  if (p.activity !== undefined) $('activity').value = String(p.activity);
  ['gender', 'goal', 'diet'].forEach((k) => { const r = document.querySelector(`input[name="${k}"][value="${p[k]}"]`); if (r) r.checked = true; });
}
function showFormError(msg) { const e = $('formError'); e.textContent = msg || ''; e.hidden = !msg; }

$('nutritionForm').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  if (!$('name').value.trim()) { showFormError('Please enter your name.'); $('name').focus(); return; }
  showFormError('');
  const btn = $('buildBtn'); btn.disabled = true; btn.textContent = 'Building your plan...';
  try {
    await buildPlan({ save: true });
    try { localStorage.setItem('nutritionFormData', JSON.stringify({ name: $('name').value, ...readForm() })); } catch (e) { /* ignore */ }
    if (matchMedia('(max-width: 960px)').matches) $('resultsSection').scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth' });
  } catch (err) { showFormError(err.message); }
  btn.disabled = false; btn.textContent = 'Build my plan';
});

async function buildPlan({ save }) {
  const p = readForm();
  const r = await api('/api/calculate', { ...p, name: $('name').value.trim() });
  plan = r; profile = r.profile; seen = {}; eaten = new Set(); glasses = 0; extraKcal = 0;
  renderPlan();
  await loadDayLog();
  if (save) await savePlan();
}

/* ---------- plan ---------- */
function renderPlan() {
  const m = plan.metrics, mc = m.macros;
  $('emptyState').hidden = true; $('plan').hidden = false;
  $('welcomeUser').textContent = plan.name ? `${plan.name}'s plan` : 'Your plan';
  $('planSub').textContent = `${DIET_LABEL[profile.diet]}, ${GOAL_LABEL[profile.goal]}`;
  const wb = $('warnBox'); wb.hidden = !plan.warnings.length; wb.innerHTML = plan.warnings.map((w) => `<p>${esc(w)}</p>`).join('');
  $('calorieValue').textContent = m.calories.toLocaleString('en-IN');
  $('calorieBadge').textContent = m.badge;
  $('macroBar').innerHTML = `<i class="protein" style="width:${mc.protein_pct}%"></i><i class="carbs" style="width:${mc.carbs_pct}%"></i><i class="fats" style="width:${mc.fats_pct}%"></i>`;
  $('proteinValue').textContent = `${mc.protein_g} g (${mc.protein_pct}%)`;
  $('carbsValue').textContent = `${mc.carbs_g} g (${mc.carbs_pct}%)`;
  $('fatsValue').textContent = `${mc.fats_g} g (${mc.fats_pct}%)`;
  $('bmiValue').textContent = m.bmi.toFixed(1); $('bmiCategory').textContent = m.bmi_category;
  $('bmiPointer').style.left = `${m.bmi_pointer}%`;
  $('bmrLine').textContent = `Resting burn (BMR): ${m.bmr.toLocaleString('en-IN')} kcal. With your activity (TDEE): ${m.tdee.toLocaleString('en-IN')} kcal.`;
  $('waterValue').textContent = m.water_litres.toFixed(1);
  renderGlasses(); renderMeals(); renderWeek(); renderGoal();
  if (!$('weightInput').value) $('weightInput').value = profile.weight;
  $('plan').scrollTop = 0;
}

function renderMeals() {
  $('mealGrid').innerHTML = plan.meals.map((it, i) => `
    <article class="meal-card" data-i="${i}">
      <div class="meal-photo">${foodImg(it.slug, dishName(it))}<span class="meal-kicker">${esc(it.label)}</span><span class="meal-kcal">${it.calories} kcal</span></div>
      <div class="meal-body">
        <h4 class="meal-name">${esc(dishName(it))}</h4>
        <p class="meal-meta">${esc(it.portion_text)}</p>
        <div class="meal-macros"><span class="p">${it.protein_g} g protein</span><span class="c">${it.carbs_g} g carbs</span><span class="f">${it.fats_g} g fat</span></div>
        <div class="meal-actions">
          <button type="button" class="eat-btn" data-act="eat" aria-pressed="${eaten.has(i)}">${eaten.has(i) ? 'Eaten' : 'I ate this'}</button>
          <button type="button" class="swap" data-act="swap">Try another dish</button>
        </div>
      </div>
    </article>`).join('');
  const t = plan.meals.reduce((a, i) => ({ k: a.k + i.calories, p: a.p + i.protein_g, c: a.c + i.carbs_g, f: a.f + i.fats_g }), { k: 0, p: 0, c: 0, f: 0 });
  $('totalsLine').textContent = `These four dishes add up to about ${t.k} kcal, ${t.p} g protein, ${t.c} g carbs and ${t.f} g fats.`;
  updateEaten(false);
}

$('mealGrid').addEventListener('click', async (e) => {
  const btn = e.target.closest('button[data-act]');
  if (!btn) return;
  const i = Number(btn.closest('.meal-card').dataset.i);
  if (btn.dataset.act === 'eat') {
    eaten.has(i) ? eaten.delete(i) : eaten.add(i);
    renderMeals(); persistLog();
  } else {
    btn.disabled = true;
    try {
      const cur = plan.meals[i];
      const exclude = [...new Set([cur.slug, ...(seen[cur.meal] || [])])];
      const r = await api('/api/swap', { ...profile, meal: cur.meal, exclude });
      seen[cur.meal] = exclude; plan.meals[i] = r.item; eaten.delete(i);
      renderMeals(); persistLog(); savePlan();
    } catch (err) { toast(err.message, true); btn.disabled = false; }
  }
});

function mealsKcal() { return [...eaten].reduce((s, i) => s + (plan.meals[i] ? plan.meals[i].calories : 0), 0); }
function eatenKcal() { return mealsKcal() + extraKcal; }
function updateEaten() {
  if (!plan) return;
  const kcal = eatenKcal(), target = plan.metrics.calories, pct = Math.min(100, Math.round(kcal / target * 100));
  $('eatenText').textContent = `${kcal} kcal eaten`;
  $('eatenLeft').textContent = kcal <= target ? `${target - kcal} kcal left` : `${kcal - target} kcal over`;
  $('eatenFill').style.width = `${pct}%`;
  $('calRing').style.setProperty('--pct', pct);
}

function renderGlasses() {
  const n = plan ? plan.metrics.glasses : 0;
  $('glassRow').innerHTML = Array.from({ length: n }, (_, i) => `<button type="button" class="glass${i < glasses ? ' full' : ''}" data-i="${i}" aria-label="${L.f('glass_n', { n: i + 1 })}" aria-pressed="${i < glasses}"></button>`).join('');
  $('glassCount').textContent = n ? `${glasses} of ${n} glasses (250 ml each)` : 'Tap a glass each time you drink one';
}
$('glassRow').addEventListener('click', (e) => {
  const b = e.target.closest('.glass'); if (!b) return;
  const i = Number(b.dataset.i);
  glasses = glasses === i + 1 ? i : i + 1;
  renderGlasses(); persistLog();
});

function renderGoal() {
  const h = plan.metrics.healthy_range, v = { min: h.min_kg, max: h.max_kg, diff: h.diff_kg, weeks: h.weeks };
  let s = L.f(h.position === 'inside' ? 'healthy_inside' : h.position === 'above' ? 'healthy_above' : 'healthy_below', v);
  if (h.position === 'above' && h.weeks) s += L.f('weeks_loss', v);
  if (h.position === 'below' && h.weeks) s += L.f('weeks_gain', v);
  $('goalText').textContent = s;
}

function renderWeek() {
  $('weekGrid').innerHTML = plan.week.map((d) => `
    <div class="week-day"><b>${d.day}</b><div class="week-meals">${d.meals.map((m) =>
      `<div class="week-cell">${foodImg(m.slug, dishName(m))}<span>${esc(dishName(m))}<small>${m.calories} kcal</small></span></div>`).join('')}</div></div>`).join('');
}

$('printBtn').addEventListener('click', () => window.print());
$('resetBtn').addEventListener('click', () => {
  $('nutritionForm').reset(); try { localStorage.removeItem('nutritionFormData'); } catch (e) { /* ignore */ }
  plan = null; $('plan').hidden = true; $('emptyState').hidden = false; window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
});

/* ---------- daily log and saving ---------- */
function persistLog() {
  updateEaten();
  if (!plan) return;
  const letters = [...eaten].map((i) => LETTER[plan.meals[i].meal]).join('');
  if (isUser()) {
    api('/api/log', { date: today(), glasses, calories_consumed: eatenKcal(), meals_eaten: letters }).catch(() => {});
  } else {
    try { localStorage.setItem(`day-${today()}`, JSON.stringify({ glasses, letters, extra: extraKcal })); } catch (e) { /* ignore */ }
  }
}
async function loadDayLog() {
  let log = null;
  if (isUser()) { try { const r = await api(`/api/today?date=${today()}`); log = { glasses: r.log.glasses || 0, letters: r.log.meals_eaten || '', kcal: r.log.calories_consumed }; } catch (e) { /* ignore */ } }
  else { try { log = JSON.parse(localStorage.getItem(`day-${today()}`)); } catch (e) { /* ignore */ } }
  if (!log) return;
  glasses = Math.min(log.glasses || 0, plan.metrics.glasses);
  eaten = new Set(); plan.meals.forEach((m, i) => { if ((log.letters || '').includes(LETTER[m.meal])) eaten.add(i); });
  extraKcal = log.kcal !== undefined && log.kcal !== null ? Math.max(0, log.kcal - mealsKcal()) : (log.extra || 0);
  renderGlasses(); renderMeals();
}
async function savePlan() {
  if (!isUser() || !plan) return;
  try {
    const mc = plan.metrics.macros, mp = {};
    plan.meals.forEach((m) => { mp[m.meal] = { name: m.name, calories: m.calories }; });
    await api('/api/profile', profile);
    await api('/api/plan', { date: today(), calories: plan.metrics.calories, protein: mc.protein_g, carbs: mc.carbs_g, fats: mc.fats_g, bmi: plan.metrics.bmi, water: plan.metrics.water_litres, meal_plan: mp });
    persistLog(); loadUserPanels();
  } catch (e) { toast('Your plan is shown, but it could not be saved: ' + e.message, true); }
}

/* ---------- weight tracker ---------- */
async function getWeights() {
  if (isUser()) { try { return (await api('/api/history')).weights; } catch (e) { return []; } }
  try { return JSON.parse(localStorage.getItem('weights')) || []; } catch (e) { return []; }
}
$('addWeight').addEventListener('click', async () => {
  const w = parseFloat($('weightInput').value);
  if (!(w >= 30 && w <= 300)) { toast('Enter a weight between 30 and 300 kg.', true); return; }
  try {
    if (isUser()) await api('/api/weight', { date: today(), weight: w });
    else {
      const list = (JSON.parse(localStorage.getItem('weights') || '[]')).filter((x) => x.log_date !== today());
      list.push({ log_date: today(), weight: w }); list.sort((a, b) => a.log_date.localeCompare(b.log_date));
      localStorage.setItem('weights', JSON.stringify(list));
    }
    toast('Weight saved.'); renderChart(); if (isUser()) loadUserPanels();
  } catch (e) { toast(e.message, true); }
});
async function renderChart() {
  const pts = (await getWeights()).slice(-30);
  const box = $('chart');
  if (!pts.length) { box.innerHTML = '<p class="empty">Save your weight to start the chart.</p>'; $('logSummary').textContent = ''; return; }
  const W = 400, H = 170, pad = 30, vals = pts.map((p) => p.weight);
  const lo = Math.min(...vals) - 1, hi = Math.max(...vals) + 1;
  const x = (i) => pts.length === 1 ? W / 2 : pad + (W - pad * 2) * i / (pts.length - 1);
  const y = (v) => H - pad - (H - pad * 2) * (v - lo) / (hi - lo);
  const line = pts.map((p, i) => `${x(i).toFixed(1)},${y(p.weight).toFixed(1)}`).join(' ');
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Weight over time" style="color:var(--muted)">
    <line x1="${pad}" y1="${H - pad}" x2="${W - pad}" y2="${H - pad}" stroke="currentColor" opacity=".3"/>
    <polyline points="${line}" fill="none" stroke="var(--leaf)" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>
    ${pts.map((p, i) => `<circle cx="${x(i).toFixed(1)}" cy="${y(p.weight).toFixed(1)}" r="4.5" fill="var(--turmeric)" stroke="var(--surface)" stroke-width="2"/>`).join('')}
    <text x="${pad}" y="${H - 8}" font-size="11" fill="currentColor">${esc(pts[0].log_date.slice(5))}</text>
    <text x="${W - pad}" y="${H - 8}" font-size="11" fill="currentColor" text-anchor="end">${esc(pts[pts.length - 1].log_date.slice(5))}</text>
    <text x="${pad}" y="16" font-size="11" fill="currentColor">${hi.toFixed(0)} kg</text><text x="${pad}" y="${H - pad - 4}" font-size="11" fill="currentColor">${lo.toFixed(0)} kg</text></svg>`;
  const d = vals[vals.length - 1] - vals[0];
  $('logSummary').textContent = pts.length > 1 ? `${Math.abs(d).toFixed(1)} kg ${d < 0 ? 'down' : d > 0 ? 'up' : 'no change'} since ${pts[0].log_date}.` : 'One entry so far. Add another tomorrow to see a trend.';
}

/* ---------- food finder ---------- */
let foodTimer;
async function loadFoods() {
  const q = $('foodSearch').value.trim();
  try {
    const diet = profile ? `&diet=${profile.diet}` : '';
    const { foods } = await api(`/api/foods?q=${encodeURIComponent(q)}${diet}`);
    $('foodResults').innerHTML = foods.length ? foods.slice(0, q ? 20 : 8).map((f) => `
      <li class="food-item">${foodImg(f.slug, dishName(f))}<div><strong>${esc(dishName(f))}</strong><small>${f.protein_g} g protein, ${f.carbs_g} g carbs, ${f.fats_g} g fat</small></div><div class="kc">${f.calories}<small>kcal</small></div></li>`).join('')
      : '<li class="empty">No dish found. Try another word.</li>';
  } catch (e) { $('foodResults').innerHTML = '<li class="empty">Could not load foods.</li>'; }
}
$('foodSearch').addEventListener('input', () => { clearTimeout(foodTimer); foodTimer = setTimeout(loadFoods, 220); });

/* ---------- assistant ---------- */
function addMsg(text, who) { const d = document.createElement('div'); d.className = `msg ${who}`; d.textContent = text; $('chatLog').appendChild(d); $('chatLog').scrollTop = $('chatLog').scrollHeight; return d; }
function chatContext() {
  if (!plan) return { lang: L.lang };
  const m = plan.metrics;
  return { age: profile.age, gender: profile.gender, goal: profile.goal, diet: profile.diet, calories: m.calories, protein_g: m.macros.protein_g, water_litres: m.water_litres, bmi: m.bmi, bmi_category: m.bmi_category, lang: L.lang };
}
/* Basic answers that work without the AI (used when no API key is set) */
async function localAnswer(q) {
  const t = q.toLowerCase(), need = 'Build your plan first (the form on the left), then I can give numbers made for you.';
  const meal = ['breakfast', 'lunch', 'snack', 'dinner'].find((m) => t.includes(m));
  if (/calorie|kcal|protein in|how much .* in /.test(t) && /\bin\b|of\b/.test(t)) {
    const words = t.replace(/[^a-z ]/g, ' ').split(/\s+/).filter((w) => w.length > 2 && !['how', 'many', 'much', 'calories', 'calorie', 'kcal', 'the', 'are', 'there', 'protein', 'does', 'have', 'has'].includes(w));
    for (const w of words.reverse()) {
      const { foods } = await api(`/api/foods?q=${encodeURIComponent(w.replace(/s$/, ''))}`);
      if (foods.length) { const f = foods[0]; return `${f.name}: about ${f.calories} kcal, ${f.protein_g} g protein, ${f.carbs_g} g carbs and ${f.fats_g} g fat in one serving.`; }
    }
    return 'I could not find that food in my list. Try the "Find a food" box with a simpler word like dal, egg or paneer.';
  }
  if (meal) { if (!plan) return need; const it = plan.meals.find((m) => m.meal === meal); return `For ${meal} your plan suggests ${it.name} (${it.portion_text}, about ${it.calories} kcal). Tap "Try another dish" on its card if you want a different one.`; }
  if (t.includes('protein')) { if (!plan) return need; return `Aim for about ${plan.metrics.macros.protein_g} g of protein a day. Good sources for you: ${SOURCES[profile.diet]}.`; }
  if (t.includes('water')) { if (!plan) return need; return `You need about ${plan.metrics.water_litres.toFixed(1)} litres a day, which is ${plan.metrics.glasses} glasses of 250 ml. Drink more on hot days or when you exercise.`; }
  if (/lose|loss|fat|slim/.test(t)) return 'Eat a modest deficit, keep protein high, walk 30 to 45 minutes daily, sleep 7 to 8 hours and aim to lose about 0.5 kg a week. Crash diets backfire.';
  if (/gain|bulk|muscle/.test(t)) return 'Eat a small surplus, spread protein over all meals, add strength training 3 to 4 days a week and aim to gain about 0.25 to 0.35 kg a week.';
  if (t.includes('bmi')) { if (!plan) return need; return `Your BMI is ${plan.metrics.bmi.toFixed(1)} (${plan.metrics.bmi_category}). BMI is only a rough guide, so also look at how you feel, your energy and your waist size.`; }
  if (/calorie|kcal/.test(t)) { if (!plan) return need; return `Your daily target is ${plan.metrics.calories} kcal (${plan.metrics.badge.toLowerCase()}).`; }
  return 'I can only answer basic nutrition questions until the AI is connected (the project owner needs to add a free GEMINI_API_KEY). Try one of the buttons above.';
}
async function ask(text) {
  const t = text.trim(); if (!t) return;
  addMsg(t, 'me');
  const wait = addMsg('Thinking...', 'bot');
  try {
    if (aiAvailable) {
      history.push({ role: 'user', content: t });
      try {
        const r = await api('/api/ai/chat', { messages: history.slice(-12), context: chatContext() });
        history.push({ role: 'assistant', content: r.reply }); wait.textContent = r.reply;
      } catch (err) {
        history.pop();
        if (err.status === 503) { aiAvailable = false; setAiStatus(); wait.textContent = await localAnswer(t); }
        else wait.textContent = err.message;
      }
    } else wait.textContent = await localAnswer(t);
  } catch (e) { wait.textContent = 'Sorry, I could not answer that right now.'; }
  $('chatLog').scrollTop = $('chatLog').scrollHeight;
}
function setAiStatus() {
  $('aiStatus').textContent = aiAvailable ? 'AI is on. Ask me anything: food, fitness, study habits or any other question. I am not a doctor, so check health worries with one.'
    : 'The AI is not connected, so I only know basic nutrition. Add a free GEMINI_API_KEY (or ANTHROPIC_API_KEY) on the server to answer every question and to scan food photos.';
}
$('chatForm').addEventListener('submit', (e) => { e.preventDefault(); const v = $('chatInput').value; $('chatInput').value = ''; ask(v); });
$('chips').addEventListener('click', (e) => { const c = e.target.closest('.chip'); if (c) ask(c.dataset.q); });
addMsg('Hi! Pick a question above or type your own.', 'bot');

/* ---------- food photo scan ---------- */
function shrinkImage(blob) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(blob), img = new Image();
    img.onload = () => {
      const k = Math.min(1, 1280 / Math.max(img.width, img.height)), c = document.createElement('canvas');
      c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url); resolve(c.toDataURL('image/jpeg', 0.85));
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error('That file could not be read as a photo.')); };
    img.src = url;
  });
}
async function scanBlob(blob) {
  const box = $('scanResult'); box.hidden = false; lastScan = null;
  box.innerHTML = '<p><span class="spinner" aria-hidden="true"></span>Looking at your food...</p>';
  try {
    const dataUrl = await shrinkImage(blob);
    const { result } = await api('/api/ai/food-image', { image: dataUrl, media_type: 'image/jpeg' });
    if (!result.is_food) { box.innerHTML = `<img class="preview" src="${dataUrl}" alt="Your photo"><div><p><strong>No food found.</strong></p><p class="muted">${esc(result.notes || 'Try a clearer photo with the food in the middle.')}</p></div>`; return; }
    lastScan = result;
    const t = result.total;
    box.innerHTML = `<img class="preview" src="${dataUrl}" alt="Your photo">
      <div><ul class="scan-items">${result.items.map((i) => `<li><strong>${esc(i.name)}</strong><span>${i.calories} kcal</span><small>${esc(i.portion)}. ${i.protein_g} g protein, ${i.carbs_g} g carbs, ${i.fats_g} g fat</small></li>`).join('')}</ul>
      <p class="scan-total">${t.calories} kcal in total</p>
      <p class="muted">${t.protein_g} g protein, ${t.carbs_g} g carbs, ${t.fats_g} g fat. Confidence: ${esc(result.confidence)}. ${esc(result.notes)}</p>
      <div class="actions"><button type="button" class="btn btn-primary" data-act="add-scan">Add ${t.calories} kcal to today</button></div>
      <p class="muted small">Estimated from a photo, so real values can differ a lot. Do not rely on this for medical needs.</p></div>`;
  } catch (err) { box.innerHTML = `<p role="alert"><strong>${esc(err.message)}</strong></p>`; }
}
$('scanResult').addEventListener('click', (e) => {
  if (!e.target.closest('[data-act=add-scan]') || !lastScan) return;
  if (!plan) { toast('Build your plan first so I can track your calories.', true); return; }
  extraKcal += lastScan.total.calories; lastScan = null;
  e.target.closest('[data-act=add-scan]').disabled = true;
  persistLog(); toast('Added to today\'s calories.');
});
for (const id of ['photoCapture', 'photoPick']) $(id).addEventListener('change', (e) => { const f = e.target.files[0]; e.target.value = ''; if (f) scanBlob(f); });
$('pickPhoto').addEventListener('click', () => $('photoPick').click());
let camStream = null;
function stopCam() { if (camStream) camStream.getTracks().forEach((t) => t.stop()); camStream = null; }
$('takePhoto').addEventListener('click', async () => {
  if (matchMedia('(pointer: coarse)').matches) { $('photoCapture').click(); return; }      // phones open their camera app
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { toast('The camera is not available here. Use "Choose from gallery".', true); return; }
  try {
    camStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false });
    $('camVideo').srcObject = camStream; $('camDialog').showModal();
  } catch (e) { toast('Could not open the camera. Allow camera access or choose a photo instead.', true); }
});
$('camShoot').addEventListener('click', () => {
  const v = $('camVideo'); if (!v.videoWidth) return;
  const c = document.createElement('canvas'); c.width = v.videoWidth; c.height = v.videoHeight; c.getContext('2d').drawImage(v, 0, 0);
  c.toBlob((b) => { $('camDialog').close(); if (b) scanBlob(b); }, 'image/jpeg', 0.9);
});
$('camCancel').addEventListener('click', () => $('camDialog').close());
$('camDialog').addEventListener('close', stopCam);

/* ---------- grocery list ---------- */
const grChecked = new Set(JSON.parse(localStorage.getItem('grChecked') || '[]'));
function groceryText() {
  if (!grocery) return '';
  const days = document.querySelector('input[name=grDays]:checked').value;
  const lines = [`${L.t('Grocery list for')} ${L.t(days === '1' ? 'Today' : days + ' days')}`];
  for (const c of grocery.categories) {
    lines.push('', L.lang === 'hi' ? c.name_hi : c.name);
    for (const i of c.items) lines.push(`- ${L.lang === 'hi' ? i.name_hi : i.name}: ${i.qty} ${L.t(i.unit)}`);
  }
  return lines.join('\n');
}
function renderGrocery() {
  if (!grocery || !grocery.categories.length) { $('grBody').innerHTML = '<p class="empty">Could not make the list.</p>'; return; }
  const hi = L.lang === 'hi';
  $('grBody').innerHTML = grocery.categories.map((c) => `<div><h3>${esc(hi ? c.name_hi : c.name)}</h3><ul class="gr-list">${c.items.map((i) =>
    `<li class="${grChecked.has(i.key) ? 'done' : ''}"><label><input type="checkbox" data-key="${esc(i.key)}" ${grChecked.has(i.key) ? 'checked' : ''}><span>${esc(hi ? i.name_hi : i.name)}</span></label><b>${i.qty} ${esc(L.t(i.unit))}</b></li>`).join('')}</ul></div>`).join('');
  $('grWa').href = 'https://wa.me/?text=' + encodeURIComponent(groceryText());
}
async function buildGrocery() {
  const days = Number(document.querySelector('input[name=grDays]:checked').value), items = [];
  plan.week.slice(0, days).forEach((d, i) => (i === 0 ? plan.meals : d.meals).forEach((m) => items.push({ slug: m.slug, portion: m.portion })));
  $('grBody').innerHTML = '<p class="muted">Making your list...</p>';
  try { grocery = await api('/api/grocery', { items }); renderGrocery(); } catch (e) { $('grBody').innerHTML = `<p class="empty">${esc(e.message)}</p>`; }
}
$('groceryBtn').addEventListener('click', () => {
  if (!plan) { toast('Build your plan first to make a grocery list.', true); return; }
  $('groceryDialog').showModal(); buildGrocery();
});
document.querySelectorAll('input[name=grDays]').forEach((r) => r.addEventListener('change', buildGrocery));
$('grClose').addEventListener('click', () => $('groceryDialog').close());
$('grBody').addEventListener('change', (e) => {
  const k = e.target.dataset.key; if (!k) return;
  e.target.checked ? grChecked.add(k) : grChecked.delete(k);
  e.target.closest('li').classList.toggle('done', e.target.checked);
  try { localStorage.setItem('grChecked', JSON.stringify([...grChecked])); } catch (err) { /* ignore */ }
});
$('grPrint').addEventListener('click', () => { document.body.classList.add('print-grocery'); window.print(); });
window.addEventListener('afterprint', () => document.body.classList.remove('print-grocery'));
$('grCopy').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText(groceryText()); toast('Copied to the clipboard.'); } catch (e) { toast('Could not copy. Select the text and copy it yourself.', true); }
});

/* ---------- language and voice ---------- */
function applyLanguage(next) {
  L.set(next);
  $('langBtn').textContent = L.lang === 'hi' ? 'English' : 'हिंदी';
  if (plan) renderPlan();
  loadFoods();
  if ($('groceryDialog').open && grocery) renderGrocery();
}
$('langBtn').addEventListener('click', () => applyLanguage(L.lang === 'hi' ? 'en' : 'hi'));
const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
$('micBtn').addEventListener('click', () => {
  if (!SpeechRec) { toast('Voice input is not supported in this browser. Try Chrome or Edge.', true); return; }
  const rec = new SpeechRec(), btn = $('micBtn');
  rec.lang = L.lang === 'hi' ? 'hi-IN' : 'en-IN'; rec.interimResults = false; rec.maxAlternatives = 1;
  btn.disabled = true; btn.textContent = 'Listening...';
  rec.onresult = (e) => { $('chatInput').value = e.results[0][0].transcript; $('chatForm').requestSubmit(); };
  rec.onerror = () => toast('I could not hear you. Check the microphone permission and try again.', true);
  rec.onend = () => { btn.disabled = false; btn.textContent = 'Mic'; };
  rec.start();
});

/* ---------- account ---------- */
const dlg = $('authDialog'); let registering = false;
function setAuthMode(reg) {
  registering = reg;
  $('authTitle').textContent = reg ? 'Create your account' : 'Log in';
  $('authSubmit').textContent = reg ? 'Create account' : 'Log in';
  $('authNameRow').hidden = !reg; $('authName').required = reg;
  $('authPassword').autocomplete = reg ? 'new-password' : 'current-password';
  $('authSwitch').textContent = reg ? 'Already have an account? Log in' : 'New here? Create an account';
  $('authError').hidden = true;
}
$('authSwitch').addEventListener('click', () => setAuthMode(!registering));
$('authCancel').addEventListener('click', () => dlg.close());
$('accountBtn').addEventListener('click', async () => {
  if (user) { await api('/api/logout', {}).catch(() => {}); user = null; updateAccountUi(); renderTeaser(); renderChart(); toast('Logged out.'); return; }
  setAuthMode(false); $('authForm').reset(); dlg.showModal(); $('authEmail').focus();
});
$('authForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const body = { email: $('authEmail').value, password: $('authPassword').value };
  if (registering) body.name = $('authName').value;
  $('authSubmit').disabled = true;
  try {
    const r = await api(registering ? '/api/register' : '/api/login', body);
    user = r.user; dlg.close(); updateAccountUi(); await afterLogin();
    toast(registering ? 'Account created. Your plans will now be saved.' : `Welcome back, ${user.name}.`);
  } catch (err) { const el = $('authError'); el.textContent = err.message; el.hidden = false; }
  $('authSubmit').disabled = false;
});
function updateAccountUi() {
  $('accountBtn').textContent = user ? 'Log out' : 'Log in';
  $('accountStatus').textContent = user ? (user.role === 'admin' ? 'Administrator' : user.name) : 'Guest mode';
}
async function afterLogin() {
  if (isUser()) {
    try {
      const { profile: p } = await api('/api/profile');
      if (p) { fillForm({ ...p, name: $('name').value || user.name }); await buildPlan({ save: false }); }
      else if (plan) await savePlan();               // a plan built as a guest is kept for the new account
      else if (!$('name').value) $('name').value = user.name;
    } catch (e) { /* no saved profile yet */ }
  }
  renderChart(); loadUserPanels();
}

/* ---------- logged-in panels: analytics (user) and admin ---------- */
function renderTeaser() {
  $('userPanels').innerHTML = '<section class="tool teaser"><p>Log in to keep streaks and earn badges.</p><button type="button" class="btn btn-primary" data-act="open-login">Log in</button></section>';
}
async function loadUserPanels() {
  if (isUser()) {
    try {
      let [r, a] = await Promise.all([api('/api/analytics'), api('/api/achievements')]);
      if (!r.tip && r.latest_plan) { await api('/api/tip', {}).catch(() => {}); r = await api('/api/analytics'); }
      $('userPanels').innerHTML = achievementsHtml(a) + analyticsHtml(r);
    } catch (e) { /* keep page usable */ }
  } else if (user && user.role === 'admin') {
    try { $('userPanels').innerHTML = await adminHtml(); } catch (e) { toast(e.message, true); }
  } else renderTeaser();
}
const DAY_NAMES = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
function achievementsHtml(a) {
  const flame = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#7a2e00" d="M12 2c1 4-3 5-3 9 0 2 1 3 2 3-1-3 2-4 3-7 3 2 5 5 5 8a7 7 0 0 1-14 0c0-4 3-6 4-9 1 1 1 2 1 2s1-3 2-6z"/></svg>';
  return `<section class="tool achv-panel" aria-labelledby="achH"><h2 id="achH">Streaks and badges</h2>
    <div class="achv-top"><div class="flame">${flame}<b>${a.streak}</b><span>day streak</span></div>
      <div class="stat-row"><div><strong>${a.best_streak}</strong><span>Best streak</span></div><div><strong>${a.days_logged}</strong><span>Days logged</span></div><div><strong>${a.earned_count} of ${a.badges.length}</strong><span>Badges earned</span></div></div></div>
    <h3>Last 7 days</h3>
    <div class="week-dots">${a.week.map((d) => `<div class="dot-day ${d.state}"><i></i><span>${DAY_NAMES[new Date(d.date + 'T12:00:00').getDay()]}</span></div>`).join('')}</div>
    <p class="muted small">Log your food or water every day to build a streak. Green means food and water were on target, yellow means you logged something.</p>
    <div class="badge-grid">${a.badges.map((b) => `<div class="bdg${b.earned ? ' on' : ''}"><strong>${esc(b.name)}</strong><span>${esc(b.desc)}</span><em>${b.earned ? 'Earned' : 'Locked'}</em></div>`).join('')}</div></section>`;
}
function analyticsHtml(r) {
  const s = r.summary, v = (x, u = '') => (x === null || x === undefined ? 'n/a' : x + u);
  const days = r.daily.filter((d) => d.target_calories).slice(-14);
  const bars = days.length ? days.map((d) => `<div class="bar"><span>${esc(d.date.slice(5))}</span><div class="bar-track"><i class="t" style="width:100%"></i><i class="v" style="width:${d.calories_consumed ? Math.min(100, Math.round(d.calories_consumed / d.target_calories * 100)) : 0}%"></i></div></div>`).join('') : '<p class="empty">Build a plan to start tracking.</p>';
  return `<section class="tool analytics-panel" aria-labelledby="anH"><h2 id="anH">Your last 30 days</h2>
    <div class="stat-row">
      <div><strong>${s.plans_saved}</strong><span>plans saved</span></div>
      <div><strong>${v(s.avg_calories_consumed)}</strong><span>avg kcal eaten</span></div>
      <div><strong>${v(s.calorie_adherence_pct, '%')}</strong><span>of calorie target met</span></div>
      <div><strong>${v(s.avg_glasses)}</strong><span>avg glasses a day</span></div>
      <div><strong>${v(s.weight_change, ' kg')}</strong><span>weight change</span></div></div>
    <div class="charts"><div><h3>Calories eaten against target</h3><div class="bars">${bars}</div></div>
    <div class="tip-box"><h3>Tip for you</h3><p>${r.tip ? esc(r.tip.generated_tip) : 'Save a plan to get your first tip.'}</p><p class="muted small">${r.tip ? 'Made by ' + esc(r.tip.model_used) : ''}</p>
    <div class="actions"><button type="button" class="btn btn-ghost" data-act="tip">New tip</button></div></div></div>
    <div class="actions"><a class="btn btn-primary" href="/api/report.pdf">Download PDF report</a><a class="btn btn-ghost" href="/api/report.csv">Download CSV</a></div></section>`;
}
async function adminHtml() {
  const [o, f] = await Promise.all([api('/api/admin/overview'), api('/api/admin/foods')]);
  const custom = f.foods.filter((x) => !x.builtin);
  return `<section class="tool admin-panel" aria-labelledby="adH"><h2 id="adH">Administrator</h2>
    <div class="stat-row"><div><strong>${o.total_users}</strong><span>users</span></div><div><strong>${o.total_plans}</strong><span>plans</span></div><div><strong>${o.total_weight_entries}</strong><span>weight entries</span></div><div><strong>${f.foods.length}</strong><span>dishes</span></div></div>
    <h3>Users</h3><div style="overflow:auto"><table class="data"><tr><th>Name</th><th>Email</th><th>Plans</th><th></th></tr>
    ${o.users.map((u) => `<tr><td>${esc(u.name)}</td><td>${esc(u.email)}</td><td>${u.plans}</td><td><button type="button" class="danger" data-act="del-user" data-id="${u.id}">Delete</button></td></tr>`).join('') || '<tr><td colspan="4" class="empty">No users yet.</td></tr>'}</table></div>
    <h3>Add a dish</h3>
    <form class="admin-form" id="foodForm">
      <input id="fName" placeholder="Dish name" required maxlength="80" aria-label="Dish name">
      <select id="fDiet" aria-label="Diet"><option value="veg">Vegetarian</option><option value="nonveg">Non-veg</option><option value="vegan">Vegan</option></select>
      <select id="fMeal" aria-label="Meal"><option value="b">Breakfast</option><option value="l">Lunch</option><option value="s">Snack</option><option value="d">Dinner</option><option value="ld">Lunch or dinner</option><option value="bs">Breakfast or snack</option></select>
      <input id="fKcal" type="number" placeholder="kcal" min="20" max="2000" required aria-label="Calories">
      <input id="fP" type="number" placeholder="protein g" min="0" step="0.1" required aria-label="Protein grams">
      <input id="fC" type="number" placeholder="carbs g" min="0" step="0.1" required aria-label="Carbs grams">
      <input id="fF" type="number" placeholder="fats g" min="0" step="0.1" required aria-label="Fat grams">
      <button class="btn btn-primary" type="submit">Add dish</button></form>
    <p class="muted small">Added dishes use a default picture. To give one a photo, save it as <code>static/img/food/photos/&lt;slug&gt;.jpg</code>.</p>
    ${custom.length ? `<table class="data"><tr><th>Your dishes</th><th>kcal</th><th>Slug</th><th></th></tr>${custom.map((x) => `<tr><td>${esc(x.name)}</td><td>${x.calories}</td><td><code>${esc(x.slug)}</code></td><td><button type="button" class="danger" data-act="del-food" data-id="${x.food_id}">Remove</button></td></tr>`).join('')}</table>` : ''}</section>`;
}
$('userPanels').addEventListener('click', async (e) => {
  const b = e.target.closest('[data-act]'); if (!b) return;
  try {
    if (b.dataset.act === 'open-login') { $('accountBtn').click(); return; }
    if (b.dataset.act === 'tip') { b.disabled = true; await api('/api/tip', {}); await loadUserPanels(); }
    if (b.dataset.act === 'del-user' && confirm('Delete this user and all their data?')) { await api(`/api/admin/users/${b.dataset.id}`, undefined, 'DELETE'); await loadUserPanels(); }
    if (b.dataset.act === 'del-food' && confirm('Remove this dish?')) { await api(`/api/admin/foods/${b.dataset.id}`, undefined, 'DELETE'); await loadUserPanels(); }
  } catch (err) { toast(err.message, true); b.disabled = false; }
});
$('userPanels').addEventListener('submit', async (e) => {
  if (e.target.id !== 'foodForm') return;
  e.preventDefault();
  try {
    const r = await api('/api/admin/foods', { name: $('fName').value, diet: $('fDiet').value, meals: $('fMeal').value, calories: $('fKcal').value, protein_g: $('fP').value, carbs_g: $('fC').value, fats_g: $('fF').value });
    toast(`Dish added. Its picture name is ${r.slug}.`); await loadUserPanels(); loadFoods();
  } catch (err) { toast(err.message, true); }
});

/* ---------- start ---------- */
(async function init() {
  try { applyLanguage(localStorage.getItem('lang') === 'hi' ? 'hi' : 'en'); } catch (e) { /* default English */ }
  try { photos = await api('/api/photos'); } catch (e) { photos = {}; }
  $('collage').innerHTML = ['thali', 'idli-sambar', 'fruit-bowl', 'palak-paneer'].map((s) => foodImg(s, '')).join('').replace(/alt=""/g, 'alt="" aria-hidden="true"');
  try { fillForm(JSON.parse(localStorage.getItem('nutritionFormData'))); } catch (e) { /* none saved */ }
  try { const me = await api('/api/me'); user = me.user; } catch (e) { user = null; }
  updateAccountUi();
  try { aiAvailable = (await api('/api/ai/status')).available; } catch (e) { aiAvailable = false; }
  setAiStatus(); loadFoods(); renderChart();
  if (user) await afterLogin(); else renderTeaser();
  if ('serviceWorker' in navigator && location.protocol.startsWith('http')) navigator.serviceWorker.register('/static/sw.js').catch(() => {});
})();
