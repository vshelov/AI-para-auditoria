# SmartAudit AI — Asistente Conversacional para Auditorías de Software

SmartAudit AI es una aplicación web que implementa un **Asistente de Auditoría de Software con IA**, usando el **Método Estructurado de Auditoría de Sistemas** y los estándares internacionales **ISO 25040, ISO 12207 e ISO 14764**. Genera automáticamente planes de auditoría con las fases de Requerimiento de Evaluación y Diseño de Evaluación, apoyado en un motor **RAG (Retrieval-Augmented Generation)** sobre una base de conocimiento normativa local.

---

## 🏗️ Arquitectura del Sistema

```
┌─────────────────────────────────────────────────────────────────┐
│                     CLIENTE (Navegador Web)                      │
│  HTML5 + Tailwind CSS + JavaScript Vanilla                       │
│  · Interfaz conversacional responsiva                            │
│  · Accesibilidad WCAG (aria-live, aria-label, role)             │
│  · Persistencia local (localStorage) + sincronización MySQL     │
└───────────────────────────┬─────────────────────────────────────┘
                            │ HTTP / Streaming (SSE)
┌───────────────────────────▼─────────────────────────────────────┐
│                    BACKEND — FastAPI (Python)                     │
│  Endpoints:                                                      │
│  · GET  /              → Sirve la interfaz HTML                  │
│  · POST /api/v1/chat   → Endpoint principal de auditoría (stream)│
│  · GET  /api/v1/sessions → Recupera historial de sesiones        │
│  · POST /api/v1/projects → Registra proyecto de auditoría        │
│  · GET  /api/v1/projects → Lista proyectos registrados           │
└──────────┬──────────────────────────┬───────────────────────────┘
           │                          │
┌──────────▼──────────┐   ┌──────────▼──────────────────────────┐
│   ChromaDB (RAG)    │   │       MySQL — SmartAudit_AI DB       │
│  Base vectorial     │   │  Tablas:                             │
│  15 fragmentos ISO  │   │  · audit_messages (historial chat)   │
│  · ISO 25040 (7)    │   │  · audit_projects (proyectos)        │
│  · ISO 12207 (4)    │   └──────────────────────────────────────┘
│  · ISO 14764 (4)    │
└──────────┬──────────┘
           │ Contexto normativo enriquecido (top-5)
┌──────────▼──────────────────────────────────────────────────────┐
│            GROQ Cloud — Modelo llama-3.3-70b-versatile           │
│  · Genera planes de auditoría estructurados en 5 fases          │
│  · Requerimiento de Evaluación (ISO 25040 §5.3)                 │
│  · Diseño de la Evaluación (ISO 25040 §5.4)                     │
│  · Responde con streaming de texto                              │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📋 Fases del Proceso de Auditoría (Método Estructurado)

| # | Fase | Norma | Descripción |
|---|------|-------|-------------|
| 1 | **Planificación y Alcance** | ISO 12207 | Objetivos, partes interesadas, recursos, cronograma |
| 2 | **Requerimiento de Evaluación** | ISO 25040 §5.3 | Propósito, características de calidad, métricas, rigor |
| 3 | **Diseño de la Evaluación** | ISO 25040 §5.4 | Métricas seleccionadas, umbrales, procedimiento, herramientas |
| 4 | **Ejecución de la Evaluación** | ISO 25040 §5.5 / ISO 14764 | Medición, evidencias, hallazgos CONFORME / NO CONFORME |
| 5 | **Conclusión y Entregables** | ISO 25040 §5.6 | Informe final, riesgos priorizados, recomendaciones |

---

## 🔩 Stack Tecnológico

| Componente | Tecnología |
|-----------|-----------|
| **Lenguaje** | Python 3.10+ |
| **Framework API** | FastAPI + Uvicorn |
| **Servicio de IA** | Groq Cloud API (llama-3.3-70b-versatile) |
| **Motor RAG** | ChromaDB (base vectorial local) |
| **Base de Datos** | MySQL (mysql-connector-python) |
| **Procesamiento de Archivos** | PyPDF (PDFs) + python-docx (Word) |
| **Frontend** | HTML5 semántico + Tailwind CSS |
| **Accesibilidad** | WCAG — aria-live, aria-label, role |

---

## ⚙️ Guía de Instalación y Ejecución Local

### 1. Clonar el repositorio

```bash
git clone https://github.com/vshelov/AI-para-auditoria.git
cd AI-para-auditoria
```

### 2. Crear y activar entorno virtual

```bash
# Crear entorno virtual
python -m venv venv

# Activar en Windows
venv\Scripts\activate

# Activar en Linux/Mac
source venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install fastapi uvicorn chromadb openai mysql-connector-python pypdf python-docx python-multipart python-dotenv
```

### 4. Configurar variables de entorno

Crear un archivo `.env` en la raíz del proyecto con el siguiente contenido:

```env
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=tu_contraseña_mysql
GROQ_API_KEY=tu_clave_groq
```

> 💡 Obtén tu clave de Groq en: https://console.groq.com

### 5. Configurar MySQL

Crear la base de datos en MySQL (las tablas se crean automáticamente al iniciar):

```sql
CREATE DATABASE IF NOT EXISTS SmartAudit_AI CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 6. Ejecutar el servidor

```bash
set PYTHONUTF8=1
uvicorn main:app --reload
```

Abrir el navegador en: **http://localhost:8000**

---

## 🔌 Endpoints de la API

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/` | Interfaz web principal |
| `POST` | `/api/v1/chat` | Chat con auditoría IA (streaming) |
| `GET` | `/api/v1/sessions` | Lista todas las sesiones desde MySQL |
| `POST` | `/api/v1/projects` | Registra un nuevo proyecto de auditoría |
| `GET` | `/api/v1/projects` | Lista todos los proyectos registrados |

---

## 📁 Estructura del Proyecto

```
SmartAudit_AI/
├── main.py              # Backend FastAPI + RAG + lógica de IA
├── templates/
│   └── index.html       # Interfaz web responsiva
├── chroma_db/           # Base vectorial ChromaDB (auto-generada)
├── .env                 # Variables de entorno (no subir a Git)
├── .gitignore
└── README.md
```

---

## 🌐 Uso de Demostración RAG

La base de conocimiento RAG contiene **15 fragmentos normativos** que cubren:

- **ISO 25040** — Requerimiento de Evaluación, Diseño de Evaluación, Ejecución, Conclusión, Modelo de Calidad
- **ISO 12207** — Planificación, Verificación y Validación, Ciclo de Vida, Gestión de Configuración
- **ISO 14764** — Tipos de Mantenimiento, Análisis de Impacto, Proceso Formal, Deuda Técnica

El RAG recupera automáticamente los 5 fragmentos más relevantes para cada consulta del usuario antes de invocar al modelo de IA.

---

## ⚡ Automatización incluida

- **Creación automática de tablas MySQL** al iniciar el servidor
- **Upsert automático del RAG** con todos los fragmentos normativos en cada arranque
- **Streaming de respuestas** en tiempo real desde Groq Cloud
- **Persistencia de historial** en MySQL y localStorage