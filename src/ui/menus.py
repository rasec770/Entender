import time

def show_main_menu():
    print("\n" + "="*60)
    print(" 🎙️  ENTENDER - SISTEMA DE GRABACIÓN Y TRANSCRIPCIÓN")
    print("="*60)
    print()
    print(" 📋 MENÚ PRINCIPAL")
    print(" ─" * 40)
    print()
    print(" 1️⃣  🎬  Iniciar grabación (micrófono por defecto)")
    print(" 2️⃣  🎯  Seleccionar micrófono específico")
    print(" 3️⃣  📊  Visualizar amplitud del micrófono")
    print(" 4️⃣  ⚙️  Configuración y herramientas")
    print(" 5️⃣  ❌  Salir del programa")
    print()
    print(" ─" * 40)
    print(" 💡 Atajos rápidos:")
    print("    python main.py --devices   (Lista dispositivos)")
    print("    python main.py --test      (Pruebas de audio)")
    print("    python main.py --visualize (Visualización directo)")
    print()

def show_submenu():
    print("\n" + "="*60)
    print(" ⚙️  CONFIGURACIÓN Y HERRAMIENTAS")
    print("="*60)
    print()
    print(" 📋 SUBMENÚ")
    print(" ─" * 40)
    print()
    print(" 1️⃣  📋  Listar todos los dispositivos de audio")
    print(" 2️⃣  🎤  Probar micrófono (grabación 3 seg)")
    print(" 3️⃣  🎧  Probar canales duales (sistema + micrófono)")
    print(" 4️⃣  🔙  Volver al menú principal")
    print()
    print(" ─" * 40)

def wait_for_return():
    try:
        input("\n 🔄 Presiona Enter para volver al menú principal...")
    except KeyboardInterrupt:
        print("\n\n ⚠️  Interrupción detectada.")

def show_goodbye():
    print("\n" + "="*60)
    print(" ✅ SESIÓN FINALIZADA")
    print(" 📁 Tus archivos han sido guardados correctamente")
    print(" 🎧 ¡Gracias por usar ENTENDER!")
    print("="*60)
