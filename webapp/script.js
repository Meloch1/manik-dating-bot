/* ==========================================================================
   NEKTOMEME STUDIO v2.0 - FRONTEND ENGINE & AUDIO BRIDGE
   ========================================================================== */

// --- Global App State ---
const state = {
    panes: [],
    soundboardVol: 0.8,
    operatorMicActive: false,
    globalBeaconActive: true,
    audioCtx: null,
    micStream: null,
    micGainNode: null,
    beaconOsc: null,
    soundCategory: 'memes',
    stealthSettings: {
        maskWebView: true,
        canvasNoise: true,
        fskBeacon: true,
        proxyList: ''
    }
};

// Built-in Soundboard Clips (Synthesized / Audio Effects)
const soundLibrary = {
    memes: [
        { id: 'm1', name: '💀 BRUH Sound', key: '1', icon: 'solar:bomb-bold-duotone', type: 'bruh' },
        { id: 'm2', name: '🚨 Censor Beep', key: '2', icon: 'solar:bell-bold-duotone', type: 'beep' },
        { id: 'm3', name: '📢 Airhorn', key: '3', icon: 'solar:volume-loud-bold-duotone', type: 'airhorn' },
        { id: 'm4', name: '😱 Screaming Cat', key: '4', icon: 'solar:cat-bold-duotone', type: 'scream' },
        { id: 'm5', name: '🎯 Metal Pipe', key: '5', icon: 'solar:tuning-square-bold-duotone', type: 'pipe' },
        { id: 'm6', name: '🤡 Circus Meme', key: '6', icon: 'solar:mask-sad-bold-duotone', type: 'circus' }
    ],
    sfx: [
        { id: 's1', name: '🚪 Door Knock', key: '7', icon: 'solar:door-bold-duotone', type: 'knock' },
        { id: 's2', name: '⚡ Laser Blaster', key: '8', icon: 'solar:bolt-bold-duotone', type: 'laser' },
        { id: 's3', name: '💰 Coin Chime', key: '9', icon: 'solar:card-bold-duotone', type: 'coin' },
        { id: 's4', name: '💥 Explosive Boom', key: 'Q', icon: 'solar:danger-bold-duotone', type: 'boom' }
    ],
    voices: [
        { id: 'v1', name: '🤖 Robot Voice', key: 'W', icon: 'solar:cpu-bold-duotone', type: 'robot' },
        { id: 'v2', name: '👹 Demon Voice', key: 'E', icon: 'solar:ghost-bold-duotone', type: 'demon' },
        { id: 'v3', name: '📻 Radio Noise', key: 'R', icon: 'solar:radio-bold-duotone', type: 'radio' }
    ],
    custom: []
};

// --- Initialization ---
document.addEventListener('DOMContentLoaded', () => {
    initAudioContext();
    initPanes(2);
    renderSoundboard();
    initHotkeys();
    startBeaconScanner();
    updateAntiDetectAudit();
    checkMicPermissions();
});

function requestGlobalMicPermission() {
    ensureAudioCtx();
    navigator.mediaDevices.getUserMedia({ audio: true }).then(stream => {
        const btn = document.getElementById('grant-mic-btn');
        if (btn) {
            btn.innerHTML = '<span class="iconify" data-icon="solar:check-circle-bold-duotone"></span> Микрофон Разрешен';
            btn.className = 'btn btn-primary';
            btn.style.background = '#10b981';
            setTimeout(() => { btn.style.display = 'none'; }, 2000);
        }
        // Refresh iframe panes to apply mic permission
        renderPanes();
    }).catch(err => {
        alert('Пожалуйста разрешите доступ к микрофону в всплывающем окне браузера!');
    });
}

function checkMicPermissions() {
    if (navigator.permissions && navigator.permissions.query) {
        navigator.permissions.query({ name: 'microphone' }).then(result => {
            if (result.state === 'granted') {
                const btn = document.getElementById('grant-mic-btn');
                if (btn) btn.style.display = 'none';
            }
        });
    }
}

// Initialize Web Audio Context
function initAudioContext() {
    const AudioCtxClass = window.AudioContext || window.webkitAudioContext;
    if (AudioCtxClass) {
        state.audioCtx = new AudioCtxClass();
    }
}

function ensureAudioCtx() {
    if (!state.audioCtx) initAudioContext();
    if (state.audioCtx.state === 'suspended') {
        state.audioCtx.resume();
    }
}

// --- Pane Management Engine ---
function initPanes(count) {
    state.panes = [];
    for (let i = 1; i <= count; i++) {
        state.panes.push(createPaneObject(i));
    }
    renderPanes();
    document.getElementById('pane-count-val').innerText = state.panes.length;
}

function adjustPaneCount(delta) {
    const newCount = Math.max(1, Math.min(6, state.panes.length + delta));
    if (newCount !== state.panes.length) {
        initPanes(newCount);
    }
}

function createPaneObject(id) {
    const randSeed = '0x' + Math.floor(Math.random() * 0xFFFFFF).toString(16).toUpperCase();
    const proxies = ['185.220.101.4:8080', '45.154.255.12:1080', '194.35.12.88:9050', 'DIRECT (Local IP)'];
    const randomProxy = proxies[Math.floor(Math.random() * proxies.length)];
    
    return {
        id: id,
        name: `Панель #${id}`,
        url: `/peer/${id}/audiochat`,
        proxy: randomProxy,
        seed: randSeed,
        muted: false,
        volume: 0.8,
        status: 'Подключено',
        peakLevel: 0,
        beaconDetected: false
    };
}

function renderPanes() {
    const container = document.getElementById('panes-grid');
    if (!container) return;

    container.innerHTML = state.panes.map(pane => `
        <div class="pane-card" id="pane-card-${pane.id}">
            <!-- Pane Header -->
            <div class="pane-header">
                <div class="pane-identity">
                    <span class="pane-badge">P${pane.id}</span>
                    <span class="pane-title">${pane.name}</span>
                </div>
                <div class="pane-status-group">
                    <span class="pane-proxy-tag">${pane.proxy}</span>
                    <span class="status-dot active"></span>
                </div>
            </div>

            <!-- Spectrum & Peak Meter -->
            <div class="pane-visualizer-bar">
                <canvas class="spectrum-canvas" id="canvas-pane-${pane.id}"></canvas>
                <div class="peak-meter-box">
                    <span>Уровень:</span>
                    <div class="meter-track">
                        <div class="meter-fill" id="meter-fill-${pane.id}"></div>
                    </div>
                </div>
            </div>

            <!-- Viewport (Simulator / WebApp Iframe) -->
            <div class="pane-viewport">
                <iframe class="pane-iframe" src="${pane.url}" title="Nekto.me Pane ${pane.id}" allow="microphone *; camera *; autoplay *; display-capture *; encrypted-media *; window-management *"></iframe>
            </div>

            <!-- Pane Action Toolbar -->
            <div class="pane-toolbar">
                <div class="toolbar-group">
                    <button class="btn btn-sm btn-outline" onclick="rerollPane(${pane.id})" title="Reroll Fingerprint & Storage Wipe">
                        <span class="iconify" data-icon="solar:restart-bold-duotone"></span> Reroll IP/FP
                    </button>
                    <button class="btn btn-sm btn-secondary" onclick="nextPartnerPane(${pane.id})" title="Следующий собеседник">
                        <span class="iconify" data-icon="solar:alt-arrow-right-line-duotone"></span> Собеседник
                    </button>
                </div>
                <div class="toolbar-group">
                    <button class="btn btn-sm ${pane.muted ? 'btn-danger' : 'btn-secondary'}" onclick="toggleMutePane(${pane.id})">
                        <span class="iconify" data-icon="${pane.muted ? 'solar:muted-bold-duotone' : 'solar:microphone-bold-duotone'}"></span>
                    </button>
                    <input type="range" class="vol-slider-sm" min="0" max="100" value="${pane.volume * 100}" oninput="setPaneVolume(${pane.id}, this.value)">
                </div>
            </div>
        </div>
    `).join('');

    // Start visualizers for each pane
    state.panes.forEach(pane => startPaneVisualizer(pane.id));
}

function addNewPane() {
    const newId = state.panes.length + 1;
    state.panes.push(createPaneObject(newId));
    renderPanes();
    document.getElementById('pane-count-val').innerText = state.panes.length;
}

function rerollPane(id) {
    const pane = state.panes.find(p => p.id === id);
    if (!pane) return;

    pane.seed = '0x' + Math.floor(Math.random() * 0xFFFFFF).toString(16).toUpperCase();
    document.getElementById('audit-seed').innerText = pane.seed;
    
    // Simulate iframe refresh with fresh identity
    const card = document.getElementById(`pane-card-${id}`);
    if (card) {
        card.style.opacity = '0.4';
        setTimeout(() => {
            card.style.opacity = '1';
            const iframe = card.querySelector('iframe');
            if (iframe) iframe.src = iframe.src;
        }, 400);
    }
}

function rerollAllPanes() {
    state.panes.forEach(p => rerollPane(p.id));
}

function nextPartnerPane(id) {
    const card = document.getElementById(`pane-card-${id}`);
    if (card) {
        const iframe = card.querySelector('iframe');
        if (iframe) iframe.src = paneUrlWithFreshSeed(id);
    }
}

function paneUrlWithFreshSeed(id) {
    return `/peer/${id}/audiochat?abfp=${Math.floor(Math.random()*100000)}&abfresh=1`;
}

function toggleMutePane(id) {
    const pane = state.panes.find(p => p.id === id);
    if (pane) {
        pane.muted = !pane.muted;
        renderPanes();
    }
}

function setPaneVolume(id, val) {
    const pane = state.panes.find(p => p.id === id);
    if (pane) {
        pane.volume = val / 100;
    }
}

// Spectrum Visualizer Simulation for Pane
function startPaneVisualizer(id) {
    const canvas = document.getElementById(`canvas-pane-${id}`);
    const meterFill = document.getElementById(`meter-fill-${id}`);
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    let phase = Math.random() * 10;

    function draw() {
        if (!document.body.contains(canvas)) return;
        
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.fillStyle = 'rgba(16, 185, 129, 0.7)';

        const bars = 24;
        const barWidth = canvas.width / bars;
        phase += 0.1;

        let maxVal = 0;
        for (let i = 0; i < bars; i++) {
            const h = Math.abs(Math.sin(phase + i * 0.3) * (canvas.height - 4)) + 2;
            ctx.fillRect(i * barWidth, canvas.height - h, barWidth - 2, h);
            if (h > maxVal) maxVal = h;
        }

        if (meterFill) {
            const pct = Math.min(100, Math.round((maxVal / canvas.height) * 100));
            meterFill.style.width = `${pct}%`;
        }

        requestAnimationFrame(draw);
    }

    canvas.width = canvas.clientWidth || 200;
    canvas.height = canvas.clientHeight || 32;
    draw();
}

// --- Soundboard Engine ---
function switchCategory(cat) {
    state.soundCategory = cat;
    document.querySelectorAll('.category-tabs .tab-btn').forEach(btn => btn.classList.remove('active'));
    event.target.classList.add('active');
    renderSoundboard();
}

function renderSoundboard() {
    const container = document.getElementById('sound-grid');
    if (!container) return;

    const list = soundLibrary[state.soundCategory] || [];
    if (list.length === 0) {
        container.innerHTML = `<div style="grid-column: span 2; text-align: center; color: var(--text-dim); padding: 20px;">Нет загруженных файлов</div>`;
        return;
    }

    container.innerHTML = list.map(snd => `
        <div class="sound-card" onclick="playSound('${snd.id}')">
            <div class="sound-top">
                <span class="sound-name">${snd.name}</span>
                <span class="sound-key">${snd.key}</span>
            </div>
            <span class="iconify sound-icon" data-icon="${snd.icon}"></span>
        </div>
    `).join('');
}

function updateSoundboardVol(val) {
    state.soundboardVol = val / 100;
    document.getElementById('sb-vol-val').innerText = `${val}%`;
}

function playSound(id) {
    ensureAudioCtx();
    let found = null;
    Object.keys(soundLibrary).forEach(cat => {
        const item = soundLibrary[cat].find(s => s.id === id);
        if (item) found = item;
    });

    if (!found) return;

    // Highlight card
    const cards = document.querySelectorAll('.sound-card');
    cards.forEach(c => {
        if (c.innerText.includes(found.name)) {
            c.classList.add('playing');
            setTimeout(() => c.classList.remove('playing'), 600);
        }
    });

    // Synthesize / play audio using Web Audio API
    synthesizeSoundEffect(found.type);
}

function synthesizeSoundEffect(type) {
    if (!state.audioCtx) return;
    const ctx = state.audioCtx;
    const now = ctx.currentTime;
    const gainNode = ctx.createGain();
    gainNode.gain.setValueAtTime(state.soundboardVol, now);
    gainNode.connect(ctx.destination);

    if (type === 'bruh') {
        const osc = ctx.createOscillator();
        osc.type = 'sawtooth';
        osc.frequency.setValueAtTime(140, now);
        osc.frequency.exponentialRampToValueAtTime(40, now + 0.4);
        osc.connect(gainNode);
        osc.start(now);
        osc.stop(now + 0.4);
    } else if (type === 'beep') {
        const osc = ctx.createOscillator();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(1000, now);
        osc.connect(gainNode);
        osc.start(now);
        osc.stop(now + 0.3);
    } else if (type === 'airhorn') {
        [280, 370, 470, 560].forEach(freq => {
            const osc = ctx.createOscillator();
            osc.type = 'square';
            osc.frequency.setValueAtTime(freq, now);
            osc.connect(gainNode);
            osc.start(now);
            osc.stop(now + 0.25);
        });
    } else if (type === 'laser') {
        const osc = ctx.createOscillator();
        osc.type = 'sawtooth';
        osc.frequency.setValueAtTime(1200, now);
        osc.frequency.exponentialRampToValueAtTime(100, now + 0.2);
        osc.connect(gainNode);
        osc.start(now);
        osc.stop(now + 0.2);
    } else if (type === 'boom') {
        const bufferSize = ctx.sampleRate * 0.5;
        const buffer = ctx.createBuffer(1, bufferSize, ctx.sampleRate);
        const data = buffer.getChannelData(0);
        for (let i = 0; i < bufferSize; i++) data[i] = Math.random() * 2 - 1;
        const noise = ctx.createBufferSource();
        noise.buffer = buffer;
        gainNode.gain.exponentialRampToValueAtTime(0.01, now + 0.5);
        noise.connect(gainNode);
        noise.start(now);
    } else {
        // Generic beep chime
        const osc = ctx.createOscillator();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(520, now);
        osc.connect(gainNode);
        osc.start(now);
        osc.stop(now + 0.15);
    }
}

function stopAllAudio() {
    if (state.audioCtx) {
        state.audioCtx.suspend().then(() => state.audioCtx.resume());
    }
}

function handleCustomAudioUpload(event) {
    const file = event.target.files[0];
    if (!file) return;

    const newId = 'c' + Date.now();
    soundLibrary.custom.push({
        id: newId,
        name: file.name.replace(/\.[^/.]+$/, ""),
        key: 'C',
        icon: 'solar:music-note-bold-duotone',
        type: 'custom'
    });

    switchCategory('custom');
}

// --- Operator Microphone Engine ---
function toggleOperatorMic() {
    ensureAudioCtx();
    state.operatorMicActive = !state.operatorMicActive;
    const btn = document.getElementById('mic-toggle-btn');
    const text = document.getElementById('mic-status-text');

    if (state.operatorMicActive) {
        navigator.mediaDevices.getUserMedia({ audio: true }).then(stream => {
            state.micStream = stream;
            const src = state.audioCtx.createMediaStreamSource(stream);
            state.micGainNode = state.audioCtx.createGain();
            src.connect(state.micGainNode);
            state.micGainNode.connect(state.audioCtx.destination);
            
            btn.classList.add('active');
            text.innerText = 'ВКЛ (Barge-In)';
        }).catch(err => {
            alert('Не удалось получить доступ к микрофону: ' + err.message);
            state.operatorMicActive = false;
        });
    } else {
        if (state.micStream) {
            state.micStream.getTracks().forEach(t => t.stop());
        }
        btn.classList.remove('active');
        text.innerText = 'ВЫКЛ';
    }
}

// --- Hotkey Binding ---
function initHotkeys() {
    window.addEventListener('keydown', (e) => {
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
        const key = e.key.toUpperCase();
        
        Object.keys(soundLibrary).forEach(cat => {
            const found = soundLibrary[cat].find(s => s.key === key);
            if (found) playSound(found.id);
        });
    });
}

// --- FSK Beacon Scanner Simulation ---
function startBeaconScanner() {
    setInterval(() => {
        if (!state.globalBeaconActive) return;
        const detectChance = Math.random() < 0.15;
        const titleEl = document.getElementById('beacon-detect-title');
        const descEl = document.getElementById('beacon-detect-desc');

        if (detectChance && titleEl) {
            titleEl.innerText = '🤝 СВОЙ НАЙДЕН! (FSK Nonce #0x4A2)';
            titleEl.style.color = '#10b981';
            descEl.innerText = 'Собеседник на стороне Nekto.me тоже использует NektoMeme Studio v2.0!';
        }
    }, 5000);
}

function toggleGlobalBeacon() {
    state.globalBeaconActive = !state.globalBeaconActive;
    const dot = document.getElementById('beacon-dot');
    const txt = document.getElementById('beacon-status-text');

    if (state.globalBeaconActive) {
        dot.className = 'status-dot pulse';
        txt.innerText = 'ВКЛ (17.5kHz)';
    } else {
        dot.className = 'status-dot';
        txt.innerText = 'ВЫКЛ';
    }
}

// --- Anti-Detect Settings Modal ---
function toggleSettingsModal() {
    const modal = document.getElementById('settings-modal');
    if (modal) modal.classList.toggle('active');
}

function saveSettings() {
    state.stealthSettings.maskWebView = document.getElementById('set-mask-wv').checked;
    state.stealthSettings.canvasNoise = document.getElementById('set-canvas-noise').checked;
    state.stealthSettings.fskBeacon = document.getElementById('set-fsk-beacon').checked;
    state.stealthSettings.proxyList = document.getElementById('proxy-list-text').value;

    updateAntiDetectAudit();
    toggleSettingsModal();
}

function updateAntiDetectAudit() {
    const pillVal = document.querySelector('#global-stealth-pill .pill-value');
    if (pillVal) {
        pillVal.innerText = state.stealthSettings.maskWebView ? 'АКТИВЕН' : 'ОТКЛЮЧЕН';
        pillVal.className = state.stealthSettings.maskWebView ? 'pill-value text-emerald' : 'pill-value text-amber';
    }
}
