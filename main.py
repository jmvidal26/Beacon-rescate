import sqlite3
import random
import math
import socket
import threading
from kivy.clock import Clock
import subprocess
import re
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.widget import Widget
from kivy.graphics import Color, Line, Ellipse
from kivy.utils import platform

# Herramientas nativas de Android (BLE y Hardware)
if platform == 'android':   
    # pyrefly: ignore [missing-import]
    from jnius import autoclass
    try:

        BluetoothAdapter = autoclass('android.bluetooth.BluetoothAdapter')
        BluetoothLeScanner = autoclass('android.bluetooth.le.BluetoothLeScanner')
        ScanCallback = autoclass('android.bluetooth.le.ScanCallback')
        Context = autoclass('android.content.Context')
        CameraManager = autoclass('android.hardware.camera2.CameraManager')
        PythonActivity = autoclass('org.kivy.android.PythonActivity')
    except Exception as e:
        print(f"Error clases Android Jnius: {e}")
else:
    autoclass = None


# LÓGICA DE ESTIMACIÓN
historial_distancias = {"wifi": [], "ble": []}


def suavizar_valor(nuevo_valor, tipo):
    historial = historial_distancias[tipo]
    historial.append(nuevo_valor)
    if len(historial) > 5:
        historial.pop(0)
    return sum(historial) / len(historial)+2

def calcular_distancia_rssi(rssi):
    rssi_al_metro = -59
    n_propagacion = 2.5
    # Valor base corregido para evitar saltos a cero
    if rssi >= 0 or rssi < -100: 
        return (suavizar_valor(2.0, "ble"), rssi)
    
    distancia = math.pow(10, (rssi_al_metro - rssi) / (10 * n_propagacion))
    distancia_final = suavizar_valor(round(min(distancia, 10.0), 2), "ble")
    return (distancia_final, rssi)

def calcular_distancia_wifi(ping_ms):
    # Aseguramos un rango lógico de ping entre 2ms y 50ms
    ping_ms = max(2.0, min(50.0, float(ping_ms)))
    # Modelo lineal: 2ms cerca, 50ms lejos
    distancia = 0.2 + (ping_ms * 0.18)
    distancia_final = suavizar_valor(round(min(distancia, 10.0), 2), "wifi") +distancia*1.8
    return (distancia_final, ping_ms)

#   ESCÁNER NATIVO BLUETOOTH BLE
class BLEScannerAndroid:
    def __init__(self, callback_funcion):
        self.callback_funcion = callback_funcion
        self.scan_callback = None
        self.scanner = None
        
    def iniciar_escaneo(self):
        try:
            bluetooth_adapter = BluetoothAdapter.getDefaultAdapter()
            if not bluetooth_adapter or not bluetooth_adapter.isEnabled(): return
            self.scanner = bluetooth_adapter.getBluetoothLeScanner()
            
            class MiScanCallback(ScanCallback):
                def __init__(self, puente_funcion):
                    super().__init__()
                    self.puente_funcion = puente_funcion
                def onScanResult(self, callbackType, result):
                    device = result.getDevice()
                    if device: self.puente_funcion(device.getAddress(), result.getRssi())
                        
            self.scan_callback = MiScanCallback(self.callback_funcion)
            self.scanner.startScan(self.scan_callback)
        except Exception as e: print(f"Error BLE inicialización: {e}")

    def detener_escaneo(self):
        try:
            if self.scanner and self.scan_callback: self.scanner.stopScan(self.scan_callback)
        except Exception as e: print(f"Error detener BLE: {e}")


# MONITOR PASIVO DE RED WI-FI (HOTSPOT)
class MonitorWifiHotspot:
    def __init__(self, callback_funcion):
        self.callback_funcion = callback_funcion
        self.activo = False

    def escanear_dispositivos_conectados(self):
        if self.activo:
            return
        self.activo = True

        def barrido_red():
            # Obtener IP local real para detectar el segmento exacto
            hostname = socket.gethostname()
            local_ip = socket.gethostbyname(hostname)
            segmento = ".".join(local_ip.split('.')[:-1]) # Detecta 192.168.137 o el que sea
            
            # Barrido forzado
            for i in range(2, 255):
                if not self.activo: break
                ip_objetivo = f"{segmento}.{i}"
                
                # Ping único para verificar
                proceso = subprocess.run(f"ping -n 1 -w 100 {ip_objetivo}", 
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, shell=True)
                
                if proceso.returncode == 0:
                    match = re.search(r"tiempo[=<](\d+)ms", proceso.stdout)
                    ping_ms = float(match.group(1)) if match else 5.0
                    
                    # Unificar ID: No importa si es ping o socket, el ID siempre será la IP
                    identificador = f"DISPOSITIVO: {ip_objetivo}"
                    
                    # Solo insertamos una vez por ciclo si responde
                    distancia_calculada = round(max(0.5, (ping_ms * 0.18)), 2)
                    
                    # Guardar con un ID único para que el radar no cree puntos extra
                    self.guardar_en_bd_unificada(identificador, "WI-FI", distancia_calculada, ping_ms)

        threading.Thread(target=barrido_red, daemon=True).start()

    def detener_escaneo(self):
        self.activo = False
    
    def guardar_en_bd_unificada(self, mac, tipo, dist, metrica):
        import sqlite3
        try:
            conn = sqlite3.connect("local_rescate_unificado.db")
            cursor = conn.cursor()
            # Esto sobreescribe el punto anterior, evitando que se acumulen fantasmas
            cursor.execute("""
                INSERT OR REPLACE INTO mapa_rescate (mac_address, tipo_red, distancia, metrica, timestamp)
                VALUES (?, ?, ?, ?, datetime('now'))
            """, (mac, tipo, dist, metrica))
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Error DB: {e}")


#  WIDGET DEL RADAR MULTI-MODO
class RadarMapaWidget(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.victimas = []
        Clock.schedule_interval(self.actualizar_canvas, 1.0 / 10.0)

    def actualizar_datos(self, lista_victimas):
        self.victimas = lista_victimas

    def actualizar_canvas(self, dt):
        self.canvas.clear()
        cx = self.x + self.width / 2
        cy = self.y + self.height / 2
        radio_maximo = min(self.width, self.height) / 2 - 20
        if radio_maximo <= 0: return
        escala = radio_maximo / 10.0 

        with self.canvas:
            Color(0.0, 0.4, 0.1, 0.3)
            for metros in [2.5, 5.0, 7.5, 10.0]: Line(circle=(cx, cy, metros * escala), width=1.5)
            Color(0.0, 0.6, 1.0, 1.0)
            Ellipse(pos=(cx - 8, cy - 8), size=(16, 16))
            
            for mac, distancia in self.victimas:
                angulo = (hash(mac) % 360) * (math.pi / 180.0)
                distancia_pixel = min(distancia, 10.0) * escala
                vx = cx + distancia_pixel * math.cos(angulo)
                vy = cy + distancia_pixel * math.sin(angulo)
                Color(1.0, 0.2, 0.2, 1.0) if distancia <= 4.0 else Color(1.0, 0.6, 0.0, 0.9)
                Ellipse(pos=(vx - 9, vy - 9), size=(18, 18))


# INTERFAZ GRÁFICA UNIFICADA
class RescatistaApp(App):
    def build(self):
        self.init_sqlite()
        self.escaneando = False
        self.modo_actual = "WI-FI"
        
        if platform == 'android':
            self.scanner_ble = BLEScannerAndroid(self.procesar_dispositivo_ble)
        self.monitor_wifi = MonitorWifiHotspot(self.procesar_dispositivo_wifi)
        
        layout = BoxLayout(orientation='vertical', padding=15, spacing=10)
        self.status_label = Label(text=f"Modo Activo: {self.modo_actual}\nRadar Listo para Despliegue", size_hint=(1, 0.18), font_size='15sp', halign='center')
        layout.add_widget(self.status_label)
        
        self.radar_widget = RadarMapaWidget(size_hint=(1, 0.52))
        layout.add_widget(self.radar_widget)
        
        self.btn_modo = Button(text="Alternar Modo (Wi-Fi / BLE)", size_hint=(1, 0.15), background_color=(0.5, 0.4, 0.8, 1))
        self.btn_modo.bind(on_press=self.cambiar_modo_rastreo)
        layout.add_widget(self.btn_modo)
        
        self.btn_radar = Button(text="Activar Escáner Táctico", size_hint=(1, 0.15), background_color=(0.0, 0.6, 0.4, 1))
        self.btn_radar.bind(on_press=self.toggle_radar)
        layout.add_widget(self.btn_radar)
        
        Clock.schedule_interval(self.cargar_datos_en_mapa, 1.0)
        return layout

    def init_sqlite(self):
        self.conn = sqlite3.connect('local_rescate_unificado.db', check_same_thread=False)
        self.cursor = self.conn.cursor()
        self.cursor.execute("PRAGMA journal_mode=WAL;")
        # PRIMERO CREAMOS LA TABLA
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS mapa_rescate (
                mac_address TEXT PRIMARY KEY,
                tipo_red TEXT,
                distancia REAL,
                metrica REAL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        # DESPUÉS LIMPIAMOS (es seguro ahora)
        self.cursor.execute("DELETE FROM mapa_rescate") 
        self.conn.commit()

    def cambiar_modo_rastreo(self, instance):
        if self.escaneando: return
        self.modo_actual = "BLE" if self.modo_actual == "WI-FI" else "WI-FI"
        self.status_label.text = f"Modo Activo: {self.modo_actual}\nListos para iniciar."

    def toggle_radar(self, instance):
        if not self.escaneando:
            self.escaneando = True
            self.btn_radar.text = "Detener Rastreo"
            self.btn_radar.background_color = (0.8, 0.2, 0.2, 1)
            
            if self.modo_actual == "BLE" and platform == 'android':
                self.scanner_ble.iniciar_escaneo()
            elif self.modo_actual == "WI-FI":
                self.reloj_wifi = Clock.schedule_interval(lambda dt: self.monitor_wifi.escanear_dispositivos_conectados(), 5.0)
                self.monitor_wifi.escanear_dispositivos_conectados()
        else:
            self.escaneando = False
            self.btn_radar.text = "Activar Escáner Táctico"
            self.btn_radar.background_color = (0.0, 0.6, 0.4, 1)
            if hasattr(self, 'reloj_wifi'): 
                Clock.unschedule(self.reloj_wifi)
            self.monitor_wifi.detener_escaneo()

    def procesar_dispositivo_ble(self, mac, rssi):
        dist, metrica = calcular_distancia_rssi(rssi)
        self.guardar_en_bd(mac, "BLE", dist, metrica)

    def procesar_dispositivo_wifi(self, mac, ip, ping_ms):
        if ip.startswith("172.20.") or ip == "127.0.0.1":
            return
        dist, metrica = calcular_distancia_wifi(ping_ms)
        self.guardar_en_bd(mac, "WI-FI", dist, metrica)

    def guardar_en_bd(self, mac, tipo, dist, metrica):
        try:
            self.cursor.execute('''
                INSERT OR REPLACE INTO mapa_rescate (mac_address, tipo_red, distancia, metrica, timestamp)
                VALUES (?, ?, ?, ?, datetime('now', 'localtime'))
            ''', (mac, tipo, dist, metrica))
            self.conn.commit()
        except Exception as e:
            print(f"Error guardando en BD: {e}")

    def cargar_datos_en_mapa(self, dt):
        try:
            # Seleccionamos solo el más reciente (LIMIT 1) para evitar duplicados
            self.cursor.execute("""
                SELECT mac_address, distancia, tipo_red, metrica 
                FROM mapa_rescate 
                ORDER BY timestamp DESC LIMIT 1
            """)
            ultimo = self.cursor.fetchone()
            
            if ultimo:
                # Actualizamos el radar con una lista de un solo elemento
                self.radar_widget.actualizar_datos([(ultimo[0], ultimo[1])])
                
                # Actualizamos la etiqueta de texto
                unidad = "dBm" if ultimo[2] == "BLE" else "ms"
                self.status_label.text = f"¡Dispositivo Detectado!\nIP: {ultimo[0]}\nDistancia: {ultimo[1]}m | Señal: {ultimo[3]} {unidad}"
        except Exception as e:
            print(f"Error en mapa: {e}")

if __name__ == '__main__':
    RescatistaApp().run()