# Beacon-rescate

Prototipo en Python y Kivy para estimación básica de proximidad mediante Bluetooth Low Energy (BLE) y barrido de red Wi-Fi local, con almacenamiento local en SQLite y visualización de radar.

## Archivos del repositorio

- `main.py`: Prototipo en Python/Kivy (`RescatistaApp`) que incluye:
  - Estimación y suavizado de distancia para RSSI BLE y respuesta Wi-Fi.
  - Escáner BLE nativo para Android (`BLEScannerAndroid`).
  - Monitor de red Wi-Fi local (`MonitorWifiHotspot`).
  - Base de datos SQLite en modo WAL (`local_rescate_unificado.db`).
  - Widget gráfico de radar (`RadarMapaWidget`).
- `requirements.txt`: Dependencias declaradas:
  - `kivy==2.3.0`
  - `cython==3.0.10`
  - `buildozer==1.5.0`

## Nota sobre el estado actual

Este repositorio contiene actualmente únicamente `main.py` y `requirements.txt`. Los módulos en C/Cython y el archivo `buildozer.spec` no se encuentran en el repositorio.

## Ejecución básica

```bash
pip install -r requirements.txt
python main.py
```
