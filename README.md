# Centro Lirmi

Aplicación de escritorio para Windows, independiente de Antigravity, para gestionar **Síntesis**, **Notas Pendientes**, **Monitoreos de Evaluaciones** y **RICE** a partir de planillas de Lirmi.

## Características principales

- **Instalación autónoma en Windows:** incluye Python y todas las bibliotecas requeridas, instalada por usuario en `%LOCALAPPDATA%\Centro Lirmi\app`.
- **Carpetas locales por defecto (fuera de la nube):**
  - `%LOCALAPPDATA%\Centro Lirmi\app\` — programa y dependencias.
  - `%LOCALAPPDATA%\Centro Lirmi\data\` — configuración local y datos sincronizados (fuera de OneDrive).
  - `%LOCALAPPDATA%\Centro Lirmi\Documentos Institucionales\` — carpeta local por defecto para `Plantillas`, `Recursos\PIE` y `Exportaciones` (`Sintesis` y `Monitoreos`), configurable desde la pestaña **Configuración** y accesible con un botón directo.
- **Privacidad de estudiantes:** la aplicación inicia vacía; los datos se obtienen localmente al sincronizar con Lirmi o importar planillas XLS/XLSX y nunca se suben al repositorio ni se incluyen en el instalador.
- **Requisitos del sistema:** comprueba Python, navegador compatible (Chrome / Edge) y LibreOffice, explica qué función afecta cada componente (LibreOffice es opcional y solo se usa para convertir determinados DOCX a PDF) y permite instalarlos con WinGet o descarga oficial.
- **Actualizaciones con verificación SHA-256 y rollback:** consulta GitHub Releases públicos, verifica la integridad del paquete antes de instalar, respalda datos y versión previa, reemplaza únicamente `app\` y permite volver a la versión anterior si falla.

## Desarrollo y pruebas

```powershell
# Compilar interfaz web
cd ui
npm ci
npm run build
cd ..

# Ejecutar pruebas con datos ficticios
python -m unittest discover -s tests -v

# Iniciar en modo desarrollo (con carpeta de datos aislada)
python launcher.py
```

## Empaquetado para Windows

```powershell
.\packaging\build_windows.ps1
```

Genera en `dist\`:
- `centro-lirmi-win64-app-v<version>.zip` + `.sha256` (paquete de auto-actualización).
- `CentroLirmi-Setup-v<version>.exe` + `.sha256` (instalador por usuario con Inno Setup 6, si está disponible).
