const $ = (selector) => document.querySelector(selector);
let currentPlan = null;

function escapeHtml(value) {
  return String(value).replace(/[&<>'"]/g, (character) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;'
  })[character]);
}

async function request(url, options = {}) {
  const response = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...options
  });
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || `Request failed: ${response.status}`);
  return body;
}

function message(text, type = '') {
  const target = $('#message');
  target.textContent = text;
  target.className = type;
}

function renderPlan(plan) {
  currentPlan = plan;
  $('#result').classList.remove('hidden');
  $('#plan-title').textContent = `${plan.golden_path}@${plan.golden_path_version}`;
  $('#status').textContent = plan.status;
  $('#status').className = `badge ${plan.status === 'POLICY_DENIED' ? 'denied' : 'passed'}`;
  $('#intent').innerHTML = Object.entries(plan.intent).map(([key, value]) =>
    `<div><dt>${escapeHtml(key.replaceAll('_', ' '))}</dt><dd>${escapeHtml(value)}</dd></div>`
  ).join('');
  $('#resources').innerHTML = plan.resources.map((resource) => `<li>${escapeHtml(resource)}</li>`).join('');
  $('#checks').innerHTML = plan.checks.map((check) => `
    <div class="check ${check.passed ? 'pass' : 'deny'}">
      <span>${check.passed ? '✓' : '×'}</span>
      <div><strong>${escapeHtml(check.policy)}</strong><p>${escapeHtml(check.message)}</p></div>
    </div>`).join('');
  $('#apply').disabled = plan.status === 'POLICY_DENIED';
}

async function generatePlan() {
  message('Translating request and evaluating policies…');
  $('#plan').disabled = true;
  try {
    const plan = await request('/api/plan', {
      method: 'POST',
      body: JSON.stringify({ prompt: $('#prompt').value, provider: $('#provider').value })
    });
    renderPlan(plan);
    message(`Plan ${plan.id} generated.`, 'success');
    await loadHistory();
  } catch (error) {
    message(error.message, 'error');
  } finally {
    $('#plan').disabled = false;
  }
}

async function applySimulation() {
  if (!currentPlan) return;
  $('#apply').disabled = true;
  try {
    const deployment = await request('/api/apply', {
      method: 'POST',
      body: JSON.stringify({ plan_id: currentPlan.id, mode: 'simulate', approved: true })
    });
    message(`Simulation ${deployment.id} is ${deployment.status}.`, 'success');
  } catch (error) {
    message(error.message, 'error');
  } finally {
    $('#apply').disabled = false;
  }
}

async function loadHistory() {
  try {
    const plans = await request('/api/plans');
    $('#history').innerHTML = plans.length ? plans.slice(0, 8).map((plan) => `
      <div class="history-row">
        <code>${escapeHtml(plan.id)}</code>
        <span>${escapeHtml(plan.intent.name)}</span>
        <span>${escapeHtml(plan.golden_path)}</span>
        <span class="badge ${plan.status === 'POLICY_DENIED' ? 'denied' : 'passed'}">${escapeHtml(plan.status)}</span>
      </div>`).join('') : '<p class="muted">No plans yet.</p>';
  } catch (error) {
    message(error.message, 'error');
  }
}

$('#plan').addEventListener('click', generatePlan);
$('#apply').addEventListener('click', applySimulation);
$('#refresh').addEventListener('click', loadHistory);
loadHistory();
