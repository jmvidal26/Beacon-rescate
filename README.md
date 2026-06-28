# BeaconRescate - Sistema de Triangulación BLE Offline 🆘

Sistema de rastreo y localización de víctimas en zonas de desastre estructural. Utiliza Bluetooth Low Energy (BLE) y cálculos de proximidad a bajo nivel (C) integrados en una interfaz móvil (Python/Kivy) para operar sin necesidad de conexión a internet o redes celulares.

## 🚀 Arquitectura
- **Frontend/Móvil:** Kivy (Compilado a APK nativo)
- **Lógica Matemática:** C (Vía Cython para máxima velocidad)
- **Base de Datos:** SQLite (Modo WAL) local.

## ⚙️ Requisitos Previos para Desarrollo (Windows/Linux)
Si utilizas Windows, debes ejecutar este entorno dentro de **WSL (Ubuntu)**.

1. Instala las dependencias del sistema operativo:
   ```bash
   sudo apt update
   sudo apt install -y git zip unzip openjdk-17-jdk python3-pip autoconf libtool pkg-config zlib1g-dev libncurses5-dev libncursesw5-dev libtinfo5 cmake libffi-dev libssl-dev