let mediaRecorder;
let audioChunks = [];
let stream;
let currentSessionId = null;
let recordingStartTime = null;

const btnRecord = document.getElementById('btn-record');
const btnStop = document.getElementById('btn-stop');
const statusText = document.getElementById('status-text');
const logDiv = document.getElementById('log');

const btnInitSession = document.getElementById('btn-init-session');
const qrImage = document.getElementById('qr-image');
const connInfo = document.getElementById('conn-info');
const manualUrlSpan = document.getElementById('manual-url');

// Device Selection
const micSelect = document.getElementById('mic-select');
const btnMonitor = document.getElementById('btn-monitor');
let monitorContext = null;
let monitorStream = null;

async function loadDevices() {
    try {
        // Pedir permiso temporal para ver etiquetas (si no, salen vacías)
        // await navigator.mediaDevices.getUserMedia({ audio: true });

        const devices = await navigator.mediaDevices.enumerateDevices();
        micSelect.innerHTML = '<option value="">Predeterminado</option>';

        devices.forEach(device => {
            if (device.kind === 'audioinput') {
                const option = document.createElement('option');
                option.value = device.deviceId;
                option.text = device.label || `Micrófono ${micSelect.length + 1}`;
                micSelect.appendChild(option);
            }
        });
    } catch (e) {
        console.error("Error cargando dispositivos", e);
    }
}

// Cargar dispositivos al inicio (puede requerir interacción previa en algunos navegadores)
loadDevices();

// Monitor Logic (Prueba de Mic)
if (btnMonitor) {
    btnMonitor.onclick = async () => {
        if (monitorStream) {
            // Stop Monitoring
            stopStream(monitorStream);
            monitorStream = null;
            if (monitorContext) monitorContext.close();
            monitorContext = null;
            btnMonitor.textContent = "🔊 Probar Mic";
            btnMonitor.style.background = "#666";

            // Clear visualization
            const canvas = document.getElementById('visualizer');
            const ctx = canvas.getContext('2d');
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            if (animationId) cancelAnimationFrame(animationId);

        } else {
            // Start Monitoring
            try {
                const constraints = { audio: true };
                if (micSelect.value) {
                    constraints.audio = { deviceId: { exact: micSelect.value } };
                }

                monitorStream = await navigator.mediaDevices.getUserMedia(constraints);
                monitorContext = new (window.AudioContext || window.webkitAudioContext)();

                // Visualizer only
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

if (btnInitSession) {
    btnInitSession.onclick = async () => {
        try {
            log("Iniciando sesión remota...");
            const res = await fetch('/api/session/start', { method: 'POST' });
            const data = await res.json();

            currentSessionId = data.session_id;

            // Usar la URL que nos devuelve el servidor (con la IP correcta de la red)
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

btnRecord.onclick = async () => {
    const source = document.querySelector('input[name="source"]:checked').value;
    audioChunks = [];
    currentSessionId = null; // Reset session
    recordingStartTime = null;

    let micStream = null;
    let sysStream = null;

    // Check if Companion Session is active (created via "Activar Cámara")
    // If not, we can create one here lazily OR just let upload_audio handle it.
    // But we need start_time for companion syncing.

    try {
        const audioContext = new (window.AudioContext || window.webkitAudioContext)();
        const dest = audioContext.createMediaStreamDestination();

        // 1. CAPTURA MICRÓFONO (Si aplica)
        if (source === 'mic' || source === 'dual') {
            log("🎤 Solicitando Micrófono...");

            const constraints = {
                audio: {
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true
                }
            };

            // Usar dispositivo seleccionado si existe
            if (micSelect && micSelect.value) {
                constraints.audio.deviceId = { exact: micSelect.value };
            }

            micStream = await navigator.mediaDevices.getUserMedia(constraints);
            const micSource = audioContext.createMediaStreamSource(micStream);
            micSource.connect(dest);
            log("✅ Micrófono conectado.");
        }

        // 2. CAPTURA SISTEMA (Si aplica)
        if (source === 'system' || source === 'dual') {
            log("🖥️ Solicitando Audio del Sistema...");
            log("💡 Selecciona 'Pantalla Completa' y marca 'Compartir audio'.");

            try {
                sysStream = await navigator.mediaDevices.getDisplayMedia({
                    video: true,
                    audio: {
                        echoCancellation: false,
                        noiseSuppression: false,
                        autoGainControl: false
                    },
                    systemAudio: "include"
                });
            } catch (err) {
                // Si falla sistema y era dual, quizás debamos cancelar todo o seguir solo con mic?
                // Mejor cancelar para evitar confusiones.
                if (micStream) micStream.getTracks().forEach(t => t.stop());
                throw err;
            }

            // Verificar tracks de audio
            if (sysStream.getAudioTracks().length === 0) {
                alert("⚠️ No se detectó audio del sistema. Marca la casilla 'Compartir audio'.");
                stopStream(sysStream);
                if (micStream) stopStream(micStream);
                return;
            }

            const sysSource = audioContext.createMediaStreamSource(sysStream);
            sysSource.connect(dest);
            log("✅ Audio Sistema capturado.");
        }

        // 3. MIX & RECORD
        stream = dest.stream; // Stream mezclado

        // Guardar referencias para detener tracks originales al final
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

        let msg = "🔴 Grabando";
        if (source === 'dual') msg += " (Dual: Mic + Sistema)";
        else if (source === 'mic') msg += " (Solo Mic)";
        else msg += " (Solo Sistema)";

        statusText.textContent = msg;
        log("Grabación iniciada.");

    } catch (err) {
        console.error(err);
        log("❌ Error al iniciar: " + err.message);
        alert("No se pudo iniciar la grabación. Consulta el log.");
    }
};

function stopStream(s) {
    if (s) s.getTracks().forEach(track => track.stop());
}

btnStop.onclick = () => {
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();

        // Detener streams originales (Mic y System)
        if (stream.originalMic) stopStream(stream.originalMic);
        if (stream.originalSys) stopStream(stream.originalSys);
        stopStream(stream); // Detener el mezclado

        btnRecord.disabled = false;
        btnStop.disabled = true;
        statusText.textContent = "Procesando...";
        log("Grabación detenida.");
    }
};

// --- SHORTCUTS ---
document.addEventListener('keydown', async (e) => {
    // Ctrl+Q para detener
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'q') {
        e.preventDefault();
        if (btnStop && !btnStop.disabled) {
            btnStop.click();
            log("🛑 Detenido por atajo de teclado (Ctrl+Q)");
        }
    }

    // Ctrl+E para Screenshot (Solo si hay stream de video/sistema)
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'e') {
        e.preventDefault();
        if (mediaRecorder && mediaRecorder.state === 'recording') {
            await takeDesktopScreenshot();
        } else {
            log("⚠️ Debes estar grabando para tomar capturas.");
        }
    }
});

async function takeDesktopScreenshot() {
    // Verificar si tenemos video del sistema
    const sysStream = stream && stream.originalSys;
    const videoTrack = sysStream ? sysStream.getVideoTracks()[0] : null;

    if (!videoTrack || videoTrack.readyState !== 'live') {
        log("⚠️ No se puede capturar: No estás compartiendo pantalla/sistema.");
        return;
    }

    try {
        log("📸 Capturando pantalla...");

        // Crear elemento video temporal para extraer frame
        const video = document.createElement('video');
        video.srcObject = new MediaStream([videoTrack]);
        video.muted = true;
        await video.play();

        const cvs = document.createElement('canvas');
        cvs.width = video.videoWidth;
        cvs.height = video.videoHeight;
        cvs.getContext('2d').drawImage(video, 0, 0);

        // Detener video temp (no el track!)
        video.pause();
        video.srcObject = null;
        video.remove();

        // Convertir a blob y subir
        cvs.toBlob(async (blob) => {
            if (!blob) return;

            const formData = new FormData();
            formData.append('image', blob, 'screenshot_desktop.jpg');
            formData.append('timestamp', Date.now());

            // Usar endpoint existente (mismo que mobile)
            const uploadSessionId = currentSessionId || "temp"; // Fallback si no hay session_id (raro si graba)

            // Si no hay ID de sesión aún (ej. grabando sin conectar mobile), 
            // el endpoint /api/session/<id>/image fallará si no existe carpeta.
            // Pero nuestra logica crea carpeta al subir audio...
            // HACK: Si no hay session_id explicito (creado por companion),
            // No podemos subirlo a una carpeta que no existe.
            // Solución: Crear sesión si no existe?
            // O mejor: Guardar en memoria y subir junto con audio? 
            // POR AHORA: Solo subir si hay session_id (iniciado o creado).

            if (!currentSessionId) {
                // Si el usuario simplemente dio "Grabar", no tenemos un ID de sesión previo.
                // En este flujo simple, las capturas fallarían. 
                // Deberíamos haber creado el ID al iniciar grabación.
                log("⚠️ Creando sesión para guardar captura...");
                try {
                    const res = await fetch('/api/session/start', { method: 'POST' });
                    const data = await res.json();
                    currentSessionId = data.session_id;
                    // Actualizar QR porsiaca
                    // ...
                } catch (e) {
                    log("❌ Error creando sesión: " + e.message);
                    return;
                }
            }

            try {
                const res = await fetch(`/api/session/${currentSessionId}/image`, {
                    method: 'POST',
                    body: formData
                });

                if (res.ok) {
                    log("✅ Captura guardada (Ctrl+E)");
                    const data = await res.json();
                    // Feedback visual pequeño?
                } else {
                    log("❌ Error subiendo captura.");
                }
            } catch (e) {
                log("❌ Error red captura: " + e.message);
            }

        }, 'image/jpeg', 0.85);

    } catch (err) {
        log("❌ Error al capturar: " + err.message);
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

    // Crear Analyser
    analyser = audioContext.createAnalyser();
    analyser.fftSize = 2048;
    const bufferLength = analyser.frequencyBinCount;
    dataArray = new Uint8Array(bufferLength);

    // Conectar stream -> analyser
    // OJO: El stream ya está conectado al destino. Necesitamos derivar una rama.
    const source = audioContext.createMediaStreamSource(stream);
    source.connect(analyser);

    draw();
}

function draw() {
    animationId = requestAnimationFrame(draw);

    analyser.getByteTimeDomainData(dataArray);

    ctx.fillStyle = '#f5f5f5'; // Background match
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    ctx.lineWidth = 2;
    ctx.strokeStyle = '#6366f1'; // Primary color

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
}

async function uploadAudio() {
    // Stop Visualizer
    if (animationId) cancelAnimationFrame(animationId);
    // ... resto de logica
    log("Preparando archivo para subir...");
    const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
    const formData = new FormData();
    formData.append('audio', audioBlob, 'recording.webm');

    // Adjuntar datos de sesión si existen
    if (currentSessionId) {
        formData.append('session_id', currentSessionId);
    }
    if (recordingStartTime) {
        formData.append('start_time', recordingStartTime);
    }

    log(`Subiendo archivo (${(audioBlob.size / 1024).toFixed(2)} KB)...`);

    try {
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });

        if (response.ok) {
            const data = await response.json();
            log("✅ Archivo subido correctamente: " + data.path);
            statusText.textContent = "Archivo subido. Listo.";

            // Redirect or show link?
            // window.location.href = `/session/${data.session_id}`;
        } else {
            const errData = await response.text();
            log("❌ Error al subir: " + errData);
            statusText.textContent = "Error al subir.";
        }
    } catch (err) {
        log("❌ Error de red: " + err.message);
        statusText.textContent = "Error de red.";
    }
}
