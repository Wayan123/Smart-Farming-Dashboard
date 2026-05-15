const state = {
  data: null,
  page: 'dashboard',
  timer: null,
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

function toast(message) {
  const host = $('#toastHost');
  const el = document.createElement('div');
  el.className = 'toast';
  el.textContent = message;
  host.appendChild(el);
  setTimeout(() => el.remove(), 3600);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok || payload.ok === false) {
    const error = new Error(payload.error || `HTTP ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return payload;
}

function setLoggedIn(active) {
  $('#loginScreen').classList.toggle('hidden', active);
  $('#appShell').classList.toggle('hidden', !active);
  if (active) {
    loadDashboard();
    state.timer = state.timer || setInterval(loadDashboard, 8000);
  } else if (state.timer) {
    clearInterval(state.timer);
    state.timer = null;
  }
}

async function login(event) {
  event.preventDefault();
  $('#loginError').hidden = true;
  try {
    await api('/api/login', {
      method: 'POST',
      body: JSON.stringify({ password: $('#passwordInput').value }),
    });
    setLoggedIn(true);
    toast('Login berhasil. Dashboard simulasi aktif.');
  } catch (error) {
    $('#loginError').hidden = false;
  }
}

async function logout() {
  await api('/api/logout', { method: 'POST', body: '{}' }).catch(() => null);
  setLoggedIn(false);
}

async function checkSession() {
  try {
    await api('/api/me');
    setLoggedIn(true);
  } catch (_) {
    setLoggedIn(false);
  }
}

async function loadDashboard() {
  try {
    const payload = await api('/api/dashboard');
    state.data = payload.data;
    renderAll();
  } catch (error) {
    if (error.status === 401) setLoggedIn(false);
    else toast(`Gagal refresh data: ${error.message}`);
  }
}

function renderAll() {
  const data = state.data;
  if (!data) return;
  $('#systemStatus').textContent = data.system.status;
  $('#systemMode').textContent = data.system.mode;
  $('#clockText').textContent = data.system.lastSync;
  renderFarmMap(data.zones);
  renderMetrics(data.metrics);
  renderPumps(data.pumps);
  renderPumpCards(data.pumps);
  renderAlerts(data.alerts);
  renderNodes(data.nodes);
  renderChart(data.chart);
  renderZones(data.zones);
  renderRules(data.rules);
  renderSensors(data);
  renderSchedule();
  renderParameters(data.parameters);
  renderLogs(data.commandLog);
}

function statusBadge(text, type = 'muted') {
  return `<span class="badge ${type}">${text}</span>`;
}

function renderFarmMap(zones) {
  const positions = ['zone-a', 'zone-b', 'zone-c', 'zone-d'];
  $('#farmMap').innerHTML = zones.slice(0, 4).map((zone, index) => {
    const open = zone.valve === 'OPEN';
    const active = zone.status === 'Aktif';
    return `<article class="zone-card ${positions[index] || 'zone-a'}">
      <h4>${zone.name} ${statusBadge(zone.status, active ? 'green' : 'amber')}</h4>
      <p>Soil Moisture</p>
      <strong>${zone.soil}%</strong>
      <p>${zone.relay} · Valve ${statusBadge(zone.valve, open ? 'blue' : 'muted')}</p>
    </article>`;
  }).join('');
}

function renderMetrics(metrics) {
  const cards = [
    ['Suhu', `${metrics.temperature} °C`, 'Thermo'],
    ['Kelembaban Udara', `${metrics.humidity}%`, 'Humid'],
    ['Curah Hujan', `${metrics.rainfall} mm`, 'Rain'],
    ['Last Update', `${metrics.lastUpdateSeconds} s`, 'Sync'],
    ['Risiko Jamur', `${metrics.fungalRisk}%`, metrics.fungalStatus],
  ];
  $('#metricRow').innerHTML = cards.map(([label, value, hint]) => `<article class="metric-card"><span>${label}</span><strong>${value}</strong><small>${hint}</small></article>`).join('');
}

function renderPumps(pumps) {
  $('#pumpList').innerHTML = pumps.map((pump) => `<article class="pump-item">
    <header><h4>${pump.name}</h4>${statusBadge(pump.status, pump.status === 'ON' ? 'green' : 'red')}</header>
    <div class="pump-meta"><span>${pump.pressure} Bar</span><span>${pump.current} A</span><span>${pump.type}</span></div>
    <div class="action-row" style="margin-top:12px"><button class="action-on" data-pump="${pump.id}" data-action="ON">ON</button><button class="action-off" data-pump="${pump.id}" data-action="OFF">OFF</button></div>
  </article>`).join('');
}

function renderPumpCards(pumps) {
  $('#pumpCards').innerHTML = pumps.map((pump) => `<section class="panel device-card">
    <div class="panel-head"><div><h3>${pump.name}</h3><p>${pump.type}</p></div>${statusBadge(pump.status, pump.status === 'ON' ? 'green' : 'red')}</div>
    <div class="metric-row" style="grid-template-columns:1fr 1fr"><div class="metric-card"><span>Tekanan</span><strong>${pump.pressure}</strong><small>Bar</small></div><div class="metric-card"><span>Arus</span><strong>${pump.current}</strong><small>Ampere</small></div></div>
    <div class="action-row"><button class="action-on" data-pump="${pump.id}" data-action="ON">ON</button><button class="action-off" data-pump="${pump.id}" data-action="OFF">OFF</button></div>
  </section>`).join('');
}

function renderAlerts(alerts) {
  const html = alerts.map((alert) => `<article class="alert-item">
    <div class="alert-icon ${alert.level}">${alert.level === 'critical' ? '!' : alert.level === 'warning' ? '△' : 'i'}</div>
    <div><h4>${alert.title}</h4><p>${alert.detail}</p></div>
    <span class="muted">${alert.time}</span>
  </article>`).join('');
  $('#alertList').innerHTML = html;
  $('#alertPageList').innerHTML = html || '<p class="muted">Belum ada alert.</p>';
}

function renderNodes(nodes) {
  $('#nodeRows').innerHTML = nodes.map((node) => `<tr><td>${node.name}</td><td>${node.rssi} dBm</td><td>${statusBadge(`${node.battery}%`, node.battery < 30 ? 'red' : 'green')}</td><td>${statusBadge(node.status, node.status === 'ONLINE' ? 'green' : 'red')}</td><td>${node.updated}</td></tr>`).join('');
}

function renderChart(chart) {
  const canvas = $('#soilChart');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const labels = chart[0].labels;
  const series = chart.slice(1);
  const width = canvas.width;
  const height = canvas.height;
  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = '#0a1615';
  ctx.fillRect(0, 0, width, height);
  const pad = { left: 48, right: 20, top: 24, bottom: 42 };
  ctx.strokeStyle = 'rgba(255,255,255,.08)';
  ctx.lineWidth = 1;
  for (let i = 0; i <= 5; i++) {
    const y = pad.top + ((height - pad.top - pad.bottom) * i / 5);
    ctx.beginPath(); ctx.moveTo(pad.left, y); ctx.lineTo(width - pad.right, y); ctx.stroke();
    ctx.fillStyle = '#8da9a1'; ctx.font = '12px IBM Plex Sans'; ctx.fillText(`${100 - i * 20}%`, 8, y + 4);
  }
  labels.forEach((label, i) => {
    const x = pad.left + ((width - pad.left - pad.right) * i / (labels.length - 1));
    ctx.fillStyle = '#8da9a1'; ctx.fillText(label, x - 16, height - 14);
  });
  series.forEach((item) => {
    ctx.strokeStyle = item.color;
    ctx.lineWidth = 3;
    ctx.beginPath();
    item.values.forEach((value, i) => {
      const x = pad.left + ((width - pad.left - pad.right) * i / (item.values.length - 1));
      const y = pad.top + (height - pad.top - pad.bottom) * (1 - value / 100);
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.stroke();
    const lastX = width - pad.right - 70;
    const lastY = 22 + series.indexOf(item) * 18;
    ctx.fillStyle = item.color;
    ctx.fillRect(lastX, lastY - 8, 12, 4);
    ctx.fillStyle = '#d9ebe6';
    ctx.fillText(item.name, lastX + 18, lastY);
  });
}

function renderZones(zones) {
  $('#zoneRows').innerHTML = zones.map((zone) => `<tr>
    <td><strong>${zone.name}</strong><br><small>${zone.description}</small></td>
    <td>${statusBadge(zone.status, zone.status === 'Aktif' ? 'green' : 'amber')}</td>
    <td>${zone.relay}<br><small>GPIO ${zone.pin}</small></td>
    <td>${statusBadge(zone.mode, 'blue')}</td>
    <td>${zone.duration} menit</td>
    <td>${zone.soil}%</td>
    <td><div class="action-row"><button class="action-on" data-zone="${zone.id}" data-action="ON">ON</button><button class="action-off" data-zone="${zone.id}" data-action="OFF">OFF</button><button class="secondary" data-edit-zone="${zone.id}">Edit</button></div></td>
  </tr>`).join('');
}

function renderRules(rules) {
  $('#ruleList').innerHTML = rules.map((rule) => `<article class="rule-card">
    <header><h3>${rule.name}</h3>${statusBadge(rule.enabled ? 'AKTIF' : 'NONAKTIF', rule.enabled ? 'green' : 'red')}</header>
    <div class="rule-code"><div><span>IF</span>${rule.conditions.map((c) => `${c.sensor} ${c.operator} ${c.value}`).join(` <strong>${rule.logic}</strong> `)}</div><div><span>THEN</span>${rule.actions.map((a) => `${a.device} ${a.action} ${a.duration}`).join(', ')}</div></div>
    <div class="action-row"><button class="secondary" data-edit-rule="${rule.id}">Edit</button><button class="action-off">Hapus</button></div>
  </article>`).join('');
}

function renderSensors(data) {
  const metrics = data.metrics;
  const cards = [
    ['Soil Moisture Min', `${Math.min(...data.zones.map((z) => Number(z.soil))).toFixed(1)}%`, 'Ambang rendah aktif'],
    ['Rain Sensor', metrics.rainStatus, `${metrics.rainfall} mm`],
    ['Leaf Wetness', `${metrics.leafWetness}%`, 'Kelembaban daun'],
    ['RSSI Terendah', `${Math.min(...data.nodes.map((n) => n.rssi))} dBm`, 'LoRa link'],
    ['Battery Terendah', `${Math.min(...data.nodes.map((n) => n.battery))}%`, 'Node lapangan'],
    ['Risiko Jamur', `${metrics.fungalRisk}%`, metrics.fungalStatus],
  ];
  $('#sensorCards').innerHTML = cards.map(([title, value, note]) => `<section class="panel device-card"><h3>${title}</h3><div class="metric-card"><strong>${value}</strong><small>${note}</small></div></section>`).join('');
}

function renderSchedule() {
  $('#scheduleGrid').innerHTML = [
    ['06:00', 'Irigasi pagi', 'Zona kering', '8 menit'],
    ['12:30', 'Cooling drip', 'Zona A/C', '5 menit'],
    ['16:45', 'Fertigasi A', 'Pompa Nutrisi', '3 menit'],
    ['Setelah hujan', 'Bilas hujan', 'P2', '5 menit'],
  ].map(([time, name, target, duration]) => `<article class="schedule-item"><h3>${time}</h3><p>${name}</p><strong>${target}</strong><p class="muted">${duration}</p></article>`).join('');
}

function renderParameters(parameters) {
  const form = $('#parameterForm');
  if (!form) return;
  Object.entries(parameters).forEach(([key, value]) => {
    const field = form.elements[key];
    if (field) field.value = value;
  });
}

function renderLogs(logs) {
  $('#commandRows').innerHTML = (logs || []).map((row) => `<tr><td>${row.time}</td><td>${row.actor}</td><td>${row.action}</td><td>${row.target}</td><td>${statusBadge(row.status, row.status === 'ACK' || row.status === 'SAVED' ? 'green' : 'amber')}</td></tr>`).join('') || '<tr><td colspan="5">Belum ada command manual.</td></tr>';
}

async function sendCommand(targetType, targetId, action) {
  const label = targetType === 'zone' ? 'valve zona' : 'pompa';
  if (!confirm(`Kirim perintah ${action} ke ${label}?`)) return;
  await api('/api/command', { method: 'POST', body: JSON.stringify({ targetType, targetId, action }) });
  toast(`Perintah ${action} terkirim.`);
  await loadDashboard();
}

async function saveZone(event) {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.currentTarget).entries());
  data.active = true;
  data.valve = 'CLOSE';
  data.status = 'Standby';
  await api('/api/zones', { method: 'POST', body: JSON.stringify(data) });
  toast('Zona/relay tersimpan.');
  await loadDashboard();
  showPage('zones');
}

async function saveRule(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const payload = {
    id: form.elements.id.value,
    name: form.elements.name.value,
    enabled: true,
    logic: new FormData(form).get('logic') || 'AND',
    conditions: [{ sensor: form.elements.sensor.value, operator: form.elements.operator.value, value: form.elements.value.value }],
    actions: [{ device: form.elements.device.value, action: form.elements.action.value, duration: form.elements.duration.value }],
  };
  await api('/api/rules', { method: 'POST', body: JSON.stringify(payload) });
  toast('Rule tersimpan.');
  await loadDashboard();
}

async function saveParameters(event) {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(event.currentTarget).entries());
  ['sensorReadInterval', 'serverSendInterval', 'defaultIrrigationDuration', 'rainFlushDuration', 'soilLowThreshold', 'soilHighThreshold'].forEach((key) => payload[key] = Number(payload[key]));
  await api('/api/parameters', { method: 'POST', body: JSON.stringify(payload) });
  toast('Parameter sistem tersimpan.');
  await loadDashboard();
}

function showPage(page) {
  state.page = page;
  $$('.page').forEach((el) => el.classList.toggle('active', el.id === `page-${page}`));
  $$('.nav-item').forEach((btn) => btn.classList.toggle('active', btn.dataset.page === page));
  $('.sidebar').classList.remove('open');
}

function exportLogs() {
  const logs = state.data?.commandLog || [];
  const rows = [['time', 'actor', 'action', 'target', 'status'], ...logs.map((r) => [r.time, r.actor, r.action, r.target, r.status])];
  const csv = rows.map((row) => row.map((v) => `"${String(v).replaceAll('"', '""')}"`).join(',')).join('\n');
  const blob = new Blob([csv], { type: 'text/csv' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'smart-farming-command-log.csv';
  a.click();
  URL.revokeObjectURL(url);
}

function wireEvents() {
  $('#loginForm').addEventListener('submit', login);
  $('#logoutBtn').addEventListener('click', logout);
  $('#refreshBtn').addEventListener('click', loadDashboard);
  $('#flushRainBtn').addEventListener('click', () => sendCommand('pump', 'pump-2', 'ON'));
  $('#zoneForm').addEventListener('submit', saveZone);
  $('#ruleForm').addEventListener('submit', saveRule);
  $('#parameterForm').addEventListener('submit', saveParameters);
  $('#exportLogBtn').addEventListener('click', exportLogs);
  $('#menuToggle').addEventListener('click', () => $('.sidebar').classList.toggle('open'));
  $('#mainNav').addEventListener('click', (event) => {
    const btn = event.target.closest('[data-page]');
    if (btn) showPage(btn.dataset.page);
  });
  document.addEventListener('click', (event) => {
    const jump = event.target.closest('[data-page-jump]');
    if (jump) showPage(jump.dataset.pageJump);
    const zoneBtn = event.target.closest('[data-zone]');
    if (zoneBtn) sendCommand('zone', zoneBtn.dataset.zone, zoneBtn.dataset.action);
    const pumpBtn = event.target.closest('[data-pump]');
    if (pumpBtn) sendCommand('pump', pumpBtn.dataset.pump, pumpBtn.dataset.action);
    const editZone = event.target.closest('[data-edit-zone]');
    if (editZone) {
      const zone = state.data.zones.find((item) => item.id === editZone.dataset.editZone);
      if (zone) {
        const form = $('#zoneForm');
        Object.entries(zone).forEach(([key, value]) => { if (form.elements[key]) form.elements[key].value = value; });
        toast(`Edit ${zone.name}`);
      }
    }
    const editRule = event.target.closest('[data-edit-rule]');
    if (editRule) {
      const rule = state.data.rules.find((item) => item.id === editRule.dataset.editRule);
      if (rule) {
        $('#ruleId').value = rule.id;
        $('#ruleForm').elements.name.value = rule.name;
        toast(`Edit ${rule.name}`);
      }
    }
  });
}

wireEvents();
checkSession();
