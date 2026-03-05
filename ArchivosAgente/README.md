# Analyst Agent

Agente de IA que analiza datos de produccion de una embotelladora (3 CSVs desde Google Drive), identifica las llenadoras con mayor porcentaje de perdida, genera un reporte semanal en HTML enriquecido y lo envia por correo automaticamente.

## Tabla de Contenidos

- [Requisitos Previos](#requisitos-previos)
- [Instalacion](#instalacion)
- [Configuracion de Google Drive](#configuracion-de-google-drive)
- [Configuracion](#configuracion)
  - [Variables de Google Drive](#variables-de-google-drive)
  - [Variables del LLM](#variables-del-llm)
  - [Variables de SMTP](#variables-de-smtp)
  - [Variables del Agente](#variables-del-agente)
- [Estructura de Datos](#estructura-de-datos)
- [Puesta en Marcha Paso a Paso](#puesta-en-marcha-paso-a-paso)
- [Ejecucion Manual](#ejecucion-manual)
- [Ejecucion Automatica (macOS)](#ejecucion-automatica-macos)
- [Arquitectura](#arquitectura)
- [Solucion de Problemas](#solucion-de-problemas)

---

## Requisitos Previos

1. **Python 3.11+**

2. **uv** — Gestor de entornos y dependencias para Python.
   ```bash
   # macOS (Homebrew)
   brew install uv

   # O con el instalador oficial
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

3. **Un LLM accesible via API compatible con OpenAI** — Cualquiera de estas opciones:
   - [Ollama](https://ollama.com) corriendo localmente (recomendado para empezar)
   - OpenAI, Groq, Together, OpenRouter, o cualquier API compatible

4. **Cuenta de correo con acceso SMTP** — Gmail con App Password es lo mas sencillo (ver seccion SMTP).

5. **Service Account de Google Cloud** — Para descargar CSVs automaticamente desde Google Drive (ver seccion Configuracion de Google Drive).

## Instalacion

```bash
# 1. Clonar el repositorio
git clone <url-del-repo> analyst-agent
cd analyst-agent

# 2. Instalar dependencias (uv crea el entorno virtual automaticamente)
uv sync

# 3. Crear archivo de configuracion
cp .env.example .env

# 4. Editar .env con tus valores (ver seccion Configuracion)
```

Despues de `uv sync`, el entorno virtual queda en `.venv/` con todas las dependencias instaladas. No necesitas activar el entorno manualmente — `uv run` lo hace por ti.

## Configuracion de Google Drive

El agente descarga automaticamente los 3 CSVs de produccion desde una carpeta compartida en Google Drive. Esto requiere una configuracion unica:

### A) Google Cloud Console (~10 min, una sola vez)

1. Crear un proyecto en [console.cloud.google.com](https://console.cloud.google.com).
2. Ir a **APIs & Services > Library** y habilitar **Google Drive API**.
3. Ir a **APIs & Services > Credentials > Create Credentials > Service Account**.
4. Crear la Service Account (no necesita roles especiales).
5. Click en la Service Account creada > **Keys > Add Key > Create new key > JSON**.
6. Guardar el archivo JSON como `credentials/service_account.json` en la raiz del proyecto.
7. Copiar el email de la Service Account (ej: `sophia@mi-proyecto.iam.gserviceaccount.com`).

### B) Compartir carpeta en Google Drive (~2 min)

1. Abrir la carpeta **"AgenteGEPP"** en Google Drive.
2. Click derecho > **Compartir**.
3. Agregar el email de la Service Account como **Lector** (solo lectura).
4. Copiar el **folder ID** de la URL: `https://drive.google.com/drive/folders/ESTE_ES_EL_ID`.
5. Ponerlo en `.env` como `GDRIVE_FOLDER_ID`.

### Notas importantes

- "Compartidos conmigo" no es una carpeta real en la API. Al compartir el folder con la Service Account, esta lo accede directamente por ID.
- El JSON key **no expira** (a diferencia de OAuth2 tokens). Ideal para launchd.
- Scope de solo lectura: `drive.readonly`.
- Los permisos se propagan a subcarpetas automaticamente.

### Estructura en Drive

```
AgenteGEPP/
├── 27-02-2026/
│   ├── TABLADEVINCULACIONANUAL.csv
│   ├── TABLADEVINCULACIONCONAGENTE.csv
│   └── TABLADEVINCULACIONCONAGENTECAJAS.csv
├── 20-02-2026/
│   └── ...
└── 13-02-2026/
    └── ...
```

El agente detecta automaticamente la carpeta mas reciente (patron `DD-MM-YYYY`).

## Configuracion

Toda la configuracion se maneja a traves del archivo `.env`. Copia `.env.example` y edita los valores:

```bash
cp .env.example .env
```

### Variables de Google Drive

| Variable | Descripcion | Ejemplo |
|---|---|---|
| `GDRIVE_SERVICE_ACCOUNT_KEY` | Ruta al JSON de la Service Account | `credentials/service_account.json` |
| `GDRIVE_FOLDER_ID` | ID del folder "AgenteGEPP" en Drive | `1aBcDeFgHiJkLmNoPqRs` |
| `DATA_DIR` | Directorio local para CSVs descargados | `data/current` |

> Si `DATA_DIR` ya contiene los 3 CSVs, la descarga de Drive se salta automaticamente. Esto permite usar CSVs locales para pruebas.

### Variables del LLM

| Variable | Descripcion | Ejemplo |
|---|---|---|
| `LLM_BASE_URL` | URL base de la API del LLM | `http://localhost:11434/v1` |
| `LLM_API_KEY` | API key (para Ollama usa cualquier texto) | `ollama` |
| `LLM_MODEL` | Modelo a utilizar | `llama3.1:8b` |

**Ejemplos de configuracion por proveedor:**

```bash
# Ollama (local)
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=llama3.1:8b

# OpenAI
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=sk-...
LLM_MODEL=gpt-4o-mini

# Groq
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_API_KEY=gsk_...
LLM_MODEL=llama-3.1-70b-versatile

# Gemini (Google AI Studio, OpenAI-compatible)
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
LLM_API_KEY=AIza...
LLM_MODEL=gemini-1.5-flash
```

> Si usas Ollama, asegurate de que el modelo este descargado: `ollama pull llama3.1:8b`

> Si usas Gemini, la API key se genera en Google AI Studio y se coloca en `LLM_API_KEY`.

### Variables de SMTP

| Variable | Descripcion | Ejemplo |
|---|---|---|
| `SMTP_HOST` | Servidor SMTP | `smtp.office365.com` |
| `SMTP_PORT` | Puerto SMTP | `587` |
| `SMTP_USE_TLS` | Usar TLS (true/false) | `true` |
| `SMTP_USER` | Usuario SMTP | `A01782364@tec.mx` |
| `SMTP_PASSWORD` | Contrasena o App Password | `abcd efgh ijkl mnop` |
| `EMAIL_FROM` | Direccion del remitente | `A01782364@tec.mx` |
| `EMAIL_RECIPIENTS` | Destinatarios separados por comas | `joseyague@tec.mx` |
| `EMAIL_SUBJECT_PREFIX` | Prefijo del asunto del correo | `[Analyst] Reporte Semanal de Llenadoras` |

**Configurar Gmail con App Password:**

1. Ir a tu cuenta de Google > Seguridad > Verificacion en dos pasos (activarla si no esta).
2. Ir a Seguridad > Contrasenas de aplicaciones.
3. Crear una contrasena de aplicacion para "Correo".
4. Copiar la contrasena de 16 caracteres generada y usarla en `SMTP_PASSWORD`.

### Variables del Agente

| Variable | Descripcion | Default |
|---|---|---|
| `AGENT_MAX_ITERATIONS` | Maximo de iteraciones del loop del agente | `10` |
| `AGENT_TEMPERATURE` | Temperatura del LLM (0 = deterministico, 1 = creativo) | `0.3` |
| `TOP_FILLERS_COUNT` | Cantidad de llenadoras en el ranking | `10` |
| `TOP_STOPPAGES_COUNT` | Razones de paro por llenadora | `3` |
| `LOG_LEVEL` | Nivel de logging (DEBUG, INFO, WARNING, ERROR) | `INFO` |
| `LOG_FILE` | Ruta del archivo de log | `logs/analyst.log` |

## Estructura de Datos

El agente trabaja con 3 archivos CSV que se generan desde el sistema de produccion:

### TABLADEVINCULACIONCONAGENTECAJAS.csv (Produccion semanal)

Resumen de produccion por llenadora para la semana. Una fila por llenadora.

| Columna | Tipo | Descripcion |
|---|---|---|
| Weeks in Calendar DateTime | Texto | Semana (ej: "08 2026") |
| Plant | Texto | Nombre de la planta |
| Machine Name | Texto | Identificador de la llenadora |
| Cajas Esperadas | Numero | Cajas que deberian haberse producido |
| Cajas Reales | Numero | Cajas realmente producidas |
| Cajas Perdidas contra esperadas | Numero | Diferencia (puede ser negativa) |
| % de Perdida | Decimal | Porcentaje de perdida (ej: 0.65 = 65%) |
| Desempeno | Decimal | Ratio de desempeno |

### TABLADEVINCULACIONCONAGENTE.csv (Paros semanales)

Detalle de paros por llenadora, razon y job. Multiples filas por llenadora.

| Columna | Tipo | Descripcion |
|---|---|---|
| Weeks in Calendar DateTime | Texto | Semana (ej: "08 2026") |
| Planta | Texto | Nombre de la planta |
| Llenadora | Texto | Identificador de la llenadora |
| Horimetro | Texto | Categoria (Desempeno, Equipo, Proceso, etc.) |
| Razon | Texto | Descripcion de la razon de paro |
| Job aosicado | Texto | Producto asociado al paro |
| Total de Horas de Paro | Numero | Horas de paro para esa combinacion |

### TABLADEVINCULACIONANUAL.csv (Historico anual)

Mismo formato que la tabla semanal pero con datos de todo el anio, agrupados por mes. Se usa para calcular promedios historicos y dar contexto.

### Relacion entre tablas

- `weekly_cajas.Machine Name` = `weekly_downtime.Llenadora` = `annual.Llenadora`
- `weekly_cajas.Plant` = `weekly_downtime.Planta` = `annual.Planta`

## Puesta en Marcha Paso a Paso

Si quieres dejarlo funcionando en tu computadora aunque aun te falte info final de Drive o correo, usa este orden:

1. **Instala y prepara el proyecto**
   ```bash
   git clone <url-del-repo> analyst-agent
   cd analyst-agent/ArchivosAgente
   uv sync
   cp .env.example .env
   ```

2. **Configura primero lo minimo para que arranque** (aunque sea en modo pruebas)
   - En `.env` llena al menos:
     - `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`
     - `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`, `EMAIL_RECIPIENTS`
   - Si todavia no tienes Drive listo, deja `GDRIVE_FOLDER_ID=` vacio y usa CSVs locales.

3. **Prueba solo datos locales (sin Drive)**
   - Crea `data/current` y copia ahi estos 3 archivos con **nombre exacto**:
     - `TABLADEVINCULACIONANUAL.csv`
     - `TABLADEVINCULACIONCONAGENTE.csv`
     - `TABLADEVINCULACIONCONAGENTECAJAS.csv`

4. **Haz una ejecucion manual end-to-end**
   ```bash
   uv run python -m analyst.main
   ```
   - Debes ver en logs: `Analyst Agent finalizado exitosamente`.

5. **Confirma envio de correo**
   - Primero usa tu propio correo en `EMAIL_RECIPIENTS` para no spamear al equipo.
   - Si falla SMTP, revisa App Password, host y puerto (seccion de SMTP).

6. **Activa Google Drive cuando ya tengas el acceso completo**
   - Guarda la key en `credentials/service_account.json`.
   - Completa `GDRIVE_FOLDER_ID` en `.env`.
   - Comparte la carpeta de Drive con el email de la Service Account.

7. **Programa el envio semanal automatico (macOS)**
   ```bash
   ./scripts/install_schedule.sh
   launchctl list | grep analyst
   ```
   - Por defecto corre los lunes a las 11:50.
   - Cambia dia/hora editando `schedules/com.analyst.agent.plist` y reinstala.

8. **Checklist final de produccion**
   - [ ] El comando manual corre sin errores.
   - [ ] Llega el correo de prueba.
   - [ ] `launchctl list | grep analyst` muestra `com.analyst.agent`.
   - [ ] `logs/analyst.log` muestra una corrida semanal exitosa.
   - [ ] La carpeta mas reciente de Drive contiene los 3 CSVs.

## Ejecucion Manual

```bash
# Desde la raiz del proyecto
uv run python -m analyst.main
```

Esto ejecuta el pipeline completo:
1. Descarga los 3 CSVs de la carpeta mas reciente en Google Drive (o usa los locales).
2. Carga los CSVs con DuckDB y ejecuta queries de preprocesamiento.
3. El agente analiza los datos usando herramientas (tools) para consultar rankings y detalles.
4. El agente genera un reporte HTML con estilos inline y colores de severidad.
5. Envia el reporte por correo a los destinatarios configurados.

Para probar sin LLM ni email (solo preprocesamiento):

```bash
uv run python -c "
from analyst.config import load_settings
from analyst.data.loader import create_connection
from analyst.data.preprocessor import build_report_data

settings = load_settings()
con = create_connection(settings)
report = build_report_data(con, settings)
con.close()
print(report)
"
```

Los logs se escriben tanto en consola como en el archivo configurado (`logs/analyst.log` por defecto).

## Ejecucion Automatica (macOS)

El proyecto incluye un plist de `launchd` para ejecutar el agente automaticamente cada lunes a las 11:50 AM.

### Instalar la tarea programada

```bash
./scripts/install_schedule.sh
```

Esto:
- Genera el plist con las rutas absolutas del proyecto.
- Lo instala en `~/Library/LaunchAgents/`.
- Lo carga con `launchctl`.

### Verificar que esta instalado

```bash
launchctl list | grep analyst
```

Deberia mostrar una linea con `com.analyst.agent`.

### Ver logs de launchd

```bash
# Stdout
tail -f logs/launchd_stdout.log

# Stderr
tail -f logs/launchd_stderr.log

# Log de la aplicacion
tail -f logs/analyst.log
```

### Desinstalar la tarea programada

```bash
launchctl bootout gui/$(id -u)/com.analyst.agent
rm ~/Library/LaunchAgents/com.analyst.agent.plist
```

### Cambiar dia y hora

Edita `schedules/com.analyst.agent.plist` y modifica `StartCalendarInterval`:

```xml
<key>StartCalendarInterval</key>
<dict>
    <key>Weekday</key>
    <integer>1</integer>   <!-- 1=Lunes, 2=Martes, ..., 7=Domingo -->
    <key>Hour</key>
    <integer>11</integer>  <!-- Hora (0-23) -->
    <key>Minute</key>
    <integer>50</integer>  <!-- Minuto (0-59) -->
</dict>
```

Despues de editar, reinstala con `./scripts/install_schedule.sh`.

## Arquitectura

```
analyst-agent/
├── pyproject.toml                  # Dependencias y metadata del proyecto
├── .env.example                    # Plantilla de configuracion
├── .gitignore
├── src/analyst/
│   ├── main.py                     # Orquestador principal
│   ├── config.py                   # Carga de .env → dataclass Settings
│   ├── data/
│   │   ├── models.py               # Dataclasses: FillerStats, PlantSummary, ReportData
│   │   ├── loader.py               # Carga de 3 CSVs con DuckDB
│   │   └── preprocessor.py         # Queries SQL: rankings, paros, plantas
│   ├── gdrive/
│   │   └── downloader.py           # Descarga de CSVs desde Google Drive
│   ├── agent/
│   │   ├── client.py               # Factory del cliente OpenAI
│   │   ├── tools.py                # Definicion de 4 tools + ToolContext
│   │   ├── prompts.py              # System prompt, analysis prompt, HTML prompt
│   │   └── loop.py                 # Loop manual de tool-calling
│   └── email/
│       ├── sender.py               # Envio SMTP con TLS
│       └── templates.py            # HTML fallback si el agente falla
├── scripts/
│   ├── run_analyst.sh              # Wrapper para launchd
│   └── install_schedule.sh         # Instalador del plist
├── schedules/
│   └── com.analyst.agent.plist     # Definicion de launchd
├── examples/
│   └── sample_report.html          # HTML de ejemplo con datos reales
├── credentials/                    # JSON de Service Account (gitignored)
├── data/                           # CSVs descargados (gitignored)
└── logs/                           # Logs de ejecucion (gitignored)
```

### Pipeline

```
Google Drive (3 CSVs)
  → Descarga automatica de la carpeta mas reciente (DD-MM-YYYY)
  → Carga con DuckDB (read_csv_auto)
  → Queries SQL: top 10 llenadoras, razones de paro por frecuencia/hora,
    resumen por planta, contexto historico
  → ReportData (dataclass)
  → Fase 1: Agente analiza datos con 4 tools → texto plano
  → Fase 2: Agente convierte analisis → HTML con estilos inline
  → Fase 3: Envio por SMTP
```

### Tools del Agente

El agente dispone de 4 herramientas para consultar los datos pre-procesados:

| Tool | Descripcion |
|---|---|
| `get_filler_ranking(limit)` | Ranking de llenadoras por % de perdida con produccion y horas de paro |
| `get_filler_details(filler_name)` | Detalle + razones de paro por frecuencia/hora + contexto historico |
| `get_overall_summary()` | Resumen general con desglose por planta |
| `get_plant_ranking()` | Ranking de plantas por % de perdida promedio |

### Fallback

Si el agente falla (LLM no disponible, error de parsing, etc.), el sistema genera automaticamente un reporte HTML basico usando la plantilla de respaldo (`email/templates.py`) con los datos pre-procesados, asegurando que siempre se envie un correo.

## Solucion de Problemas

### "Variable de entorno requerida: ..."

Falta una variable en tu `.env`. Compara contra `.env.example` y agrega la que falta.

### "No se encontraron CSVs en data/current"

Los CSVs no se encontraron localmente y Google Drive no esta configurado. Opciones:
- Configura `GDRIVE_FOLDER_ID` en `.env` (ver seccion Google Drive).
- O coloca manualmente los 3 CSVs en el directorio `DATA_DIR`.

### "CSVs faltantes en carpeta ..."

La carpeta mas reciente en Drive no contiene los 3 CSVs esperados. Verifica que la carpeta tenga los archivos con los nombres exactos.

### Error de conexion al LLM

```
Connection refused / Connection error
```

- Si usas Ollama: verifica que este corriendo (`ollama serve`) y que el modelo este descargado (`ollama list`).
- Si usas una API remota: verifica `LLM_BASE_URL` y `LLM_API_KEY`.

### Error de SMTP / autenticacion

```
SMTPAuthenticationError
```

- Gmail: asegurate de usar un App Password, no tu contrasena normal.
- Verifica que `SMTP_USER` y `SMTP_PASSWORD` sean correctos.
- Verifica que `SMTP_HOST` y `SMTP_PORT` correspondan a tu proveedor.

### El reporte HTML se ve sin formato

Algunos clientes de correo eliminan estilos. El agente usa estilos inline para maxima compatibilidad, pero si el HTML se ve mal:
- Revisa el log para ver si se uso la plantilla de respaldo ("Usando template HTML de respaldo").
- Si el agente genera HTML mal formado, prueba con un modelo mas capaz (e.g., `llama3.1:70b` o `gpt-4o-mini`).

### launchd no ejecuta la tarea

```bash
# Verificar estado
launchctl list | grep analyst

# Ver errores
cat logs/launchd_stderr.log

# Reinstalar
./scripts/install_schedule.sh
```

Si el exit status no es `0`, revisa que `uv` este en el PATH de launchd. El script `run_analyst.sh` deberia manejar esto, pero si tienes problemas, agrega la ruta de uv al inicio del script.
