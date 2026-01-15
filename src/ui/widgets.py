import customtkinter as ctk
import array

from ..audio.visualizer import get_amplitude_bar as get_ascii_bar


class AudioVisualizer(ctk.CTkFrame):
    def __init__(self, master, width=400, height=100, **kwargs):
        super().__init__(master, width=width, height=height, **kwargs)
        self.width = width
        self.height = height
        self.levels = [0] * 50
        self.create_widgets()
    
    def create_widgets(self):
        self.canvas = ctk.CTkCanvas(
            self, 
            width=self.width, 
            height=self.height,
            bg="transparent",
            highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)
        
        self.label = ctk.CTkLabel(self, text="Nivel de Audio", font=("Arial", 12))
        self.label.place(relx=0.5, rely=0.05, anchor="center")
        
        self.value_label = ctk.CTkLabel(self, text="0", font=("Arial", 24, "bold"))
        self.value_label.place(relx=0.5, rely=0.5, anchor="center")
        
        self.draw_bar(0)
    
    def draw_bar(self, level):
        normalized = min(level / 32767.0, 1.0)
        bar_width = int(normalized * (self.width - 40))
        
        color = "#00ff00"
        if normalized > 0.3:
            color = "#ffff00"
        if normalized > 0.7:
            color = "#ff0000"
        
        self.canvas.delete("all")
        
        x_offset = 20
        self.canvas.create_rectangle(
            x_offset, self.height * 0.3,
            x_offset + bar_width, self.height * 0.7,
            fill=color, outline=""
        )
        
        self.canvas.create_rectangle(
            x_offset, self.height * 0.3,
            x_offset + (self.width - 40), self.height * 0.7,
            outline="#444444", width=2
        )
        
        self.label = ctk.CTkLabel(self, text="Nivel de Audio", font=("Arial", 12))
        self.label.place(relx=0.5, rely=0.05, anchor="center")
        
        self.value_label = ctk.CTkLabel(self, text=f"{int(level)}", font=("Arial", 24, "bold"))
        self.value_label.place(relx=0.5, rely=0.5, anchor="center")
    
    def update_level(self, level):
        self.draw_bar(level)
        self.value_label.configure(text=f"{int(level)}")


class StatusIndicator(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.status = "idle"
        self.create_widgets()
    
    def create_widgets(self):
        self.indicator = ctk.CTkLabel(
            self, 
            text="●", 
            font=("Arial", 40),
            text_color="#666666"
        )
        self.indicator.pack(pady=10)
        
        self.label = ctk.CTkLabel(
            self, 
            text="Inactivo", 
            font=("Arial", 14)
        )
        self.label.pack(pady=5)
    
    def set_status(self, status):
        self.status = status
        
        if status == "idle":
            self.indicator.configure(text_color="#666666")
            self.label.configure(text="Inactivo")
        elif status == "recording":
            self.indicator.configure(text_color="#ff0000")
            self.label.configure(text="Grabando")
        elif status == "processing":
            self.indicator.configure(text_color="#ffaa00")
            self.label.configure(text="Procesando")
        elif status == "ready":
            self.indicator.configure(text_color="#00ff00")
            self.label.configure(text="Listo")


class DeviceSelector(ctk.CTkFrame):
    def __init__(self, master, device_type="input", on_change=None, **kwargs):
        super().__init__(master, **kwargs)
        self.device_type = device_type
        self.on_change = on_change
        self.devices = []
        self.create_widgets()
    
    def create_widgets(self):
        title = "Dispositivo de Entrada" if self.device_type == "input" else "Dispositivo de Salida"
        
        self.label = ctk.CTkLabel(self, text=title, font=("Arial", 14, "bold"))
        self.label.pack(pady=(10, 5), padx=10)
        
        self.combobox = ctk.CTkComboBox(
            self, 
            values=[],
            command=self.on_device_change,
            state="readonly"
        )
        self.combobox.pack(pady=5, padx=10, fill="x")
        
        self.refresh_btn = ctk.CTkButton(
            self,
            text="🔄 Actualizar",
            command=self.refresh_devices,
            width=100
        )
        self.refresh_btn.pack(pady=10)
    
    def set_devices(self, devices, selected=None):
        self.devices = devices
        device_names = [d['name'] for d in devices]
        self.combobox.configure(values=device_names)
        
        if selected:
            for i, dev in enumerate(devices):
                if dev['index'] == selected['index']:
                    self.combobox.set(i)
                    break
        elif device_names:
            self.combobox.set(0)
    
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
    
    def refresh_devices(self):
        if self.on_change:
            self.on_change(None, refresh=True)


class SessionList(ctk.CTkScrollableFrame):
    def __init__(self, master, on_select=None, **kwargs):
        super().__init__(master, **kwargs)
        self.on_select = on_select
        self.sessions = []
        self.selected_session = None
        self.create_widgets()
    
    def create_widgets(self):
        self.empty_label = ctk.CTkLabel(
            self,
            text="No hay sesiones grabadas",
            text_color="#888888"
        )
        self.empty_label.pack(pady=20)
    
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
                text_color="#888888"
            )
            self.empty_label.pack(pady=20)
            return
        
        for session in self.sessions:
            self.create_session_item(session)
    
    def create_session_item(self, session):
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.pack(fill="x", pady=5, padx=5)
        
        name_label = ctk.CTkLabel(
            frame,
            text=session['name'],
            font=("Arial", 12, "bold"),
            anchor="w"
        )
        name_label.pack(fill="x", pady=2)
        
        info_label = ctk.CTkLabel(
            frame,
            text=f"📁 {session['path']} | 🕒 {session['time']}",
            font=("Arial", 10),
            text_color="#888888",
            anchor="w"
        )
        info_label.pack(fill="x", pady=2)
        
        select_btn = ctk.CTkButton(
            frame,
            text="Seleccionar",
            width=100,
            height=30,
            command=lambda s=session: self.select_session(s)
        )
        select_btn.pack(pady=5, anchor="e")
    
    def select_session(self, session):
        self.selected_session = session
        if self.on_select:
            self.on_select(session)
