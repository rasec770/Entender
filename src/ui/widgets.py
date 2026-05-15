import time

import customtkinter as ctk
import array
from collections import deque

from ..audio.visualizer import get_amplitude_bar as get_ascii_bar


class WaveformVisualizer(ctk.CTkFrame):
    """Multi-channel real-time oscilloscope. Each named channel has its own
    rolling buffer and is drawn in its own color on the same canvas."""

    def __init__(self, master, channels=None, title="🌊 Onda en vivo",
                 width=480, height=180, buffer_size=2048, **kwargs):
        super().__init__(master, fg_color="#1a1a1a", corner_radius=8, **kwargs)
        # channels: list of (key, label, color)
        self.channels = channels or [
            ("system", "🔊 Sistema", "#38bdf8"),
            ("mic",    "🎤 Micrófono", "#22c55e"),
        ]
        self.title = title
        self.width = width
        self.height = height
        self.buffer_size = buffer_size
        self.buffers = {key: deque(maxlen=buffer_size) for key, _, _ in self.channels}
        self.create_widgets()

    def create_widgets(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=8, pady=(6, 2))

        ctk.CTkLabel(
            header,
            text=self.title,
            font=("Arial", 11, "bold"),
            text_color="#aaaaaa"
        ).pack(side="left")

        # Color legend on the right
        legend = ctk.CTkFrame(header, fg_color="transparent")
        legend.pack(side="right")
        for _, label, color in self.channels:
            ctk.CTkLabel(
                legend,
                text=f"●  {label}",
                font=("Arial", 10, "bold"),
                text_color=color
            ).pack(side="left", padx=6)

        self.canvas = ctk.CTkCanvas(
            self,
            width=self.width,
            height=self.height,
            highlightthickness=0,
            bg="#0d0d0d"
        )
        self.canvas.pack(padx=8, pady=(0, 8), fill="x")

    def push_samples(self, channel_key, samples):
        """Append new int16 samples to the named channel's rolling buffer."""
        if channel_key in self.buffers:
            self.buffers[channel_key].extend(samples)

    def clear(self):
        for buf in self.buffers.values():
            buf.clear()
        self.canvas.delete("all")

    def redraw(self):
        self.canvas.delete("all")
        cw = self.canvas.winfo_width() or self.width
        ch = self.canvas.winfo_height() or self.height
        mid = ch / 2

        # Center reference line
        self.canvas.create_line(0, mid, cw, mid, fill="#222222")

        for key, _label, color in self.channels:
            buf = self.buffers[key]
            if not buf:
                continue

            n = len(buf)
            step = max(1, n // cw)
            num_points = max(1, n // step)
            x_step = cw / num_points

            points = []
            x = 0.0
            for i in range(0, n, step):
                sample = buf[i]
                y = mid - (sample / 32768.0) * (mid * 0.9)
                points.append(x)
                points.append(y)
                x += x_step
                if x > cw:
                    break

            if len(points) >= 4:
                self.canvas.create_line(*points, fill=color, width=1)


class AudioVisualizer(ctk.CTkFrame):
    def __init__(self, master, width=200, height=100, **kwargs):
        super().__init__(master, width=width, height=height, **kwargs)
        self.width = width
        self.height = height
        self.output_level = 0
        self.create_widgets()

    def create_widgets(self):
        self.canvas = ctk.CTkCanvas(
            self, 
            width=self.width, 
            height=self.height,
            highlightthickness=0,
            bg="#2b2b2b"
        )
        self.canvas.pack(fill="both", expand=True)

    def draw_bar(self, level):
        self.canvas.delete("all")
        
        # Calculate normalized level (0.0 to 1.0)
        normalized = min(level / 32767.0, 1.0)
        
        # Constants for segmented display
        num_segments = 20
        segment_gap = 2
        total_width = self.width - 20 # Padding
        segment_width = (total_width - (num_segments - 1) * segment_gap) / num_segments
        
        # Determine number of active segments
        active_segments = int(normalized * num_segments)
        
        start_x = 10
        y_top = self.height * 0.3
        y_bottom = self.height * 0.7
        
        for i in range(num_segments):
            x0 = start_x + i * (segment_width + segment_gap)
            x1 = x0 + segment_width
            
            # Determine color based on index
            if i < num_segments * 0.6:
                color = "#00cc00" # Green
                off_color = "#003300"
            elif i < num_segments * 0.8:
                color = "#cccc00" # Yellow
                off_color = "#333300"
            else:
                color = "#cc0000" # Red
                off_color = "#330000"
            
            fill_color = color if i < active_segments else off_color
            
            self.canvas.create_rectangle(
                x0, y_top, x1, y_bottom,
                fill=fill_color, outline=""
            )
            
        # Draw value text
        self.canvas.create_text(
            self.width / 2, 
            self.height * 0.85, 
            text=f"{int(normalized * 100)}%", 
            fill="#aaaaaa", 
            font=("Consolas", 10)
        )

    def update_level(self, level):
        self.draw_bar(level)


class StatusIndicator(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.status = "idle"
        self.create_widgets()
    
    def create_widgets(self):
        self.badge = ctk.CTkButton(
            self,
            text="● LISTO",
            font=("Arial", 12, "bold"),
            fg_color="#333333",
            text_color="#aaaaaa",
            hover=False,
            height=28,
            corner_radius=14,
            state="disabled"
        )
        self.badge.pack(fill="x", padx=10)

    def set_status(self, status):
        self.status = status
        
        if status == "idle":
            self.badge.configure(text="● INACTIVO", fg_color="#333333", text_color="#aaaaaa")
        elif status == "recording":
            self.badge.configure(text="● GRABANDO", fg_color="#aa0000", text_color="#ffffff")
        elif status == "processing":
            self.badge.configure(text="● PROCESANDO", fg_color="#d35400", text_color="#ffffff")
        elif status == "ready":
            self.badge.configure(text="● EN ESPERA", fg_color="#27ae60", text_color="#ffffff")


class DeviceSelector(ctk.CTkFrame):
    def __init__(self, master, device_type="input", on_change=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.device_type = device_type
        self.on_change = on_change
        self.devices = []
        self.create_widgets()
    
    def create_widgets(self):
        icon = "🎤" if self.device_type == "input" else "🔊"
        title = "Entrada (Mic)" if self.device_type == "input" else "Salida (Sistema)"
        
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 5))
        
        ctk.CTkLabel(header, text=icon, font=("Arial", 16)).pack(side="left", padx=(5, 5))
        ctk.CTkLabel(header, text=title, font=("Arial", 12, "bold"), text_color="#bbbbbb").pack(side="left")
        
        self.combobox = ctk.CTkComboBox(
            self, 
            values=[],
            command=self.on_device_change,
            state="readonly",
            height=30,
            font=("Arial", 11)
        )
        self.combobox.pack(pady=0, padx=5, fill="x")
    
    def set_devices(self, devices, selected=None):
        self.devices = devices
        device_names = [d['name'] for d in devices]
        self.combobox.configure(values=device_names)
        
        if selected:
            for i, dev in enumerate(devices):
                if dev['index'] == selected['index']:
                    self.combobox.set(device_names[i])
                    break
        elif device_names:
            self.combobox.set(device_names[0])
    
    def get_selected_device(self):
        if self.devices and self.combobox.get():
            name = self.combobox.get()
            for dev in self.devices:
                if dev['name'] == name:
                    return dev
        return None
    
    def on_device_change(self, choice):
        if self.on_change:
            self.on_change(self.get_selected_device())


class SessionList(ctk.CTkScrollableFrame):
    def __init__(self, master, on_select=None, on_delete=None, **kwargs):
        super().__init__(master, **kwargs)
        self.on_select = on_select
        self.on_delete = on_delete
        self.sessions = []
        self.selected_session = None
        self.create_widgets()
    
    def create_widgets(self):
        self.empty_label = ctk.CTkLabel(
            self,
            text="No hay sesiones grabadas",
            text_color="#666666",
            font=("Arial", 14)
        )
        self.empty_label.pack(pady=40)
    
    def set_sessions(self, sessions):
        self.sessions = sessions
        self.refresh_list()
    
    def refresh_list(self):
        for widget in self.winfo_children():
            widget.destroy()
        
        if not self.sessions:
            self.empty_label = ctk.CTkLabel(
                self,
                text="No hay sesiones grabadas",
                text_color="#666666",
                font=("Arial", 14)
            )
            self.empty_label.pack(pady=40)
            return
        
        for session in self.sessions:
            self.create_session_item(session)
    
    def create_session_item(self, session):
        # Card style
        frame = ctk.CTkFrame(self, fg_color="#2b2b2b", corner_radius=8, border_width=1, border_color="#333333")
        frame.pack(fill="x", pady=5, padx=5)
        
        # Content frame
        content = ctk.CTkFrame(frame, fg_color="transparent")
        content.pack(fill="x", padx=10, pady=10)
        
        # Header (Name)
        header = ctk.CTkFrame(content, fg_color="transparent")
        header.pack(fill="x")
        
        ctk.CTkLabel(
            header,
            text="📁 " + session['name'],
            font=("Arial", 13, "bold"),
            text_color="#eeeeee"
        ).pack(side="left")
        
        # Details
        details = ctk.CTkFrame(content, fg_color="transparent")
        details.pack(fill="x", pady=(5, 0))
        
        ctk.CTkLabel(
            details,
            text=session['time'],
            font=("Consolas", 11),
            text_color="#888888"
        ).pack(side="left")
        
        # Action buttons (right-aligned, packed in reverse so order is: 📂 then 🗑)
        btn_delete = ctk.CTkButton(
            frame,
            text="🗑 Eliminar",
            height=24,
            width=100,
            fg_color="#7a1f1f",
            hover_color="#a02828",
            font=("Arial", 11),
            command=lambda s=session: self.delete_session(s)
        )
        btn_delete.pack(side="right", padx=(5, 10), pady=(0, 10))

        btn_open = ctk.CTkButton(
            frame,
            text="📂 Abrir",
            height=24,
            width=100,
            fg_color="#2c5282",
            hover_color="#3182ce",
            font=("Arial", 11),
            command=lambda s=session: self.select_session(s)
        )
        btn_open.pack(side="right", padx=5, pady=(0, 10))

    def select_session(self, session):
        self.selected_session = session
        if self.on_select:
            self.on_select(session)

    def delete_session(self, session):
        if self.on_delete:
            self.on_delete(session)


class CopilotPanel(ctk.CTkFrame):
    """Panel lateral que muestra el estado vivo del Copiloto.

    Cinco tarjetas: Tema actual, Preguntas planteadas, Dudas, Preguntas
    sugeridas (clicables -> portapapeles), Decisiones / Action items.
    """

    def __init__(self, master, on_copy=None, **kwargs):
        super().__init__(master, fg_color="#161616", corner_radius=10, **kwargs)
        self.on_copy = on_copy
        self._cards = {}
        self._last_update_ts = 0.0
        self.create_widgets()

    def create_widgets(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=12, pady=(10, 4))

        ctk.CTkLabel(
            header,
            text="🤖 Copiloto",
            font=("Arial", 16, "bold"),
            text_color="#e0e0e0",
        ).pack(side="left")

        self.status_label = ctk.CTkLabel(
            header,
            text="● Inactivo",
            font=("Arial", 11, "bold"),
            text_color="#666666",
        )
        self.status_label.pack(side="right")

        self.summary_label = ctk.CTkLabel(
            self,
            text="Activa el copiloto desde la barra lateral para empezar.",
            font=("Arial", 11, "italic"),
            text_color="#888888",
            wraplength=320,
            justify="left",
        )
        self.summary_label.pack(fill="x", padx=12, pady=(0, 6))

        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self._build_card("tema", "🎯 Tema actual", "#1f3a52")
        self._build_card("preguntas", "❓ Preguntas planteadas", "#3a2a52")
        self._build_card("dudas", "🤔 Dudas detectadas", "#52401f")
        self._build_card("sugeridas", "💡 Te sugiero preguntar", "#1f5238")
        self._build_card("decisiones", "✅ Decisiones / Action items", "#522a2a")

        # Consola de logs (siempre visible, abajo)
        log_header = ctk.CTkFrame(self, fg_color="transparent")
        log_header.pack(fill="x", padx=12, pady=(4, 2))
        ctk.CTkLabel(
            log_header,
            text="📜 Logs",
            font=("Arial", 11, "bold"),
            text_color="#999999",
        ).pack(side="left")

        self.log_box = ctk.CTkTextbox(
            self,
            height=120,
            fg_color="#0d0d0d",
            text_color="#a0e0a0",
            font=("Consolas", 10),
            wrap="word",
        )
        self.log_box.pack(fill="x", padx=12, pady=(0, 10))
        self.log_box.configure(state="disabled")

    def append_log(self, line: str):
        try:
            self.log_box.configure(state="normal")
            self.log_box.insert("end", line + "\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        except Exception:
            pass

    def _build_card(self, key, title, accent):
        card = ctk.CTkFrame(self.scroll, fg_color="#1e1e1e", corner_radius=8)
        card.pack(fill="x", pady=4, padx=2)

        title_bar = ctk.CTkFrame(card, fg_color=accent, corner_radius=6, height=26)
        title_bar.pack(fill="x", padx=2, pady=(2, 0))
        title_bar.pack_propagate(False)

        ctk.CTkLabel(
            title_bar,
            text=title,
            font=("Arial", 11, "bold"),
            text_color="#e8e8e8",
        ).pack(side="left", padx=10)

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="x", padx=8, pady=(4, 8))

        self._cards[key] = {"frame": body, "items": []}

    def set_status(self, status: str):
        if status == "analizando":
            self.status_label.configure(text="● Analizando...", text_color="#e6a800")
        elif status == "listo":
            self.status_label.configure(text="● En vivo", text_color="#22c55e")
        elif status == "error":
            self.status_label.configure(text="● Error", text_color="#aa3333")
        elif status == "inactivo":
            self.status_label.configure(text="● Inactivo", text_color="#666666")
        else:
            self.status_label.configure(text=f"● {status}", text_color="#aaaaaa")

    def update_state(self, state):
        self._last_update_ts = time.time()

        summary = state.resumen_corto or "Esperando contexto..."
        analyses = state.total_analyses
        self.summary_label.configure(
            text=f"{summary}  ({analyses} análisis)"
        )

        self._render_text(self._cards["tema"], [state.tema_actual or "(sin tema definido aún)"])

        preguntas = [
            f"{'✓ ' if q.answered else '• '}{q.text}"
            for q in state.preguntas_planteadas
        ]
        self._render_text(self._cards["preguntas"], preguntas[-12:] if preguntas else ["(ninguna por ahora)"])

        dudas = []
        for d in state.dudas[-10:]:
            line = f"• {d.text}"
            if d.quote:
                line += f"\n   ↳ \"{d.quote}\""
            dudas.append(line)
        self._render_text(self._cards["dudas"], dudas if dudas else ["(ninguna detectada)"])

        self._render_chips(self._cards["sugeridas"], state.preguntas_sugeridas)

        decisiones = []
        for d in state.decisiones:
            tag = "📌" if d.kind == "decision" else "▶"
            line = f"{tag} {d.text}"
            if d.owner:
                line += f"  [{d.owner}]"
            decisiones.append(line)
        self._render_text(self._cards["decisiones"], decisiones if decisiones else ["(ninguna)"])

    def _render_text(self, card, lines):
        for w in card["frame"].winfo_children():
            w.destroy()
        for line in lines:
            ctk.CTkLabel(
                card["frame"],
                text=line,
                font=("Arial", 11),
                text_color="#cccccc",
                wraplength=300,
                justify="left",
                anchor="w",
            ).pack(fill="x", anchor="w", pady=1)

    def _render_chips(self, card, suggestions):
        for w in card["frame"].winfo_children():
            w.destroy()
        if not suggestions:
            ctk.CTkLabel(
                card["frame"],
                text="(esperando sugerencias)",
                font=("Arial", 11, "italic"),
                text_color="#888888",
            ).pack(anchor="w")
            return
        for s in suggestions:
            btn = ctk.CTkButton(
                card["frame"],
                text=s,
                font=("Arial", 11),
                fg_color="#264a36",
                hover_color="#2f6048",
                anchor="w",
                height=30,
                command=lambda text=s: self._copy(text),
            )
            btn.pack(fill="x", pady=2)

    def _copy(self, text):
        if self.on_copy:
            self.on_copy(text)

    def reset(self):
        self.summary_label.configure(text="Esperando contexto...")
        for key in self._cards:
            self._render_text(self._cards[key], ["(sin datos)"])
        self.set_status("inactivo")
