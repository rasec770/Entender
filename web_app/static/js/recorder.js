let mediaRecorder;
let audioChunks = [];
let stream;
let currentSessionId = null;
let recordingStartTime = null;

// UI Elements
const btnRecord = document.getElementById('btn-record');
const btnStop = document.getElementById('btn-stop');
const btnSnapshot = document.getElementById('btn-snapshot');
const statusText = document.getElementById('status-text');
const logDiv = document.getElementById('log');

// Companion Elements
const btnInitSession = document.getElementById('btn-init-session');
const qrImage = document.getElementById('qr-image');
const connInfo = document.getElementById('conn-info');
const manualUrlSpan = document.getElementById('manual-url');

// Analysis Elements - Nueva estructura integrada
const transcriptionContent = document.getElementById('transcription-content');
const analysisChatPanel = document.getElementById('analysis-chat-panel');
const summaryOverlay = document.getElementById('summary-overlay');
const summaryContent = document.getElementById('summary-content');
const btnCloseSummary = document.getElementById('btn-close-summary');
const btnToggleView = document.getElementById('btn-toggle-view');
const viewBadge = document.getElementById('view-badge');
const viewTitle = document.getElementById('view-title');
const chatInput = document.getElementById('chat-input');
const btnSendChat = document.getElementById('btn-send-chat');
const chatHistory = document.getElementById('chat-history');

let currentAnalysisContext = "";
let chatMessageHistory = [];
let isShowingChat = false;

// Device Selection
const micSelect = document.getElementById('mic-select');
const btnMonitor = document.getElementById('btn-monitor');
let monitorContext = null;
let monitorStream = null;

async function loadDevices() {
    try {
        const devices = await navigator.mediaDevices.enumerateDevices();
        if (micSelect) {
            micSelect.innerHTML = '<option value="">Predeterminado</option>';
            devices.forEach(device => {
                if (device.kind === 'audioinput') {
                    const option = document.createElement('option');
                    option.value = device.deviceId;
                    option.text = device.label || `Micrófono ${micSelect.length + 1}`;
                    micSelect.appendChild(option);
                }
            });
        }
    } catch (e) {
        console.error("Error cargando dispositivos", e);
    }
}

loadDevices();

// Monitor Logic
if (btnMonitor) {
    btnMonitor.onclick = async () => {
        if (monitorStream) {
            stopStream(monitorStream);
            monitorStream = null;
            if (monitorContext) monitorContext.close();
            monitorContext = null;
            btnMonitor.textContent = "🔊 Probar Mic";
            btnMonitor.style.background = "#666";
            const canvas = document.getElementById('visualizer');
            const ctx = canvas.getContext('2d');
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            if (animationId) cancelAnimationFrame(animationId);
        } else {
            try {
                const constraints = { audio: true };
                if (micSelect.value) constraints.audio = { deviceId: { exact: micSelect.value } };
                monitorStream = await navigator.mediaDevices.getUserMedia(constraints);
                monitorContext = new (window.AudioContext || window.webkitAudioContext)();
                setupVisualizer(monitorStream, monitorContext);
                btnMonitor.textContent = "⏹️ Detener Prueba";
                btnMonitor.style.background = "#e74c3c";
                log("🔊 Probando micrófono...");
            } catch (err) {
                log("❌ Error al probar mic: " + err.message);
            }
        }
    };
}

// Companion Logic
if (btnInitSession) {
    btnInitSession.onclick = async () => {
        try {
            log("Iniciando sesión remota...");
            const res = await fetch('/api/session/start', { method: 'POST' });
            const data = await res.json();
            currentSessionId = data.session_id;
            const companionUrl = data.companion_url;
            const qrUrl = `/qr/${encodeURIComponent(companionUrl)}`;
            qrImage.src = qrUrl;
            qrImage.style.display = 'block';
            btnInitSession.style.display = 'none';
            manualUrlSpan.textContent = companionUrl;
            connInfo.style.display = 'block';
            log("✅ Sesión preparada: " + currentSessionId);
            log("Escanea el QR con tu móvil para conectar la cámara.");
        } catch (e) {
            log("❌ Error iniciando sesión: " + e.message);
        }
    };
}

function log(msg) {
    const p = document.createElement('p');
    p.textContent = `[${new Date().toLocaleTimeString()}] ${msg}`;
    logDiv.appendChild(p);
    logDiv.scrollTop = logDiv.scrollHeight;
}

// --- RECORDING LOGIC ---

btnRecord.onclick = async () => {
    const source = document.querySelector('input[name="source"]:checked').value;
    audioChunks = [];
    currentSessionId = null;
    recordingStartTime = null;

    // Reset Analysis
    currentAnalysisContext = "";
    chatMessageHistory = [];
    isShowingChat = false;

    // UI Reset - Integrated Analysis
    if (analysisChatPanel) analysisChatPanel.classList.add('hidden');
    if (transcriptionContent) transcriptionContent.classList.remove('hidden');
    if (summaryOverlay) summaryOverlay.classList.add('hidden');
    if (btnToggleView) btnToggleView.classList.add('hidden');

    viewBadge.textContent = "📝";
    viewTitle.textContent = "Transcripción en Tiempo Real";

    if (chatHistory) {
        chatHistory.innerHTML = '<div class="msg assistant"><em>Puedes hacer preguntas sobre la sesión aquí.</em></div>';
    }

    let micStream = null;
    let sysStream = null;

    try {
        const audioContext = new (window.AudioContext || window.webkitAudioContext)();
        const dest = audioContext.createMediaStreamDestination();

        if (source === 'mic' || source === 'dual') {
            log("🎤 Solicitando Micrófono...");
            const constraints = { audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } };
            if (micSelect && micSelect.value) constraints.audio.deviceId = { exact: micSelect.value };
            micStream = await navigator.mediaDevices.getUserMedia(constraints);
            const micSource = audioContext.createMediaStreamSource(micStream);
            micSource.connect(dest);
        }

        if (source === 'system' || source === 'dual') {
            log("🖥️ Solicitando Audio del Sistema...");
            sysStream = await navigator.mediaDevices.getDisplayMedia({
                video: true,
                audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false, systemAudio: "include" }
            });
            if (sysStream.getAudioTracks().length === 0) {
                alert("⚠️ No se detectó audio del sistema. Marca 'Compartir audio'.");
                stopStream(sysStream);
                if (micStream) stopStream(micStream);
                return;
            }
            const sysSource = audioContext.createMediaStreamSource(sysStream);
            sysSource.connect(dest);
        }

        stream = dest.stream;
        stream.originalMic = micStream;
        stream.originalSys = sysStream;

        setupVisualizer(stream, audioContext);

        mediaRecorder = new MediaRecorder(stream, { mimeType: 'audio/webm' });

        mediaRecorder.ondataavailable = event => {
            if (event.data.size > 0) audioChunks.push(event.data);
        };

        mediaRecorder.onstop = uploadAudio;

        mediaRecorder.start();
        recordingStartTime = Date.now();

        btnRecord.disabled = true;
        btnStop.disabled = false;
        if (btnSnapshot) btnSnapshot.disabled = false;

        // Update status with recording indicator
        const statusContainer = document.getElementById('status-container');
        if (statusContainer) statusContainer.classList.add('recording');
        statusText.textContent = "Grabando";
        log("Grabación iniciada.");

    } catch (err) {
        console.error(err);
        log("❌ Error al iniciar: " + err.message);
    }
};

function stopStream(s) {
    if (s) s.getTracks().forEach(track => track.stop());
}

btnStop.onclick = () => {
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
        if (stream.originalMic) stopStream(stream.originalMic);
        if (stream.originalSys) stopStream(stream.originalSys);
        stopStream(stream);

        btnRecord.disabled = false;
        btnStop.disabled = true;
        if (btnSnapshot) btnSnapshot.disabled = true;

        // Remove recording indicator
        const statusContainer = document.getElementById('status-container');
        if (statusContainer) statusContainer.classList.remove('recording');

        statusText.textContent = "Procesando...";
        log("Grabación detenida.");
    }
};

// --- SHORTCUTS & SNAPSHOTS ---

document.addEventListener('keydown', async (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'q') {
        e.preventDefault();
        if (btnStop && !btnStop.disabled) btnStop.click();
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'e') {
        e.preventDefault();
        if (mediaRecorder && mediaRecorder.state === 'recording') {
            performSnapshotAnalysis();
        }
    }
});

btnSnapshot.onclick = () => {
    if (mediaRecorder && mediaRecorder.state === 'recording') {
        performSnapshotAnalysis();
    }
};

async function performSnapshotAnalysis() {
    log("🧠 Generando avance y analizando...");

    // 1. Request latest audio data
    mediaRecorder.requestData();
    // Allow a micro-tick for dataavailable
    await new Promise(r => setTimeout(r, 100));

    // 2. Prepare Audio Blob
    const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });

    // 3. Send for Analysis
    uploadForAnalysis(audioBlob);
}

// Botón Toggle de Vista (Chat vs Transcripción)
if (btnToggleView) {
    btnToggleView.onclick = () => {
        isShowingChat = !isShowingChat;
        if (isShowingChat) {
            transcriptionContent.classList.add('hidden');
            analysisChatPanel.classList.remove('hidden');
            btnToggleView.textContent = "📝 Ver Transcripción";
            btnToggleView.classList.add('active');
            viewBadge.textContent = "💬";
            viewTitle.textContent = "Chat de Análisis IA";
        } else {
            transcriptionContent.classList.remove('hidden');
            analysisChatPanel.classList.add('hidden');
            btnToggleView.textContent = "💬 Ver Chat";
            btnToggleView.classList.remove('active');
            viewBadge.textContent = "📝";
            viewTitle.textContent = "Transcripción en Tiempo Real";
        }
    };
}

// Botón Cerrar Resumen
if (btnCloseSummary) {
    btnCloseSummary.onclick = () => {
        summaryOverlay.classList.add('hidden');
    };
}

async function captureAndUploadScreenshot(videoTrack) {
    try {
        const video = document.createElement('video');
        video.srcObject = new MediaStream([videoTrack]);
        video.muted = true;
        await video.play();

        const cvs = document.createElement('canvas');
        cvs.width = video.videoWidth;
        cvs.height = video.videoHeight;
        cvs.getContext('2d').drawImage(video, 0, 0);

        video.pause();
        video.srcObject = null;
        video.remove();

        const blob = await new Promise(r => cvs.toBlob(r, 'image/jpeg', 0.85));
        const formData = new FormData();
        formData.append('image', blob, 'screenshot_desktop.jpg');
        formData.append('timestamp', Date.now());

        if (!currentSessionId) {
            // Create lazy session
            const res = await fetch('/api/session/start', { method: 'POST' });
            const data = await res.json();
            currentSessionId = data.session_id;
        }

        await fetch(`/api/session/${currentSessionId}/image`, {
            method: 'POST', body: formData
        });

    } catch (e) {
        console.error("Error screenshot", e);
    }
}

async function uploadForAnalysis(audioBlob) {
    const formData = new FormData();
    formData.append('audio', audioBlob, 'snapshot.webm');
    if (currentSessionId) formData.append('session_id', currentSessionId);
    if (recordingStartTime) formData.append('start_time', recordingStartTime);

    // Show Summary Overlay & Loading State
    if (summaryOverlay) summaryOverlay.classList.remove('hidden');
    if (summaryContent) {
        summaryContent.innerHTML = `
            <div class="text-center text-muted" style="padding: 40px;">
                <div class="loader"></div>
                <p class="mt-2">Analizando sesión con IA...</p>
                <p style="font-size: 0.8rem;">Considerando transcripción e imágenes del compañero.</p>
            </div>`;
    }

    try {
        const res = await fetch('/api/snapshot_analyze', {
            method: 'POST',
            body: formData
        });

        if (res.ok) {
            const data = await res.json();
            currentSessionId = data.session_id;
            currentAnalysisContext = data.full_text;

            // Render Markdown en el overlay
            summaryContent.innerHTML = marked.parse(data.summary);

            // Habilitar el chat
            btnToggleView.classList.remove('hidden');
            log("✅ Análisis IA completado. Chat disponible.");

        } else {
            summaryContent.innerHTML = `<p style="color: red; padding: 20px;">Error en análisis: ${res.statusText}</p>`;
        }
    } catch (e) {
        summaryContent.innerHTML = `<p style="color: red; padding: 20px;">Error de red: ${e.message}</p>`;
    }
}

// --- VISUALIZER ---
const canvas = document.getElementById('visualizer');
const ctx = canvas.getContext('2d');
let analyser;
let dataArray;
let animationId;

function setupVisualizer(stream, audioContext) {
    if (!canvas) return;
    analyser = audioContext.createAnalyser();
    analyser.fftSize = 2048;
    const bufferLength = analyser.frequencyBinCount;
    dataArray = new Uint8Array(bufferLength);
    const source = audioContext.createMediaStreamSource(stream);
    source.connect(analyser);
    draw();
}

function draw() {
    animationId = requestAnimationFrame(draw);
    analyser.getByteTimeDomainData(dataArray);

    // Dark theme background
    ctx.fillStyle = '#0d1117';
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    // Create gradient for the waveform
    const gradient = ctx.createLinearGradient(0, 0, canvas.width, 0);
    gradient.addColorStop(0, '#8957e5');
    gradient.addColorStop(0.5, '#a371f7');
    gradient.addColorStop(1, '#2ea043');

    ctx.lineWidth = 2.5;
    ctx.strokeStyle = gradient;
    ctx.beginPath();

    const sliceWidth = canvas.width * 1.0 / dataArray.length;
    let x = 0;

    for (let i = 0; i < dataArray.length; i++) {
        const v = dataArray[i] / 128.0;
        const y = v * canvas.height / 2;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
        x += sliceWidth;
    }

    ctx.lineTo(canvas.width, canvas.height / 2);
    ctx.stroke();

    // Add glow effect
    ctx.shadowBlur = 10;
    ctx.shadowColor = '#8957e5';
}

async function uploadAudio() {
    if (animationId) cancelAnimationFrame(animationId);
    // Don't upload if it was just a snapshot flow?
    // Actually, onStop always uploads FINAL recording.

    log("Subiendo archivo final...");
    const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
    const formData = new FormData();
    formData.append('audio', audioBlob, 'recording.webm');
    if (currentSessionId) formData.append('session_id', currentSessionId);
    if (recordingStartTime) formData.append('start_time', recordingStartTime);

    try {
        const response = await fetch('/upload', { method: 'POST', body: formData });
        if (response.ok) {
            const data = await response.json();
            log("✅ Sesión guardada en: " + data.path);
            statusText.textContent = "Guardado.";
        } else {
            log("❌ Error al subir final.");
        }
    } catch (err) {
        log("❌ Error red: " + err.message);
    }
}

// --- CHAT LOGIC ---

btnSendChat.onclick = sendChatMessage;
chatInput.onkeypress = (e) => {
    if (e.key === 'Enter') sendChatMessage();
};

async function sendChatMessage() {
    const text = chatInput.value.trim();
    if (!text) return;
    if (!currentAnalysisContext) {
        alert("Primero debes generar un análisis (Ctrl + E).");
        return;
    }

    // Append User Message
    appendMessage('user', text);
    chatInput.value = '';

    // Call API
    try {
        const res = await fetch('/api/analyze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                session_id: currentSessionId,
                message: text,
                context: currentAnalysisContext,
                history: chatMessageHistory
            })
        });
        const data = await res.json();

        if (data.response) {
            appendMessage('assistant', data.response);
        } else {
            appendMessage('system', "Error: " + (data.error || "Unknown"));
        }

    } catch (e) {
        appendMessage('system', "Error de red: " + e.message);
    }
}

function appendMessage(role, text) {
    const div = document.createElement('div');
    div.classList.add('msg', role);

    if (role === 'user') {
        div.innerHTML = `<strong>Tú:</strong> ${text}`;
        chatMessageHistory.push({ "role": "user", "content": text });
    } else if (role === 'assistant') {
        div.innerHTML = `<strong>IA:</strong> ${marked.parse(text)}`;
        chatMessageHistory.push({ "role": "assistant", "content": text });
    } else {
        div.style.color = 'red';
        div.textContent = text;
    }

    chatHistory.appendChild(div);
    chatHistory.scrollTop = chatHistory.scrollHeight;
}
