import time

import customtkinter as ctk  # type: ignore
from collections import deque # type: ignore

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
        super().__init__(
            master,
            width=width,
            height=height,
            fg_color="#181b1e",
            corner_radius=7,
            border_width=1,
            border_color="#2b3137",
            **kwargs,
        )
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
            bg="#181b1e"
        )
        self.canvas.pack(fill="both", expand=True, padx=1, pady=1)
        self.draw_bar(0)

    def draw_bar(self, level):
        self.canvas.delete("all")

        normalized = min(level / 32767.0, 1.0)
        cw = max(100, self.canvas.winfo_width() or self.width)
        ch = max(44, self.canvas.winfo_height() or self.height)

        self.canvas.create_text(
            10,
            12,
            text="Nivel",
            anchor="w",
            fill="#8b949e",
            font=("Arial", 9, "bold"),
        )
        self.canvas.create_text(
            cw - 10,
            12,
            text=f"{int(normalized * 100)}%",
            anchor="e",
            fill="#b6bec8",
            font=("Consolas", 9),
        )

        num_segments = 24
        segment_gap = 2
        total_width = cw - 20
        segment_width = (total_width - (num_segments - 1) * segment_gap) / num_segments
        active_segments = int(normalized * num_segments)

        start_x = 10
        y_top = ch - 22
        y_bottom = ch - 11

        for i in range(num_segments):
            x0 = start_x + i * (segment_width + segment_gap)
            x1 = x0 + segment_width

            if i < num_segments * 0.6:
                color = "#22c55e"
            elif i < num_segments * 0.8:
                color = "#d4a72c"
            else:
                color = "#ef4444"

            fill_color = color if i < active_segments else "#252b2f"

            self.canvas.create_rectangle(
                x0, y_top, x1, y_bottom,
                fill=fill_color, outline=""
            )

    def update_level(self, level):
        self.draw_bar(level)


class StatusIndicator(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(
            master,
            fg_color="#181b1e",
            corner_radius=7,
            border_width=1,
            border_color="#2b3137",
            height=32,
            **kwargs,
        )
        self.status = "idle"
        self.create_widgets()

    def create_widgets(self):
        self.pack_propagate(False)
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="both", expand=True, padx=10)

        self.dot = ctk.CTkLabel(
            row,
            text="●",
            font=("Arial", 12, "bold"),
            text_color="#8b949e",
            width=16,
        )
        self.dot.pack(side="left")

        self.label = ctk.CTkLabel(
            row,
            text="Listo",
            font=("Arial", 11, "bold"),
            text_color="#b6bec8",
            anchor="w",
        )
        self.label.pack(side="left", padx=(4, 0), fill="x", expand=True)

    def set_status(self, status):
        self.status = status
        styles = {
            "idle": ("Listo", "#8b949e", "#2b3137"),
            "recording": ("Grabando", "#ef4444", "#543038"),
            "processing": ("Procesando", "#f3c96b", "#554225"),
            "ready": ("Sesión lista", "#35d07f", "#2d5a3e"),
        }
        text, dot_color, border_color = styles.get(status, (status, "#8b949e", "#2b3137"))
        self.configure(border_color=border_color)
        self.dot.configure(text_color=dot_color)
        self.label.configure(text=text, text_color="#d7dde4")


class DeviceSelector(ctk.CTkFrame):
    def __init__(self, master, device_type="input", on_change=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.device_type = device_type
        self.on_change = on_change
        self.devices = []
        self.create_widgets()
    
    def create_widgets(self):
        title = "Micrófono" if self.device_type == "input" else "Sistema"
        
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 6))
        
        ctk.CTkLabel(
            header,
            text=title,
            font=("Arial", 12, "bold"),
            text_color="#cfd6dd",
            anchor="w",
        ).pack(side="left")
        
        self.combobox = ctk.CTkComboBox(
            self,
            values=[],
            command=self.on_device_change,
            state="readonly",
            height=32,
            font=("Arial", 11),
            dropdown_font=("Arial", 11),
            fg_color="#20252a",
            border_color="#3a424b",
            button_color="#3a424b",
            button_hover_color="#4b5560",
            dropdown_fg_color="#1d2227",
            dropdown_hover_color="#2a3239",
            text_color="#edf2f7",
            dropdown_text_color="#edf2f7",
            corner_radius=7,
        )
        self.combobox.pack(pady=0, fill="x")
    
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
    """Panel central del Copiloto: header + 5 tarjetas en grid horizontal.

    Cada tarjeta tiene su propio scroll interno para que las listas largas
    no rompan el layout.
    """

    CARDS = [
        ("tema", "🎯 Tema actual", "#1f3a52"),
        ("preguntas", "❓ Preguntas planteadas", "#3a2a52"),
        ("dudas", "🤔 Dudas detectadas", "#52401f"),
        ("sugeridas", "💡 Te sugiero preguntar", "#1f5238"),
        ("decisiones", "✅ Decisiones / Action items", "#522a2a"),
    ]

    def __init__(self, master, on_copy=None, **kwargs):
        super().__init__(master, fg_color="#161616", corner_radius=10, **kwargs)
        self.on_copy = on_copy
        self._cards = {}
        self._last_update_ts = 0.0
        self.create_widgets()

    def create_widgets(self):
        # Header: titulo + estado
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=14, pady=(10, 4))

        ctk.CTkLabel(
            header,
            text="🤖 Copiloto",
            font=("Arial", 18, "bold"),
            text_color="#e0e0e0",
        ).pack(side="left")

        self.status_label = ctk.CTkLabel(
            header,
            text="● Inactivo",
            font=("Arial", 12, "bold"),
            text_color="#666666",
        )
        self.status_label.pack(side="right")

        self.cost_label = ctk.CTkLabel(
            header,
            text="💲 $0.0000",
            font=("Consolas", 12, "bold"),
            text_color="#e6a800",
        )
        self.cost_label.pack(side="right", padx=(0, 14))

        self.images_label = ctk.CTkLabel(
            header,
            text="",
            font=("Arial", 12, "bold"),
            text_color="#8b5cf6",
        )
        self.images_label.pack(side="right", padx=(0, 14))

        # Resumen corto debajo del header
        self.summary_label = ctk.CTkLabel(
            self,
            text="Activa el copiloto desde la barra lateral para empezar.",
            font=("Arial", 13, "italic"),
            text_color="#b8b8b8",
            wraplength=1300,
            justify="left",
            anchor="w",
        )
        self.summary_label.pack(fill="x", padx=14, pady=(0, 10))
        self.bind("<Configure>", self._on_panel_resize)
        self._last_panel_w = 0

        # Grid horizontal: 5 columnas, expandibles
        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        for i in range(len(self.CARDS)):
            grid.grid_columnconfigure(i, weight=1, uniform="cards")
        grid.grid_rowconfigure(0, weight=1)

        for col, (key, title, accent) in enumerate(self.CARDS):
            self._build_card(grid, col, key, title, accent)

    def _build_card(self, parent, col, key, title, accent):
        card = ctk.CTkFrame(parent, fg_color="#1e1e1e", corner_radius=8)
        card.grid(row=0, column=col, padx=4, sticky="nsew")

        title_bar = ctk.CTkFrame(card, fg_color=accent, corner_radius=6, height=34)
        title_bar.pack(fill="x", padx=2, pady=(2, 0))
        title_bar.pack_propagate(False)

        ctk.CTkLabel(
            title_bar,
            text=title,
            font=("Arial", 13, "bold"),
            text_color="#ffffff",
        ).pack(side="left", padx=10)

        body = ctk.CTkScrollableFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=4, pady=(4, 6))

        canvas = getattr(body, "_parent_canvas", None)
        def _on_wheel(event, c=canvas):
            if c is None:
                return
            try:
                c.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except Exception:
                pass
            return "break"
        self._cards[key] = {
            "frame": body,
            "items": [],
            "last_w": 0,
            "wrap": 210,
            "card_widget": card,
            "wheel_handler": _on_wheel,
        }
        body.bind("<Configure>", lambda e, k=key: self._on_card_resize(k, e))
        self._bind_wheel_recursive(card, _on_wheel)

    def _bind_wheel_recursive(self, widget, handler):
        try:
            widget.bind("<MouseWheel>", handler, add="+")
        except Exception:
            pass
        for child in widget.winfo_children():
            self._bind_wheel_recursive(child, handler)

    def _rebind_card_wheel(self, key):
        card = self._cards.get(key)
        if not card:
            return
        self._bind_wheel_recursive(card["card_widget"], card["wheel_handler"])

    def set_pending_images(self, count: int):
        try:
            if count > 0:
                self.images_label.configure(text=f"🖼 {count}")
            else:
                self.images_label.configure(text="")
        except Exception:
            pass

    def update_cost(self, breakdown):
        try:
            total = breakdown.total_usd
            mins = breakdown.streaming_audio_seconds / 60.0
            if total < 0.01:
                txt = f"💲 ${total:.4f}"
            else:
                txt = f"💲 ${total:.3f}"
            if mins >= 0.1:
                txt += f"  ·  {mins:.1f} min"
            self.cost_label.configure(text=txt)
        except Exception:
            pass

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

        self._render_text("tema", [state.tema_actual or "(sin tema definido aún)"])

        preguntas = [
            f"{'✓ ' if q.answered else '• '}{q.text}"
            for q in state.preguntas_planteadas
        ]
        self._render_text("preguntas", preguntas[-12:] if preguntas else ["(ninguna por ahora)"])

        dudas = []
        for d in state.dudas[-10:]:
            line = f"• {d.text}"
            if d.quote:
                line += f"\n   ↳ \"{d.quote}\""
            dudas.append(line)
        self._render_text("dudas", dudas if dudas else ["(ninguna detectada)"])

        self._render_chips("sugeridas", state.preguntas_sugeridas)

        decisiones = []
        for d in state.decisiones:
            tag = "📌" if d.kind == "decision" else "▶"
            line = f"{tag} {d.text}"
            if d.owner:
                line += f"  [{d.owner}]"
            decisiones.append(line)
        self._render_text("decisiones", decisiones if decisiones else ["(ninguna)"])

    def _render_text(self, key, lines):
        card = self._cards[key] if isinstance(key, str) else key
        for w in card["frame"].winfo_children():
            w.destroy()
        wrap = card.get("wrap", 210)
        for line in lines:
            ctk.CTkLabel(
                card["frame"],
                text=line,
                font=("Arial", 12),
                text_color="#d0d0d0",
                wraplength=wrap,
                justify="left",
                anchor="w",
            ).pack(fill="x", anchor="w", pady=3)
        if isinstance(key, str):
            self._rebind_card_wheel(key)

    def _render_chips(self, key, suggestions):
        card = self._cards[key] if isinstance(key, str) else key
        for w in card["frame"].winfo_children():
            w.destroy()
        if not suggestions:
            ctk.CTkLabel(
                card["frame"],
                text="(esperando sugerencias)",
                font=("Arial", 12, "italic"),
                text_color="#888888",
            ).pack(anchor="w")
            if isinstance(key, str):
                self._rebind_card_wheel(key)
            return
        wrap = max(80, card.get("wrap", 200) - 16)
        for s in suggestions:
            chip = ctk.CTkFrame(card["frame"], fg_color="#264a36", corner_radius=6)
            chip.pack(fill="x", pady=3)
            lbl = ctk.CTkLabel(
                chip,
                text=s,
                font=("Arial", 12),
                text_color="#e8e8e8",
                wraplength=wrap,
                justify="left",
                anchor="w",
            )
            lbl.pack(fill="x", padx=8, pady=6)
            for w in (chip, lbl):
                w.bind("<Button-1>", lambda e, text=s: self._copy(text))
                w.bind("<Enter>", lambda e, c=chip: c.configure(fg_color="#2f6048"))
                w.bind("<Leave>", lambda e, c=chip: c.configure(fg_color="#264a36"))
                try:
                    w.configure(cursor="hand2")
                except Exception:
                    pass
        if isinstance(key, str):
            self._rebind_card_wheel(key)

    def _copy(self, text):
        if self.on_copy:
            self.on_copy(text)

    def _on_panel_resize(self, event):
        w = max(200, event.width - 40)
        if abs(w - self._last_panel_w) < 10:
            return
        self._last_panel_w = w
        try:
            self.summary_label.configure(wraplength=w)
        except Exception:
            pass

    def _on_card_resize(self, key, event):
        card = self._cards.get(key)
        if not card:
            return
        # Restar padding interno + scrollbar (~25 px)
        new_wrap = max(80, event.width - 30)
        if abs(new_wrap - card.get("last_w", 0)) < 8:
            return
        card["last_w"] = new_wrap
        card["wrap"] = new_wrap
        chip_wrap = max(80, new_wrap - 16)
        for child in card["frame"].winfo_children():
            if isinstance(child, ctk.CTkLabel):
                try:
                    child.configure(wraplength=new_wrap)
                except Exception:
                    pass
            elif isinstance(child, ctk.CTkFrame):
                # chip de sugerencias: actualizar el Label interno
                for sub in child.winfo_children():
                    if isinstance(sub, ctk.CTkLabel):
                        try:
                            sub.configure(wraplength=chip_wrap)
                        except Exception:
                            pass

    def reset(self):
        self.summary_label.configure(text="Esperando contexto...")
        for key in self._cards:
            self._render_text(key, ["(sin datos)"])
        self.set_status("inactivo")
        try:
            self.cost_label.configure(text="💲 $0.0000")
        except Exception:
            pass


class BottomPanel(ctk.CTkFrame):
    """Panel inferior con tabs Chat / Logs.

    El Chat es un chat con el Copiloto (input + burbujas). Logs muestra los
    eventos del sistema en una textbox. El panel es colapsable: cuando esta
    colapsado solo se ve la barra de tabs.
    """

    def __init__(self, master, on_send_chat=None, collapsed_height: int = 32,
                 expanded_height: int = 240, **kwargs):
        super().__init__(master, fg_color="#161616", corner_radius=8, **kwargs)
        self.on_send_chat = on_send_chat
        self.collapsed_height = collapsed_height
        self.expanded_height = expanded_height
        self.expanded = True
        self.active_tab = "chat"
        self._sending = False
        self.create_widgets()
        self.set_expanded(True)

    def create_widgets(self):
        # --- Barra de tabs ---
        tabs = ctk.CTkFrame(self, fg_color="transparent", height=self.collapsed_height)
        tabs.pack(fill="x", padx=8, pady=(4, 0))
        tabs.pack_propagate(False)

        self.tab_chat_btn = ctk.CTkButton(
            tabs,
            text="💬 Chat",
            font=("Arial", 11, "bold"),
            fg_color="#1f2937",
            hover_color="#2a3441",
            text_color="#e0e0e0",
            width=110,
            height=24,
            command=lambda: self._switch_tab("chat"),
        )
        self.tab_chat_btn.pack(side="left", padx=(0, 4))

        self.tab_logs_btn = ctk.CTkButton(
            tabs,
            text="📜 Logs",
            font=("Arial", 11, "bold"),
            fg_color="transparent",
            hover_color="#222222",
            text_color="#888888",
            width=110,
            height=24,
            command=lambda: self._switch_tab("logs"),
        )
        self.tab_logs_btn.pack(side="left")

        self.collapse_btn = ctk.CTkButton(
            tabs,
            text="▾",
            font=("Arial", 12, "bold"),
            fg_color="transparent",
            hover_color="#222222",
            text_color="#888888",
            width=28,
            height=24,
            command=self.toggle,
        )
        self.collapse_btn.pack(side="right")

        # --- Body container ---
        self.body = ctk.CTkFrame(self, fg_color="transparent")

        # Tab Chat
        self.chat_frame = ctk.CTkFrame(self.body, fg_color="transparent")
        self.chat_scroll = ctk.CTkScrollableFrame(self.chat_frame, fg_color="#0d0d0d")
        self.chat_scroll.pack(fill="both", expand=True, padx=8, pady=(6, 0))

        input_row = ctk.CTkFrame(self.chat_frame, fg_color="transparent")
        input_row.pack(fill="x", padx=8, pady=6)

        self.chat_input = ctk.CTkEntry(
            input_row,
            placeholder_text="Preguntale al copiloto... (Enter para enviar)",
            font=("Arial", 12),
            height=32,
        )
        self.chat_input.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.chat_input.bind("<Return>", lambda e: self._on_send())

        self.send_btn = ctk.CTkButton(
            input_row,
            text="Enviar",
            font=("Arial", 11, "bold"),
            fg_color="#0f766e",
            hover_color="#14b8a6",
            width=70,
            height=32,
            command=self._on_send,
        )
        self.send_btn.pack(side="right")

        # Tab Logs
        self.logs_frame = ctk.CTkFrame(self.body, fg_color="transparent")
        self.log_box = ctk.CTkTextbox(
            self.logs_frame,
            fg_color="#0d0d0d",
            text_color="#a0e0a0",
            font=("Consolas", 10),
            wrap="word",
        )
        self.log_box.pack(fill="both", expand=True, padx=8, pady=(6, 6))
        self.log_box.configure(state="disabled")

        # Activar el tab default
        self._switch_tab("chat")

    def _switch_tab(self, tab: str):
        self.active_tab = tab
        # Pintar tabs
        if tab == "chat":
            self.tab_chat_btn.configure(fg_color="#1f2937", text_color="#e0e0e0")
            self.tab_logs_btn.configure(fg_color="transparent", text_color="#888888")
            self.logs_frame.pack_forget()
            self.chat_frame.pack(fill="both", expand=True)
        else:
            self.tab_logs_btn.configure(fg_color="#1f2937", text_color="#e0e0e0")
            self.tab_chat_btn.configure(fg_color="transparent", text_color="#888888")
            self.chat_frame.pack_forget()
            self.logs_frame.pack(fill="both", expand=True)
        if not self.expanded:
            self.set_expanded(True)

    def toggle(self):
        self.set_expanded(not self.expanded)

    def set_expanded(self, expanded: bool):
        self.expanded = expanded
        if expanded:
            self.collapse_btn.configure(text="▾")
            self.body.pack(fill="both", expand=True, padx=4, pady=(0, 4))
            self.configure(height=self.expanded_height)
        else:
            self.collapse_btn.configure(text="▸")
            self.body.pack_forget()
            self.configure(height=self.collapsed_height)

    # ---- Logs API ----
    def append_log(self, line: str):
        try:
            self.log_box.configure(state="normal")
            self.log_box.insert("end", line + "\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        except Exception:
            pass

    # ---- Chat API ----
    def add_chat_message(self, role: str, text: str):
        """role: 'user' | 'assistant' | 'system'"""
        bubble = ctk.CTkFrame(
            self.chat_scroll,
            fg_color="#1f2937" if role == "user" else "#0f3a36" if role == "assistant" else "#3a2a1f",
            corner_radius=8,
        )
        anchor = "e" if role == "user" else "w"
        bubble.pack(fill="x", pady=3, anchor=anchor, padx=4)

        who = "Tú" if role == "user" else ("🤖 Copiloto" if role == "assistant" else "Sistema")
        ctk.CTkLabel(
            bubble,
            text=who,
            font=("Arial", 10, "bold"),
            text_color="#9aa0a6" if role != "user" else "#a0c0e0",
            anchor="w",
        ).pack(fill="x", padx=10, pady=(6, 0))
        ctk.CTkLabel(
            bubble,
            text=text,
            font=("Arial", 12),
            text_color="#e8e8e8",
            wraplength=900,
            justify="left",
            anchor="w",
        ).pack(fill="x", padx=10, pady=(0, 8))
        try:
            # Scroll al final
            self.update_idletasks()
            self.chat_scroll._parent_canvas.yview_moveto(1.0)
        except Exception:
            pass

    def set_sending(self, sending: bool):
        self._sending = sending
        try:
            if sending:
                self.send_btn.configure(text="...", state="disabled")
                self.chat_input.configure(state="disabled")
            else:
                self.send_btn.configure(text="Enviar", state="normal")
                self.chat_input.configure(state="normal")
                self.chat_input.focus_set()
        except Exception:
            pass

    def _on_send(self):
        if self._sending:
            return
        text = self.chat_input.get().strip()
        if not text:
            return
        self.chat_input.delete(0, "end")
        if self.on_send_chat:
            self.on_send_chat(text)


# Alias para no romper imports si alguien sigue importando LogConsole
LogConsole = BottomPanel
