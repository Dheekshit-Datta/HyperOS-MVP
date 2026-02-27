// DOM elements
const commandInput = document.getElementById('commandInput');
const sendBtn = document.getElementById('sendBtn');
const voiceBtn = document.getElementById('voiceBtn');
const includeScreenshot = document.getElementById('includeScreenshot');
const status = document.getElementById('status');
const output = document.getElementById('output');
const closeBtn = document.getElementById('closeBtn');
const API_BASE = 'http://127.0.0.1:5000/api';

function updateStatus(state, text) {
  status.className = `status ${state}`;
  status.querySelector('.status-text').textContent = text;
}

function addCommandToOutput(command) {
  const commandDiv = document.createElement('div');
  commandDiv.className = 'command-sent';
  commandDiv.innerHTML = `
    <div style="color: #667eea; font-size: 12px; margin-bottom: 4px;">You:</div>
    <div style="font-size: 14px;">${escapeHtml(command)}</div>
  `;
  commandDiv.style.marginBottom = '12px';

  output.appendChild(commandDiv);
  output.scrollTop = output.scrollHeight;
}

function addResultToOutput(result, type) {
  const resultDiv = document.createElement('div');
  resultDiv.className = `command-result ${type}`;

  if (type === 'success') {
    resultDiv.innerHTML = `
      <div style="color: #00ff88; font-size: 12px; margin-bottom: 4px;">âœ“ Success</div>
      <div style="font-size: 13px;">${escapeHtml(result.interpretation?.understood || 'Task completed')}</div>
    `;
  } else if (type === 'warning') {
    resultDiv.innerHTML = `
      <div style="color: #ffaa00; font-size: 12px; margin-bottom: 4px;">âš  Needs confirmation</div>
      <div style="font-size: 13px;">${escapeHtml(result.interpretation?.understood || 'This action requires confirmation')}</div>
    `;
  } else {
    resultDiv.innerHTML = `
      <div style="color: #ff4444; font-size: 12px; margin-bottom: 4px;">âœ— Error</div>
      <div style="font-size: 13px;">${escapeHtml(result.error || 'Unknown error')}</div>
    `;
  }

  output.appendChild(resultDiv);
  output.scrollTop = output.scrollHeight;
}

function showConfirmation(result) {
  const confirmDiv = document.createElement('div');
  confirmDiv.className = 'command-result warning';

  const understood = result.interpretation?.understood || 'This action requires confirmation';
  const msg = result.interpretation?.confirmation_message || '';

  confirmDiv.innerHTML = `
    <div style="color: #ffaa00; font-size: 12px; margin-bottom: 8px;">âš  Confirmation Required</div>
    <div style="font-size: 13px; margin-bottom: 6px;">${escapeHtml(understood)}</div>
    ${msg ? `<div style="font-size: 12px; color: #bbb;">${escapeHtml(msg)}</div>` : ''}
    <div class="action-buttons">
      <button class="small-btn primary" data-action="confirm">Confirm</button>
      <button class="small-btn secondary" data-action="cancel">Cancel</button>
    </div>
  `;

  confirmDiv.querySelector('[data-action="confirm"]').addEventListener('click', () => confirmAction(true, result.interpretation));
  confirmDiv.querySelector('[data-action="cancel"]').addEventListener('click', () => confirmAction(false, result.interpretation));

  output.appendChild(confirmDiv);
  output.scrollTop = output.scrollHeight;
}

async function confirmAction(confirmed, interpretation) {
  if (!confirmed) {
    addResultToOutput({ error: 'Cancelled by user' }, 'error');
    return;
  }

  updateStatus('executing', 'Executing...');

  try {
    const result = await window.electronAPI.confirmCommand({ confirmed: true, interpretation });
    if (result.success) {
      updateStatus('success', 'âœ“ Complete');
      addResultToOutput(result, 'success');
    } else {
      updateStatus('error', 'âœ— Failed');
      addResultToOutput(result, 'error');
    }
    console.log("4. Parsed result:", result);
  } catch (error) {
    console.error("5. ERROR:", error);
    updateStatus('error', 'âœ— Error');
    addResultToOutput({ error: error.message }, 'error');
  }

  setTimeout(() => updateStatus('ready', 'Ready'), 2000);
}

async function sendCommand() {
  const command = commandInput.value.trim();
  console.log('1) User input:', command);
  if (!command) return;

  commandInput.value = '';
  updateStatus('executing', 'Executing command...');
  addCommandToOutput(command);
  console.log(`2) Sending to backend: ${API_BASE}/command`);

  try {
    const startTime = Date.now();
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 30000);

    const response = await fetch(`${API_BASE}/command`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        command,
        include_screenshot: !!includeScreenshot.checked,
        context: null
      }),
      signal: controller.signal
    });

    clearTimeout(timeoutId);

    const elapsed = Date.now() - startTime;
    console.log(`3) Response received in ${elapsed}ms:`, response.status);

    const result = await response.json();
    console.log('4) Parsed result:', result);

    if (result.success) {
      updateStatus('success', 'Complete');
      addResultToOutput(result, 'success');
      console.log('5) SUCCESS - Command completed');
    } else if (result.requires_confirmation) {
      updateStatus('waiting', 'Confirmation required');
      addResultToOutput(result, 'warning');
      showConfirmation(result);
      console.log('5) CONFIRM - Awaiting user confirmation');
    } else if (result.needs_clarification) {
      updateStatus('waiting', 'Needs clarification');
      addResultToOutput({ error: result.question || 'Please clarify your request' }, 'error');
      console.log('5) CLARIFY -', result.question || 'Please clarify your request');
    } else {
      updateStatus('error', 'Failed');
      addResultToOutput(result, 'error');
      console.log('5) ERROR -', result.error);
    }
  } catch (error) {
    console.error('FETCH ERROR:', error);
    console.error('   Error type:', error.name);
    console.error('   Error message:', error.message);
    updateStatus('error', 'Connection failed');
    addResultToOutput({ error: `Connection error: ${error.message}` }, 'error');
  }

  setTimeout(() => updateStatus('ready', 'Ready'), 3000);
}
function escapeHtml(str) {
  return String(str)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}

sendBtn.addEventListener('click', sendCommand);
commandInput.addEventListener('keypress', (e) => {
  if (e.key === 'Enter') sendCommand();
});

voiceBtn.addEventListener('click', () => {
  alert('Voice input coming soon!');
});

closeBtn.addEventListener('click', () => {
  window.electronAPI.minimizeWindow();
});


