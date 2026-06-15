# SmartAudit AI — Asistente Conversacional para Auditorías de Software

SmartAudit AI es una aplicación web premium, minimalista y elegante diseñada para guiar de forma interactiva la planificación de auditorías de sistemas. Utilizando **Inteligencia Artificial** combinada con un motor **RAG (Retrieval-Augmented Generation)** y procesamiento de documentos no estructurados, el sistema genera planes estratégicos en español alineados estrictamente con el **Método Estructurado de Auditoría de Sistemas** y los estándares internacionales exigidos.

---

## Arquitectura del Sistema y Flujo RAG

El sistema está diseñado bajo una arquitectura desacoplada, responsiva y persistente:

1. **Interfaz de Chat (Capa de Presentación):** Interfaz web conversacional y accesible desarrollada con HTML5 semántico y Tailwind CSS. Cuenta con soporte de persistencia local (`localStorage`) para mantener el historial del chat tras recargar la página e indicadores visuales de archivos adjuntos.
2. **Backend (Capa de Lógica - API):** Construido sobre **FastAPI**, procesa las peticiones mediante formularios asíncronos (`FormData`) para unificar mensajes de texto y archivos binarios de manera eficiente.
3. **Motor RAG (Base de Datos Vectorial):** Utiliza **ChromaDB** de forma local para indexar y recuperar semánticamente fragmentos normativos estrictos antes de consultar a la IA, mitigando alucinaciones.
4. **Base de Datos Relacional:** **PostgreSQL** actúa como la persistencia del sistema, registrando históricamente cada interacción y consulta generada desde la interfaz de chat.

### Estándares Internacionales Inyectados en el RAG:
**ISO 12207:** Procesos del ciclo de vida del software (Gobierna las Fases de Auditoría).
**ISO 25040:** Evaluación de la calidad del software / SQuaRE (Gobierna los Requerimientos de Evaluación).
**ISO 14764:** Mantenimiento del software (Gobierna el Diseño de Evaluación y herramientas técnicas).

---

## Stack Tecnológico

**Lenguaje:** Python 3.10+
**Framework API:** FastAPI (Uvicorn)
**Base de Datos Relacional:** PostgreSQL (Psycopg2-binary)
**Base de Datos Vectorial (RAG):** ChromaDB
**Procesamiento de Archivos:** PyPDF (para PDFs) y Python-Docx (para archivos Word)
**Servicio de IA / Orquestación:** Cliente OpenAI integrado con la infraestructura de Groq Cloud (Modelo actualizado: `llama-3.3-70b-versatile`).
**Diseño Web:** HTML5 + Tailwind CSS (Cumplimiento de Estándares de Accesibilidad WCAG y Autoscroll suave).

---

## Guía de Instalación y Ejecución Local

Siga estos pasos para desplegar el proyecto en su entorno local de desarrollo:

### 1. Clonar el Repositorio y Entorno
```bash
git clone [https://github.com/akayordvn/SmartAudit_AI.git](https://github.com/akayordvn/SmartAudit_AI.git)
cd SmartAudit_AI

# Crear entorno virtual
python -m venv venv

#Activar en Windows 
venv\Scripts\activate





# Instalar Dependencias Actualizadas
pip install fastapi uvicorn chromadb openai psycopg2-binary pydantic pypdf python-docx python-multipart


#Configurar la Base de Datos (PostgreSQL)
CREATE TABLE audit_projects (
    id SERIAL PRIMARY KEY,
    software_name VARCHAR(100) NOT NULL,
    description TEXT,
    method_used VARCHAR(50) DEFAULT 'Metodología Estructurada de Auditoría de Sistemas',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

#Configurar Variables de Acceso
*asegurarse de actualizar las credenciales del sistema en main.py*

-PostgreSQL: Su contraseña de pgAdmin en la función get_db_connection().
-Groq API Key: Su llave actualizada gsk_... en el cliente de IA.

#Ejecutar el servidor
set PYTHONUTF8=1

(venv)uvicorn main:app --reload