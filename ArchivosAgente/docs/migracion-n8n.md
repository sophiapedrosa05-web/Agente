# Migración de Sophia Agent a n8n

Guía completa para replicar el pipeline de Sophia Agent (Google Drive → DuckDB → LLM Agent → Email) como un workflow de n8n.

---

## Tabla de Contenidos

- [Resumen de la Migración](#resumen-de-la-migración)
- [Prerequisitos](#prerequisitos)
- [Arquitectura del Workflow](#arquitectura-del-workflow)
- [Opción A: Self-Hosted con DuckDB (Recomendada)](#opción-a-self-hosted-con-duckdb-recomendada)
- [Opción B: n8n Cloud con JavaScript puro](#opción-b-n8n-cloud-con-javascript-puro)
- [Paso 1: Descargar CSVs de Google Drive](#paso-1-descargar-csvs-de-google-drive)
- [Paso 2: Parsear CSVs](#paso-2-parsear-csvs)
- [Paso 3: Preprocesar Datos](#paso-3-preprocesar-datos)
- [Paso 4: Agente con Tool-Calling](#paso-4-agente-con-tool-calling)
- [Paso 5: Generar HTML](#paso-5-generar-html)
- [Paso 6: Enviar Email](#paso-6-enviar-email)
- [Configuración de Credenciales](#configuración-de-credenciales)
- [Workflow Completo (JSON Exportable)](#workflow-completo-json-exportable)
- [Diferencias Clave vs Pipeline Python](#diferencias-clave-vs-pipeline-python)
- [Troubleshooting](#troubleshooting)

---

## Resumen de la Migración

### Pipeline Python actual

```
Google Drive (Service Account)
  → Descarga 3 CSVs de carpeta más reciente (DD-MM-YYYY)
  → DuckDB: read_csv_auto → SQL queries (JOINs, ranking, freq/hora)
  → ReportData (dataclass)
  → LLM Fase 1: Análisis con 4 tools → texto plano
  → LLM Fase 2: Texto → HTML con estilos inline
  → SMTP: envío de email
```

### Equivalencia en n8n

| Paso Python | Nodo n8n | Notas |
|---|---|---|
| `gdrive/downloader.py` | **Google Drive** (x3) + **Code** (detectar carpeta) | Un nodo por CSV |
| `data/loader.py` | **Extract From File** (x3) | CSV → JSON items |
| `data/preprocessor.py` | **Code** (Python o JS) | DuckDB (self-hosted) o JS puro (cloud) |
| `agent/loop.py` (Fase 1) | **AI Agent** + **Tools** | Loop automático de tool-calling |
| `agent/loop.py` (Fase 2) | **OpenAI Chat Model** | Prompt directo, sin tools |
| `email/sender.py` | **Send Email** (SMTP) | HTML body |

---

## Prerequisitos

### Para n8n Cloud
- Cuenta n8n Cloud
- Credenciales Google (OAuth2 recomendado)
- Credenciales OpenAI o endpoint compatible
- Credenciales SMTP

### Para n8n Self-Hosted (recomendado para DuckDB)
- Docker + Docker Compose
- Imagen custom de n8n con DuckDB instalado (ver sección abajo)
- Mismas credenciales que Cloud

---

## Arquitectura del Workflow

```
┌─────────────┐
│   Schedule   │  (Trigger: cada lunes 11:50)
│   Trigger    │
└──────┬──────┘
       │
       ▼
┌─────────────┐
│  Code Node  │  Listar subcarpetas de Drive
│ (HTTP Req)  │  Detectar la más reciente (DD-MM-YYYY)
└──────┬──────┘
       │
       ▼
┌─────────────────────────────────────────┐
│         Google Drive (x3)               │
│  Descargar: annual.csv, weekly.csv,     │
│             cajas.csv                   │
└──────┬──────────┬──────────┬───────────┘
       │          │          │
       ▼          ▼          ▼
┌─────────────────────────────────────────┐
│      Extract From File (x3)             │
│      CSV → JSON items                   │
└──────┬──────────┬──────────┬───────────┘
       │          │          │
       ▼          ▼          ▼
┌─────────────────────────────────────────┐
│           Code Node                     │
│  Preprocesar: rankings, JOINs,          │
│  freq/hora, resumen por planta          │
│  (DuckDB o JavaScript)                  │
└──────┬──────────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────────┐
│          AI Agent Node                  │
│  ┌─────────────┐ ┌──────────────────┐   │
│  │ OpenAI Chat │ │ Tools (x4):      │   │
│  │   Model     │ │ get_filler_rank  │   │
│  │ (sub-node)  │ │ get_filler_det   │   │
│  └─────────────┘ │ get_overall_sum  │   │
│                   │ get_plant_rank   │   │
│                   └──────────────────┘   │
└──────┬──────────────────────────────────┘
       │ (texto plano del análisis)
       ▼
┌─────────────┐
│  OpenAI     │  Fase 2: análisis → HTML
│  (HTTP Req) │
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ Send Email  │  SMTP con HTML body
│   (SMTP)    │
└─────────────┘
```

---

## Opción A: Self-Hosted con DuckDB (Recomendada)

Esta opción replica exactamente el pipeline Python usando DuckDB dentro de n8n. Requiere un Docker custom.

### Docker Compose

```yaml
# docker-compose.yml
services:
  n8n:
    image: docker.n8n.io/n8nio/n8n:latest
    ports:
      - "5678:5678"
    environment:
      - N8N_RUNNERS_MODE=internal_launcher
      - N8N_RUNNERS_LAUNCHER_RUNNER_CUSTOM_IMAGE=n8n-python-duckdb:latest
      - N8N_RUNNERS_EXTERNAL_ALLOW=duckdb,pandas
      - N8N_RUNNERS_STDLIB_ALLOW=*
    volumes:
      - n8n_data:/home/node/.n8n
      - ./data:/data  # Montar directorio para CSVs temporales

volumes:
  n8n_data:
```

### Dockerfile para el Task Runner con DuckDB

```dockerfile
# Dockerfile.runner
FROM n8nio/n8n-task-runners:latest

USER root
RUN pip3 install duckdb pandas --break-system-packages
USER node
```

### Build y arranque

```bash
# Construir imagen custom del runner
docker build -f Dockerfile.runner -t n8n-python-duckdb:latest .

# Levantar n8n
docker compose up -d
```

---

## Opción B: n8n Cloud con JavaScript puro

Si no puedes usar self-hosted, todo el preprocesamiento se hace en JavaScript dentro de Code Nodes. Sin DuckDB, los JOINs se implementan manualmente.

**Ventaja:** Funciona en n8n Cloud sin configuración de Docker.
**Desventaja:** Código más largo y verbose; no tiene la elegancia de SQL.

---

## Paso 1: Descargar CSVs de Google Drive

### 1a. Detectar la carpeta más reciente

n8n no tiene un nodo nativo para "listar subcarpetas y parsear nombres como fechas". Usamos un **Code Node** con el **HTTP Request Node** (o la API de Google Drive directamente).

#### Opción: HTTP Request Node

```
Nodo: HTTP Request
Método: GET
URL: https://www.googleapis.com/drive/v3/files
Query Parameters:
  q: '<FOLDER_ID>' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false
  fields: files(id,name)
  pageSize: 100
Authentication: Google OAuth2 (predefined credential)
```

#### Seguido de Code Node para parsear fechas

```javascript
// Code Node: Detectar carpeta más reciente
// Recibe la lista de carpetas del HTTP Request

const folders = $input.first().json.files;

// Parsear nombres DD-MM-YYYY y encontrar la más reciente
const dateRegex = /^(\d{2})-(\d{2})-(\d{4})$/;
let mostRecent = null;
let mostRecentDate = null;

for (const folder of folders) {
  const match = folder.name.match(dateRegex);
  if (match) {
    const [, day, month, year] = match;
    const date = new Date(parseInt(year), parseInt(month) - 1, parseInt(day));
    if (!mostRecentDate || date > mostRecentDate) {
      mostRecentDate = date;
      mostRecent = folder;
    }
  }
}

if (!mostRecent) {
  throw new Error('No se encontraron carpetas con patrón DD-MM-YYYY');
}

return [{
  json: {
    folderId: mostRecent.id,
    folderName: mostRecent.name,
    folderDate: mostRecentDate.toISOString(),
  }
}];
```

### 1b. Listar archivos en la carpeta

```
Nodo: HTTP Request
Método: GET
URL: https://www.googleapis.com/drive/v3/files
Query Parameters:
  q: '{{ $json.folderId }}' in parents and trashed=false
  fields: files(id,name)
Authentication: Google OAuth2
```

### 1c. Descargar los 3 CSVs

Usar 3 nodos **Google Drive → Download File**, uno por cada CSV. Filtrar por nombre:

```
Nodo: Google Drive
Operación: Download
File: By ID
File ID: {{ expresión que extrae el ID del archivo por nombre }}
```

**Alternativa más simple:** Un solo **Code Node** que busca los 3 archivos por nombre en la lista y pasa sus IDs como outputs separados.

```javascript
// Code Node: Extraer IDs de los 3 CSVs
const files = $input.first().json.files;
const fileMap = {};
for (const f of files) {
  fileMap[f.name] = f.id;
}

const expected = [
  'TABLADEVINCULACIONANUAL.csv',
  'TABLADEVINCULACIONCONAGENTE.csv',
  'TABLADEVINCULACIONCONAGENTECAJAS.csv'
];

const missing = expected.filter(name => !fileMap[name]);
if (missing.length > 0) {
  throw new Error(`CSVs faltantes: ${missing.join(', ')}`);
}

return expected.map(name => ({
  json: {
    fileName: name,
    fileId: fileMap[name],
  }
}));
```

Esto genera 3 items, cada uno con `fileId`. Luego un nodo **Google Drive → Download** procesa los 3 items automáticamente (n8n itera sobre items).

---

## Paso 2: Parsear CSVs

Después de descargar, cada CSV está como binary data. Usa **Extract From File**:

```
Nodo: Extract From File
Operación: CSV
Input Binary Field: data
```

Esto convierte cada fila del CSV en un item JSON. Ejemplo de output para `weekly_cajas`:

```json
{
  "Weeks in Calendar DateTime": "08 2026",
  "Plant": "Gepp Celaya",
  "Machine Name": "CEN-CEL-PET02-LL01",
  "Cajas Esperadas": "185038.2288405",
  "Cajas Reales": "62973.7171",
  "Cajas Perdidas contra esperadas": "122064.5117405",
  "% de Perdida": "0.659671855407337",
  "Desempeno": "0.341891150982133"
}
```

**Nota:** Los valores numéricos vienen como strings. El Code Node de preprocesamiento debe hacer `parseFloat()`.

---

## Paso 3: Preprocesar Datos

### Opción A: DuckDB en Python (Self-Hosted)

```python
# Code Node (Python) — Preprocesamiento con DuckDB
# Este nodo recibe los 3 CSVs ya parseados como JSON items.
# Los convierte a DataFrames y ejecuta las queries SQL.

import json
import duckdb

# Separar los items por tipo de CSV (vienen taggeados)
items = $input.all()

annual_rows = []
weekly_rows = []
cajas_rows = []

for item in items:
    data = item["json"]
    source = data.get("_source", "")
    if source == "annual":
        annual_rows.append(data)
    elif source == "weekly":
        weekly_rows.append(data)
    elif source == "cajas":
        cajas_rows.append(data)

con = duckdb.connect(":memory:")

# Registrar datos como tablas
if cajas_rows:
    con.execute("CREATE TABLE weekly_cajas AS SELECT * FROM read_json_auto(?)",
                [json.dumps(cajas_rows)])
if weekly_rows:
    con.execute("CREATE TABLE weekly_downtime AS SELECT * FROM read_json_auto(?)",
                [json.dumps(weekly_rows)])
if annual_rows:
    con.execute("CREATE TABLE annual AS SELECT * FROM read_json_auto(?)",
                [json.dumps(annual_rows)])

# Query: Top 10 fillers por % de perdida
top_fillers = con.execute("""
    SELECT
        c."Machine Name" AS name,
        c."Plant" AS plant,
        CAST(c."% de Perdida" AS DOUBLE) * 100 AS loss_pct,
        CAST(c."Cajas Esperadas" AS DOUBLE) AS expected_cases,
        CAST(c."Cajas Reales" AS DOUBLE) AS actual_cases,
        CAST(c."Cajas Perdidas contra esperadas" AS DOUBLE) AS lost_cases,
        CAST(c."Desempeno" AS DOUBLE) AS performance,
        COALESCE(d.total_hours, 0) AS total_downtime_hours
    FROM weekly_cajas c
    LEFT JOIN (
        SELECT "Llenadora",
               SUM(CAST("Total de Horas de Paro" AS DOUBLE)) AS total_hours
        FROM weekly_downtime
        GROUP BY "Llenadora"
    ) d ON c."Machine Name" = d."Llenadora"
    WHERE CAST(c."% de Perdida" AS DOUBLE) > 0
    ORDER BY CAST(c."% de Perdida" AS DOUBLE) DESC
    LIMIT 10
""").fetchall()

# Query: Plant summaries
plant_summaries = con.execute("""
    SELECT
        c."Plant" AS name,
        COUNT(DISTINCT c."Machine Name") AS filler_count,
        AVG(CAST(c."% de Perdida" AS DOUBLE)) * 100 AS avg_loss_pct,
        SUM(CAST(c."Cajas Perdidas contra esperadas" AS DOUBLE)) AS total_lost_cases,
        COALESCE(d.total_hours, 0) AS total_downtime_hours
    FROM weekly_cajas c
    LEFT JOIN (
        SELECT "Planta",
               SUM(CAST("Total de Horas de Paro" AS DOUBLE)) AS total_hours
        FROM weekly_downtime
        GROUP BY "Planta"
    ) d ON c."Plant" = d."Planta"
    GROUP BY c."Plant", d.total_hours
    ORDER BY avg_loss_pct DESC
""").fetchall()

# Construir resultado
report = {
    "period_week": cajas_rows[0].get("Weeks in Calendar DateTime", "N/A") if cajas_rows else "N/A",
    "total_fillers": len(cajas_rows),
    "top_fillers": [],
    "plant_summaries": [],
}

for row in top_fillers:
    name = row[0]

    # Top 3 stoppages por frecuencia/hora
    stoppages = con.execute("""
        SELECT
            "Razon", "Horimetro",
            SUM(CAST("Total de Horas de Paro" AS DOUBLE)) AS total_hours,
            COUNT(*) AS occurrences,
            COUNT(*) / NULLIF(SUM(CAST("Total de Horas de Paro" AS DOUBLE)), 0) AS freq_per_hour
        FROM weekly_downtime
        WHERE "Llenadora" = ?
        GROUP BY "Razon", "Horimetro"
        HAVING SUM(CAST("Total de Horas de Paro" AS DOUBLE)) > 0
        ORDER BY freq_per_hour DESC
        LIMIT 3
    """, [name]).fetchall()

    # Contexto histórico
    hist = con.execute("""
        SELECT AVG(monthly_total) FROM (
            SELECT SUM(CAST("Total de Horas de Paro" AS DOUBLE)) AS monthly_total
            FROM annual
            WHERE "Llenadora" = ?
            GROUP BY "Months in Calendar DateTime"
        )
    """, [name]).fetchone()

    report["top_fillers"].append({
        "name": name,
        "plant": row[1],
        "loss_pct": round(row[2], 2),
        "expected_cases": round(row[3], 2),
        "actual_cases": round(row[4], 2),
        "lost_cases": round(row[5], 2),
        "performance": round(row[6], 4),
        "total_downtime_hours": round(row[7], 2),
        "top_stoppages": [
            {
                "reason": s[0] or "Sin especificar",
                "category": s[1] or "N/A",
                "total_hours": round(s[2], 4),
                "occurrences": int(s[3]),
                "frequency_per_hour": round(s[4], 2) if s[4] else 0,
            }
            for s in stoppages
        ],
        "hist_avg_hours": round(hist[0], 2) if hist and hist[0] else None,
    })

for row in plant_summaries:
    report["plant_summaries"].append({
        "name": row[0],
        "filler_count": int(row[1]),
        "avg_loss_pct": round(row[2], 2),
        "total_lost_cases": round(row[3], 2),
        "total_downtime_hours": round(row[4], 2),
    })

con.close()

return [{"json": report}]
```

### Opción B: JavaScript puro (n8n Cloud)

Si no puedes instalar DuckDB, el preprocesamiento se hace con JavaScript. Es más verboso pero funciona en n8n Cloud.

```javascript
// Code Node (JavaScript) — Preprocesamiento sin DuckDB
// Recibe 3 inputs: cajas, weekly_downtime, annual
// Cada input es un array de JSON items (un item por fila del CSV)

// Obtener datos de cada input
// NOTA: En n8n, si usas un Merge node para combinar los 3 CSVs,
// puedes acceder a cada input con $input.all() y filtrar por tag.
// Aquí asumimos que los datos ya vienen combinados con un campo _source.

const allItems = $input.all().map(i => i.json);

const cajasRows = allItems.filter(r => r._source === 'cajas');
const weeklyRows = allItems.filter(r => r._source === 'weekly');
const annualRows = allItems.filter(r => r._source === 'annual');

// --- Helper: parsear float ---
function pf(val) {
  const n = parseFloat(val);
  return isNaN(n) ? 0 : n;
}

// --- Overall stats ---
const periodWeek = cajasRows[0]?.['Weeks in Calendar DateTime'] ?? 'N/A';
const totalFillers = cajasRows.length;

let overallLossSum = 0;
let overallLostCases = 0;
let overallExpectedCases = 0;

for (const r of cajasRows) {
  overallLossSum += pf(r['% de Perdida']);
  overallLostCases += pf(r['Cajas Perdidas contra esperadas']);
  overallExpectedCases += pf(r['Cajas Esperadas']);
}
const overallAvgLoss = (overallLossSum / totalFillers) * 100;

// --- Downtime totals por llenadora ---
const downtimeByFiller = {};
for (const r of weeklyRows) {
  const filler = r['Llenadora'];
  if (!downtimeByFiller[filler]) downtimeByFiller[filler] = 0;
  downtimeByFiller[filler] += pf(r['Total de Horas de Paro']);
}

// --- Top 10 fillers por % perdida (solo positivos, descendente) ---
const fillersWithLoss = cajasRows
  .filter(r => pf(r['% de Perdida']) > 0)
  .sort((a, b) => pf(b['% de Perdida']) - pf(a['% de Perdida']))
  .slice(0, 10);

// --- Top 3 stoppages por filler (frecuencia/hora) ---
function getTopStoppages(fillerName, limit = 3) {
  const fillerRows = weeklyRows.filter(r => r['Llenadora'] === fillerName);

  // Agrupar por (Razon, Horimetro)
  const groups = {};
  for (const r of fillerRows) {
    const key = `${r['Razon']}|||${r['Horimetro']}`;
    if (!groups[key]) {
      groups[key] = { reason: r['Razon'], category: r['Horimetro'], totalHours: 0, count: 0 };
    }
    groups[key].totalHours += pf(r['Total de Horas de Paro']);
    groups[key].count += 1;
  }

  return Object.values(groups)
    .filter(g => g.totalHours > 0)
    .map(g => ({
      reason: g.reason || 'Sin especificar',
      category: g.category || 'N/A',
      total_hours: Math.round(g.totalHours * 10000) / 10000,
      occurrences: g.count,
      frequency_per_hour: Math.round((g.count / g.totalHours) * 100) / 100,
    }))
    .sort((a, b) => b.frequency_per_hour - a.frequency_per_hour)
    .slice(0, limit);
}

// --- Contexto histórico ---
function getHistAvg(fillerName) {
  const fillerAnnual = annualRows.filter(r => r['Llenadora'] === fillerName);
  if (fillerAnnual.length === 0) return null;

  // Agrupar por mes
  const monthlyTotals = {};
  for (const r of fillerAnnual) {
    const month = r['Months in Calendar DateTime'];
    if (!monthlyTotals[month]) monthlyTotals[month] = 0;
    monthlyTotals[month] += pf(r['Total de Horas de Paro']);
  }

  const months = Object.values(monthlyTotals);
  if (months.length === 0) return null;
  const avg = months.reduce((a, b) => a + b, 0) / months.length;
  return Math.round(avg * 100) / 100;
}

// --- Construir top fillers ---
const topFillers = fillersWithLoss.map(r => {
  const name = r['Machine Name'];
  return {
    name,
    plant: r['Plant'],
    loss_pct: Math.round(pf(r['% de Perdida']) * 10000) / 100,
    expected_cases: Math.round(pf(r['Cajas Esperadas']) * 100) / 100,
    actual_cases: Math.round(pf(r['Cajas Reales']) * 100) / 100,
    lost_cases: Math.round(pf(r['Cajas Perdidas contra esperadas']) * 100) / 100,
    performance: Math.round(pf(r['Desempeno']) * 10000) / 10000,
    total_downtime_hours: Math.round((downtimeByFiller[name] || 0) * 100) / 100,
    top_stoppages: getTopStoppages(name, 3),
    hist_avg_hours: getHistAvg(name),
  };
});

// --- Downtime totals por planta ---
const downtimeByPlant = {};
for (const r of weeklyRows) {
  const plant = r['Planta'];
  if (!downtimeByPlant[plant]) downtimeByPlant[plant] = 0;
  downtimeByPlant[plant] += pf(r['Total de Horas de Paro']);
}

// --- Plant summaries ---
const plantGroups = {};
for (const r of cajasRows) {
  const plant = r['Plant'];
  if (!plantGroups[plant]) {
    plantGroups[plant] = { fillers: new Set(), lossSum: 0, count: 0, lostCases: 0, worstPct: -Infinity, worstFiller: '' };
  }
  const pg = plantGroups[plant];
  pg.fillers.add(r['Machine Name']);
  pg.lossSum += pf(r['% de Perdida']);
  pg.count += 1;
  pg.lostCases += pf(r['Cajas Perdidas contra esperadas']);
  const pct = pf(r['% de Perdida']);
  if (pct > pg.worstPct) {
    pg.worstPct = pct;
    pg.worstFiller = r['Machine Name'];
  }
}

const plantSummaries = Object.entries(plantGroups)
  .map(([name, pg]) => ({
    name,
    filler_count: pg.fillers.size,
    avg_loss_pct: Math.round((pg.lossSum / pg.count) * 10000) / 100,
    total_lost_cases: Math.round(pg.lostCases * 100) / 100,
    total_downtime_hours: Math.round((downtimeByPlant[name] || 0) * 100) / 100,
    worst_filler: pg.worstFiller,
  }))
  .sort((a, b) => b.avg_loss_pct - a.avg_loss_pct);

// --- Output ---
return [{
  json: {
    period_week: periodWeek,
    total_fillers: totalFillers,
    overall_avg_loss_pct: Math.round(overallAvgLoss * 100) / 100,
    overall_total_lost_cases: Math.round(overallLostCases * 100) / 100,
    overall_total_expected_cases: Math.round(overallExpectedCases * 100) / 100,
    top_fillers: topFillers,
    plant_summaries: plantSummaries,
  }
}];
```

---

## Paso 4: Agente con Tool-Calling

El nodo **AI Agent** de n8n maneja el loop de tool-calling automáticamente. No necesitas implementar el loop manualmente.

### Configuración del AI Agent Node

```
Nodo: AI Agent
Tipo: Tools Agent
System Message: (pegar SYSTEM_PROMPT — ver abajo)
Prompt: {{ $json.analysisPrompt }}  (o hardcoded — ver abajo)
Max Iterations: 10
```

### Sub-nodo: OpenAI Chat Model

```
Modelo: gpt-4o-mini (o el que uses)
Temperature: 0.3

Credenciales:
  API Key: tu-api-key
  Base URL: http://tu-servidor:11434/v1  (si usas Ollama)
```

> **Tip:** Para usar Ollama u otro endpoint OpenAI-compatible, crea una credencial de tipo "OpenAI" y modifica el campo **Base URL**.

### Sub-nodos: Tools (4 tools)

Cada tool se implementa como un **Code Tool** sub-nodo del AI Agent. El Code Tool recibe el argumento del LLM y retorna el resultado.

#### Tool 1: `get_filler_ranking`

```
Nodo: Code Tool (sub-nodo del AI Agent)
Name: get_filler_ranking
Description: Obtiene el ranking de llenadoras ordenadas por porcentaje de
  perdida (de mayor a menor). Retorna nombre, planta, % de perdida,
  cajas esperadas/reales/perdidas, desempeno y horas de paro.
```

```javascript
// Code Tool: get_filler_ranking
// El report_data viene del nodo de preprocesamiento anterior
// Accedemos a él via $('Preprocessor').first().json

const report = $('Preprocessor').first().json;
const limit = $input.first().json.limit || report.top_fillers.length;

const ranking = report.top_fillers.slice(0, limit).map((f, i) => ({
  posicion: i + 1,
  llenadora: f.name,
  planta: f.plant,
  perdida_pct: f.loss_pct,
  cajas_esperadas: f.expected_cases,
  cajas_reales: f.actual_cases,
  cajas_perdidas: f.lost_cases,
  desempeno: f.performance,
  horas_de_paro: f.total_downtime_hours,
}));

return JSON.stringify(ranking);
```

#### Tool 2: `get_filler_details`

```
Name: get_filler_details
Description: Obtiene el detalle de una llenadora especifica: planta,
  % de perdida, cajas, desempeno, horas de paro, razones de paro
  rankeadas por frecuencia por hora, y contexto historico mensual.
Parameters:
  filler_name (string, required): Nombre exacto de la llenadora
```

```javascript
// Code Tool: get_filler_details
const report = $('Preprocessor').first().json;
const fillerName = $input.first().json.filler_name;

const filler = report.top_fillers.find(f => f.name === fillerName);
if (!filler) {
  return JSON.stringify({ error: `Llenadora no encontrada: ${fillerName}` });
}

const detail = {
  llenadora: filler.name,
  planta: filler.plant,
  perdida_pct: filler.loss_pct,
  cajas_esperadas: filler.expected_cases,
  cajas_reales: filler.actual_cases,
  cajas_perdidas: filler.lost_cases,
  desempeno: filler.performance,
  horas_de_paro: filler.total_downtime_hours,
  razones_de_paro: filler.top_stoppages.map(s => ({
    razon: s.reason,
    categoria: s.category,
    horas_totales: s.total_hours,
    ocurrencias: s.occurrences,
    frecuencia_por_hora: s.frequency_per_hour,
  })),
};

if (filler.hist_avg_hours != null) {
  detail.promedio_mensual_historico_horas_paro = filler.hist_avg_hours;
}

return JSON.stringify(detail);
```

#### Tool 3: `get_overall_summary`

```
Name: get_overall_summary
Description: Obtiene el resumen general: semana del reporte,
  total de llenadoras, % de perdida promedio, cajas perdidas y
  esperadas totales, y resumen por planta.
```

```javascript
// Code Tool: get_overall_summary
const report = $('Preprocessor').first().json;

const summary = {
  semana: report.period_week,
  total_llenadoras: report.total_fillers,
  perdida_pct_promedio_general: report.overall_avg_loss_pct,
  cajas_perdidas_totales: report.overall_total_lost_cases,
  cajas_esperadas_totales: report.overall_total_expected_cases,
  plantas: report.plant_summaries.map(p => ({
    planta: p.name,
    llenadoras: p.filler_count,
    perdida_pct_promedio: p.avg_loss_pct,
    cajas_perdidas: p.total_lost_cases,
    horas_de_paro: p.total_downtime_hours,
  })),
};

return JSON.stringify(summary);
```

#### Tool 4: `get_plant_ranking`

```
Name: get_plant_ranking
Description: Obtiene el ranking de plantas ordenadas por % de perdida
  promedio. Incluye cantidad de llenadoras, cajas perdidas totales,
  horas de paro totales, y la peor llenadora de cada planta.
```

```javascript
// Code Tool: get_plant_ranking
const report = $('Preprocessor').first().json;

const ranking = report.plant_summaries.map((p, i) => ({
  posicion: i + 1,
  planta: p.name,
  llenadoras: p.filler_count,
  perdida_pct_promedio: p.avg_loss_pct,
  cajas_perdidas_totales: p.total_lost_cases,
  horas_de_paro_totales: p.total_downtime_hours,
  peor_llenadora: p.worst_filler,
}));

return JSON.stringify(ranking);
```

### Prompts

#### System Message (para el AI Agent)

```
Eres una analista de produccion especializada en embotelladoras.
Tu objetivo es analizar datos de produccion para identificar las llenadoras
con mayor porcentaje de perdida y sus razones de paro principales.

Reglas:
- Comunicate siempre en espanol.
- Usa terminologia de produccion: "porcentaje de perdida", "cajas perdidas",
  "cajas esperadas", "desempeno", "razones de paro", "horas de paro",
  "frecuencia por hora de paro".
- Se precisa con los numeros: usa 2 decimales para porcentajes.
- Se concisa y directa en tu analisis.
- Los porcentajes de perdida en estos datos van tipicamente de 10% a 65%.
```

#### User Prompt (campo Prompt del AI Agent)

```
Analiza los datos de produccion de la semana siguiendo estos pasos:

1. Llama a get_filler_ranking para obtener el ranking de llenadoras por % de perdida.
2. Para cada llenadora del ranking, llama a get_filler_details para obtener
   sus razones de paro (rankeadas por frecuencia por hora), categoria de
   horimetro, y contexto historico cuando este disponible.
3. Llama a get_overall_summary para obtener el resumen general.
4. Llama a get_plant_ranking para obtener el ranking de plantas.

Con toda la informacion, genera un reporte con estas secciones:

## Resumen Ejecutivo
Parrafo breve: semana, llenadoras analizadas, % perdida promedio, cajas
esperadas vs reales, llenadoras mas criticas.

## Ranking de Llenadoras por Perdida
Tabla: posicion, nombre, planta, % perdida, cajas esperadas/reales/perdidas,
desempeno, horas de paro.

## Detalle de Razones de Paro
Por llenadora: razones con categoria (horimetro), horas, ocurrencias,
frecuencia por hora. Incluir contexto historico si disponible.

## Plantas con Mas Problemas
Ranking por % perdida promedio con cajas perdidas, horas de paro, peor llenadora.

## Recomendaciones
2-3 recomendaciones concretas basadas en los datos.

IMPORTANTE: Genera en texto plano, NO HTML.
```

---

## Paso 5: Generar HTML

Después del AI Agent, usar un nodo **HTTP Request** (o un segundo nodo OpenAI) para convertir el análisis a HTML.

### Opción: OpenAI Node directo

```
Nodo: OpenAI (o HTTP Request a endpoint compatible)
Modelo: mismo que el agente
Temperature: 0.3
System Message: (el system prompt de arriba)
User Message:
```

```
Convierte el siguiente analisis de produccion en un email HTML con estilos
inline. El HTML debe ser autocontenido y renderizarse correctamente en
cualquier cliente de correo.

Especificaciones:
- Encabezado: fondo #1a365d, texto blanco, padding 20px
- Cuerpo: fondo blanco, Arial/sans-serif, 14px
- Tablas: border-collapse, bordes #e2e8f0, padding 8px 12px
- Filas alternadas: fondo #f7fafc
- Severidad: >40% rojo (#fed7d7/#c53030), 20-40% amarillo (#fefcbf/#975a16),
  <20% verde (#c6f6d5/#276749)
- Sub-tablas de paros: 12px
- Footer: fondo #f7fafc, gris #718096

Responde UNICAMENTE con HTML. Sin markdown ni explicaciones.

Analisis:
{{ $json.output }}
```

### Opción: Fallback con Code Node (HTML hardcoded)

Si el LLM falla, un **IF Node** puede detectar output vacío y redirigir a un Code Node que genera el HTML con template:

```javascript
// Code Node: Fallback HTML
const report = $('Preprocessor').first().json;

function severityStyle(pct) {
  if (pct > 40) return 'background-color:#fed7d7;color:#c53030;font-weight:bold;';
  if (pct >= 20) return 'background-color:#fefcbf;color:#975a16;font-weight:bold;';
  return 'background-color:#c6f6d5;color:#276749;font-weight:bold;';
}

let fillerRows = '';
report.top_fillers.forEach((f, i) => {
  const bg = i % 2 === 0 ? '#f7fafc' : '#ffffff';
  const sev = severityStyle(f.loss_pct);

  let stoppageRows = '';
  (f.top_stoppages || []).forEach(s => {
    stoppageRows += `<tr style="font-size:12px;">
      <td style="padding:4px 8px;border:1px solid #e2e8f0;">${s.reason}</td>
      <td style="padding:4px 8px;border:1px solid #e2e8f0;text-align:center;">${s.category}</td>
      <td style="padding:4px 8px;border:1px solid #e2e8f0;text-align:right;">${s.total_hours.toFixed(2)} h</td>
      <td style="padding:4px 8px;border:1px solid #e2e8f0;text-align:center;">${s.occurrences}</td>
      <td style="padding:4px 8px;border:1px solid #e2e8f0;text-align:right;">${s.frequency_per_hour.toFixed(2)}</td>
    </tr>`;
  });

  const stoppageTable = stoppageRows ? `<table style="border-collapse:collapse;width:100%;margin-top:4px;">
    <tr style="background-color:#edf2f7;font-size:11px;">
      <th style="padding:4px 8px;border:1px solid #e2e8f0;text-align:left;">Razon</th>
      <th style="padding:4px 8px;border:1px solid #e2e8f0;">Cat.</th>
      <th style="padding:4px 8px;border:1px solid #e2e8f0;text-align:right;">Horas</th>
      <th style="padding:4px 8px;border:1px solid #e2e8f0;">Occ.</th>
      <th style="padding:4px 8px;border:1px solid #e2e8f0;text-align:right;">Freq/h</th>
    </tr>${stoppageRows}</table>` : '';

  fillerRows += `<tr style="background-color:${bg};">
    <td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:center;">${i + 1}</td>
    <td style="padding:8px 12px;border:1px solid #e2e8f0;">${f.name}</td>
    <td style="padding:8px 12px;border:1px solid #e2e8f0;">${f.plant}</td>
    <td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:center;${sev}">${f.loss_pct.toFixed(2)}%</td>
    <td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">${Math.round(f.lost_cases).toLocaleString()}</td>
    <td style="padding:8px 12px;border:1px solid #e2e8f0;text-align:right;">${f.total_downtime_hours.toFixed(1)} h</td>
    <td style="padding:8px 12px;border:1px solid #e2e8f0;">${stoppageTable}</td>
  </tr>`;
});

const today = new Date().toLocaleDateString('es-MX');

const html = `<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;font-family:Arial,sans-serif;font-size:14px;color:#2d3748;">
  <div style="background-color:#1a365d;color:#ffffff;padding:20px;text-align:center;">
    <h1 style="margin:0;font-size:22px;">Reporte Semanal de Llenadoras</h1>
    <p style="margin:5px 0 0;">Semana: ${report.period_week}</p>
  </div>
  <div style="padding:20px;">
    <h2 style="color:#1a365d;border-bottom:2px solid #e2e8f0;padding-bottom:8px;">Resumen</h2>
    <p>Llenadoras: ${report.total_fillers} | Perdida promedio: ${report.overall_avg_loss_pct.toFixed(2)}% | Cajas perdidas: ${Math.round(report.overall_total_lost_cases).toLocaleString()}</p>
    <h2 style="color:#1a365d;border-bottom:2px solid #e2e8f0;padding-bottom:8px;">Top Llenadoras</h2>
    <table style="border-collapse:collapse;width:100%;">
      <thead><tr style="background-color:#1a365d;color:#ffffff;">
        <th style="padding:8px 12px;border:1px solid #e2e8f0;">#</th>
        <th style="padding:8px 12px;border:1px solid #e2e8f0;">Llenadora</th>
        <th style="padding:8px 12px;border:1px solid #e2e8f0;">Planta</th>
        <th style="padding:8px 12px;border:1px solid #e2e8f0;">% Perdida</th>
        <th style="padding:8px 12px;border:1px solid #e2e8f0;">Cajas Perdidas</th>
        <th style="padding:8px 12px;border:1px solid #e2e8f0;">Horas Paro</th>
        <th style="padding:8px 12px;border:1px solid #e2e8f0;">Razones Paro</th>
      </tr></thead>
      <tbody>${fillerRows}</tbody>
    </table>
  </div>
  <div style="background-color:#f7fafc;padding:15px;text-align:center;color:#718096;font-size:12px;">
    <p>Reporte generado por Analyst Agent — ${today}</p>
  </div>
</body>
</html>`;

return [{ json: { html } }];
```

---

## Paso 6: Enviar Email

```
Nodo: Send Email
Credenciales: SMTP (configuradas previamente)
From: analyst@company.com
To: manager1@company.com, manager2@company.com
Subject: [Analyst] Reporte Semanal de Llenadoras - {{ $now.format('yyyy-MM-dd') }}
Email Format: HTML
HTML Body: {{ $json.html }}  (o {{ $json.output }} si viene del LLM)
```

---

## Configuración de Credenciales

### Google OAuth2 (recomendado sobre Service Account)

```
Tipo: Google OAuth2 API
Client ID: (de Google Cloud Console)
Client Secret: (de Google Cloud Console)
Scopes: https://www.googleapis.com/auth/drive.readonly
```

> **Nota:** Para n8n Cloud, OAuth2 es más sencillo. Para self-hosted con ejecución automatizada (sin interacción), Service Account funciona mejor.

### Google Service Account

```
Tipo: Google Service Account
Email: sophia@tu-proyecto.iam.gserviceaccount.com
Private Key: (contenido del campo private_key del JSON, sin comillas externas)
```

### OpenAI / LLM

```
Tipo: OpenAI API
API Key: tu-api-key

# Para Ollama o endpoints compatibles:
Base URL: http://localhost:11434/v1
```

### SMTP

```
Tipo: SMTP
Host: smtp.gmail.com
Port: 587
SSL/TLS: STARTTLS
User: tu-correo@gmail.com
Password: (App Password de 16 caracteres)
```

---

## Workflow Completo (JSON Exportable)

El workflow completo en n8n se compone de estos nodos conectados:

```
[Schedule Trigger]
  → [HTTP Request: Listar carpetas Drive]
  → [Code: Detectar carpeta más reciente]
  → [HTTP Request: Listar archivos en carpeta]
  → [Code: Extraer IDs de los 3 CSVs]
  → [Google Drive: Download] (procesa 3 items)
  → [Split by field: separar por fileName]
    → [Extract From File: CSV → JSON] (3 ramas)
  → [Merge: combinar los 3 datasets con tags]
  → [Code: Preprocesamiento (DuckDB o JS)]
  → [AI Agent + 4 Code Tools]
  → [IF: ¿output válido?]
    → Sí: [HTTP Request: LLM genera HTML]
    → No: [Code: Fallback HTML]
  → [Send Email: SMTP]
```

### Trigger

```
Nodo: Schedule Trigger
Rule: Every week on Monday at 11:50
```

---

## Diferencias Clave vs Pipeline Python

| Aspecto | Python (actual) | n8n |
|---|---|---|
| **Tool-calling loop** | Manual (`loop.py`, iteraciones) | Automático (AI Agent node) |
| **Preprocesamiento** | DuckDB nativo | DuckDB (self-hosted) o JS puro (cloud) |
| **Google Drive** | Service Account directo | OAuth2 o Service Account via nodo |
| **Descarga CSVs** | Código Python con `MediaIoBaseDownload` | Nodo Google Drive + Extract From File |
| **Fallback HTML** | `templates.py` (Python f-strings) | Code Node (JavaScript) |
| **Scheduling** | macOS launchd (plist) | Schedule Trigger (built-in) |
| **Error handling** | try/except con logging | Error workflow + IF nodes |
| **Secrets** | `.env` file | Credential store de n8n (encriptado) |
| **Deployment** | `uv run` en macOS | Docker container (self-hosted) o Cloud |
| **Monitoring** | Log files | Execution history de n8n (UI) |
| **Mantenimiento** | Editar código Python | Editar nodos en UI visual |

### Ventajas de n8n
- UI visual para debugging (ver cada paso del workflow)
- Ejecución histórica con replay
- Credential store encriptado
- Schedule trigger sin configurar launchd/cron
- El AI Agent maneja el tool-calling loop automáticamente
- Fácil agregar notificaciones de error (Slack, webhook, etc.)

### Desventajas de n8n
- DuckDB requiere self-hosted con Docker custom
- Code Nodes más limitados que Python scripts completos
- Debugging de JavaScript en Code Nodes menos cómodo que IDE local
- Dependencia de la plataforma n8n para ejecutar

---

## Troubleshooting

### "Error: Module 'duckdb' is not allowed"
Estás en n8n Cloud o no configuraste el allowlist. Solución: usar la Opción B (JavaScript puro) o configurar `N8N_RUNNERS_EXTERNAL_ALLOW=duckdb`.

### Google Drive: "File not found"
- Verifica que la carpeta esté compartida con la Service Account.
- Si usas Service Account creada después de abril 2025, solo funciona con Shared Drives.
- Prueba con OAuth2 en su lugar.

### AI Agent no llama a las tools
- Verifica que los Code Tool sub-nodos estén correctamente conectados al AI Agent.
- Verifica que las descripciones de las tools sean claras.
- Modelos pequeños (llama3.1:8b) pueden no seguir bien las instrucciones de tool-calling. Usa un modelo más capaz.

### El HTML del email se ve roto
- Verifica que el output del LLM sea HTML puro (sin bloques markdown).
- Usa el fallback HTML si el LLM genera formato inconsistente.
- Prueba con el Code Node de fallback para confirmar que los datos están bien.

### "Max iterations reached"
El agente llegó al límite de iteraciones sin terminar. Aumenta `Max Iterations` en el AI Agent node (default: 10, probar con 15).
