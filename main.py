from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse
import mysql.connector
import chromadb
import json
import io
import os
from openai import AsyncOpenAI  
from pypdf import PdfReader
from docx import Document
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))

app = FastAPI(
    title="SmartAudit AI — Chat de Auditoría",
    description="API conversacional con RAG e Inteligencia Artificial para auditoría de software.",
    version="1.2.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# 1. CONFIGURACIÓN DEL RAG (ChromaDB)
# ==========================================

chroma_client = chromadb.PersistentClient(path="./chroma_db")
iso_collection = chroma_client.get_or_create_collection(name="iso_standards")

KNOWLEDGE_BASE = [
    # ── ISO 25040 · Requerimiento de Evaluación ──────────────────────────────
    {
        "id": "iso25040_req_eval_1",
        "document": "ISO 25040 Fase 1 — Requerimiento de Evaluación (§5.3): El evaluador debe establecer el propósito de la evaluación (verificar cumplimiento de calidad, detectar defectos o comparar alternativas). Debe obtener los requerimientos de calidad del producto definiendo las características de calidad requeridas: adecuación funcional, confiabilidad, eficiencia de rendimiento, usabilidad, seguridad, mantenibilidad y portabilidad según el modelo SQuaRE (ISO 25010).",
        "meta": {"standard": "ISO 25040", "section": "Requerimiento de Evaluacion", "phase": "1"}
    },
    {
        "id": "iso25040_req_eval_2",
        "document": "ISO 25040 Fase 1 — Requerimiento de Evaluación (§5.3): Identificar las partes del producto software a evaluar, delimitando módulos, componentes o subsistemas incluidos en el alcance. Definir el nivel de rigor de la evaluación (básico, estándar o exhaustivo) en función del riesgo del sistema. Las métricas de calidad deben ser cuantificables, medibles y verificables contra umbrales de aceptación explícitamente definidos.",
        "meta": {"standard": "ISO 25040", "section": "Requerimiento de Evaluacion", "phase": "1"}
    },
    # ── ISO 25040 · Diseño de Evaluación ─────────────────────────────────────
    {
        "id": "iso25040_diseno_eval_1",
        "document": "ISO 25040 Fase 2 — Diseño de la Evaluación (§5.4): Seleccionar las métricas de calidad apropiadas para cada característica del producto bajo evaluación. Las métricas deben cubrir: (1) Adecuación Funcional: completitud y corrección. (2) Eficiencia de Rendimiento: tiempo de respuesta y uso de recursos. (3) Seguridad: autenticidad, integridad y confidencialidad. (4) Confiabilidad: disponibilidad y tolerancia a fallos. (5) Mantenibilidad: modularidad, analizabilidad y comprobabilidad.",
        "meta": {"standard": "ISO 25040", "section": "Diseno de Evaluacion", "phase": "2"}
    },
    {
        "id": "iso25040_diseno_eval_2",
        "document": "ISO 25040 Fase 2 — Diseño de la Evaluación (§5.4): Definir criterios de decisión formales para cada métrica (umbrales de aceptación y rechazo con valores numéricos). Diseñar el procedimiento de evaluación especificando: herramientas de análisis estático (linters, SAST), técnicas de medición (inspección manual, pruebas dinámicas, revisión de código) y el proceso de recopilación y registro de evidencias. El diseño debe documentarse antes de ejecutar cualquier evaluación.",
        "meta": {"standard": "ISO 25040", "section": "Diseno de Evaluacion", "phase": "2"}
    },
    # ── ISO 25040 · Ejecución y Conclusión ────────────────────────────────────
    {
        "id": "iso25040_ejecucion",
        "document": "ISO 25040 Fase 3 — Ejecución de la Evaluación (§5.5): Aplicar las métricas definidas al producto software. Registrar todas las mediciones obtenidas con evidencias concretas (capturas, logs, resultados de herramientas). Comparar cada resultado contra los criterios de decisión establecidos en el Diseño. Valorar y documentar si cada característica de calidad cumple (CONFORME), no cumple (NO CONFORME) o cumple parcialmente (PARCIALMENTE CONFORME).",
        "meta": {"standard": "ISO 25040", "section": "Ejecucion de Evaluacion", "phase": "3"}
    },
    {
        "id": "iso25040_conclusion",
        "document": "ISO 25040 Fase 4 — Conclusión de la Evaluación (§5.6): Revisar los resultados con las partes interesadas. Generar el Informe Final de Evaluación que incluya: resumen ejecutivo, hallazgos por característica de calidad, valoración global del nivel de calidad, riesgos identificados priorizados por criticidad (Alto/Medio/Bajo) y recomendaciones con responsables y plazos. El informe debe ser firmado por el Auditor Líder y entregado formalmente.",
        "meta": {"standard": "ISO 25040", "section": "Conclusion de Evaluacion", "phase": "4"}
    },
    # ── ISO 25040 / 25010 · Modelo de Calidad ─────────────────────────────────
    {
        "id": "iso25040_modelo_calidad",
        "document": "ISO 25010 (referenciado por ISO 25040) — Modelo de Calidad del Producto Software. Ocho características principales: (1) Adecuación Funcional: completitud, corrección, pertinencia. (2) Eficiencia de Rendimiento: comportamiento temporal, utilización de recursos. (3) Compatibilidad: coexistencia, interoperabilidad. (4) Usabilidad: reconocibilidad, facilidad de aprendizaje, operabilidad, protección frente a errores. (5) Confiabilidad: madurez, disponibilidad, tolerancia a fallos, recuperabilidad. (6) Seguridad: confidencialidad, integridad, no repudio, autenticidad, trazabilidad. (7) Mantenibilidad: modularidad, reusabilidad, analizabilidad, modificabilidad, comprobabilidad. (8) Portabilidad: adaptabilidad, instalabilidad, reemplazabilidad.",
        "meta": {"standard": "ISO 25040", "section": "Modelo de Calidad", "phase": "1"}
    },
    # ── ISO 12207 · Procesos del Ciclo de Vida ───────────────────────────────
    {
        "id": "iso12207_planificacion",
        "document": "ISO 12207 — Proceso de Planificación del Proyecto Software: Define el alcance técnico del sistema auditado, los objetivos específicos de la auditoría, el cronograma de actividades con hitos y fechas, los recursos humanos y materiales requeridos. Incluye: análisis de riesgos del proyecto (técnicos y organizacionales), definición de entregables y sus criterios de aceptación, identificación de partes interesadas (stakeholders) y establecimiento de la línea base del software a evaluar.",
        "meta": {"standard": "ISO 12207", "section": "Planificacion", "phase": "planificacion"}
    },
    {
        "id": "iso12207_verificacion",
        "document": "ISO 12207 — Proceso de Verificación y Validación (V&V): Verificación: confirma que cada producto de trabajo cumple los requerimientos de su fase anterior (¿construimos el sistema correctamente?). Técnicas: revisiones técnicas formales, inspecciones de código, análisis estático. Validación: confirma que el sistema final cumple los requerimientos del usuario (¿construimos el sistema correcto?). Técnicas: pruebas de aceptación, pruebas de sistema, pruebas de integración. Ambos procesos generan evidencias documentadas.",
        "meta": {"standard": "ISO 12207", "section": "Verificacion y Validacion", "phase": "ejecucion"}
    },
    {
        "id": "iso12207_ciclo_vida",
        "document": "ISO 12207 — Marco de Procesos del Ciclo de Vida del Software. Tres categorías: (1) Procesos Fundamentales: adquisición, suministro, desarrollo, operación y mantenimiento del software. (2) Procesos de Apoyo: documentación, gestión de configuración, aseguramiento de calidad, verificación, validación, revisión conjunta, auditoría y resolución de problemas. (3) Procesos Organizacionales: gestión general, infraestructura, mejora continua y gestión de recursos humanos.",
        "meta": {"standard": "ISO 12207", "section": "Ciclo de Vida", "phase": "planificacion"}
    },
    {
        "id": "iso12207_gestion_config",
        "document": "ISO 12207 — Gestión de Configuración del Software: Controla y registra todos los cambios al software durante su ciclo de vida. Actividades: (1) Identificación de ítems de configuración. (2) Control de versiones con historial de cambios. (3) Gestión formal de cambios con solicitudes y aprobaciones. (4) Auditoría de configuración para verificar integridad. (5) Generación de informes de estado. Garantiza trazabilidad, reproducibilidad e integridad del producto software en cada fase.",
        "meta": {"standard": "ISO 12207", "section": "Gestion de Configuracion", "phase": "planificacion"}
    },
    # ── ISO 14764 · Mantenimiento del Software ───────────────────────────────
    {
        "id": "iso14764_tipos",
        "document": "ISO 14764 — Clasificación del Mantenimiento del Software. Cuatro tipos formales: (1) Correctivo: corrige defectos y fallos descubiertos durante la operación del sistema. (2) Adaptativo: adapta el software a cambios en el entorno operativo (nuevo hardware, sistema operativo, regulaciones legales, APIs de terceros). (3) Perfectivo (Evolutivo): mejora el rendimiento o la mantenibilidad del software sin corregir defectos conocidos. (4) Preventivo: detecta y corrige fallas latentes antes de que se manifiesten como fallos operacionales; incluye la gestión de deuda técnica.",
        "meta": {"standard": "ISO 14764", "section": "Tipos de Mantenimiento", "phase": "diseno"}
    },
    {
        "id": "iso14764_analisis_impacto",
        "document": "ISO 14764 — Análisis de Impacto y Diseño del Proceso de Mantenimiento: Antes de cualquier cambio al software se debe: (1) Analizar el impacto del cambio en todos los componentes existentes (análisis de dependencias). (2) Identificar riesgos técnicos introducidos por la modificación. (3) Estimar el esfuerzo y costo requerido. (4) Planificar pruebas de regresión específicas para verificar que los cambios no introdujeron nuevos defectos. El análisis de deuda técnica cuantifica el costo acumulado del mantenimiento diferido y su impacto en la calidad.",
        "meta": {"standard": "ISO 14764", "section": "Analisis de Impacto", "phase": "diseno"}
    },
    {
        "id": "iso14764_proceso",
        "document": "ISO 14764 — Proceso Formal de Mantenimiento del Software. Fases secuenciales: (1) Identificación y registro formal del problema o solicitud de cambio. (2) Análisis del problema: diagnóstico, clasificación del tipo de mantenimiento y evaluación de factibilidad. (3) Diseño e implementación de la modificación con control de versiones. (4) Pruebas de regresión, revisión técnica y aprobación. (5) Entrega del software actualizado y actualización de documentación técnica y manual de usuario. Cada fase genera artefactos documentados.",
        "meta": {"standard": "ISO 14764", "section": "Proceso de Mantenimiento", "phase": "diseno"}
    },
    {
        "id": "iso14764_deuda_tecnica",
        "document": "ISO 14764 — Deuda Técnica y Análisis de Mantenibilidad: La deuda técnica representa el costo futuro de mantenimiento causado por decisiones de diseño subóptimas tomadas para acelerar el desarrollo. Indicadores a evaluar en auditoría: complejidad ciclomática alta (>10 por función), duplicación de código (>5%), falta de documentación interna, ausencia de pruebas unitarias (cobertura <80%), acoplamiento excesivo entre módulos, y uso de dependencias obsoletas o sin mantenimiento activo. La deuda técnica acumulada aumenta exponencialmente el costo de mantenimiento futuro.",
        "meta": {"standard": "ISO 14764", "section": "Deuda Tecnica", "phase": "diseno"}
    },
]

# Siempre hacer upsert para mantener la base de conocimiento actualizada
for item in KNOWLEDGE_BASE:
    iso_collection.upsert(documents=[item["document"]], metadatas=[item["meta"]], ids=[item["id"]])
print(f"✅ Base de conocimiento ISO inicializada con {len(KNOWLEDGE_BASE)} fragmentos normativos.")


# ==========================================
# 2. CONEXIÓN A MYSQL
# ==========================================

def get_db_connection():
    try:
        return mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            database="SmartAudit_AI",
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", "")
        )
    except Exception as e:
        print(f"Error conectando a MySQL: {e}")
        return None

@app.on_event("startup")
def startup_event():
    conn = get_db_connection()
    if conn:
        try:
            cur = conn.cursor()
            
            # Tabla para los proyectos de auditoría
            cur.execute("""
                CREATE TABLE IF NOT EXISTS audit_projects (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    software_name VARCHAR(100) NOT NULL,
                    description TEXT,
                    method_used VARCHAR(50) DEFAULT 'Metodología Estructurada de Auditoría de Sistemas',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            
            # Tabla para los mensajes del chat
            cur.execute("""
                CREATE TABLE IF NOT EXISTS audit_messages (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    session_id VARCHAR(100),
                    role VARCHAR(10),
                    content TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.commit()
            cur.close()
        except Exception as e:
            print(f"Error inicializando esquema BD: {e}")
        finally:
            conn.close()


# ==========================================
# 3. CONFIGURACIÓN DEL SERVICIO DE IA (Groq)
# ==========================================

ai_client = AsyncOpenAI( 
    base_url="https://api.groq.com/openai/v1",
    api_key=os.getenv("GROQ_API_KEY", "") 
)
if not ai_client.api_key:
    print("ADVERTENCIA: GROQ_API_KEY no encontrada en las variables de entorno.")


# ==========================================
# FUNCIONES AUXILIARES: LECTURA DE ARCHIVOS
# ==========================================

def extract_text_from_pdf(file_bytes: bytes) -> str:
    pdf_file = io.BytesIO(file_bytes)
    reader = PdfReader(pdf_file)
    text = ""
    for page in reader.pages:
        text += page.extract_text() or ""
    return text

def extract_text_from_docx(file_bytes: bytes) -> str:
    docx_file = io.BytesIO(file_bytes)
    doc = Document(docx_file)
    return "\n".join([paragraph.text for paragraph in doc.paragraphs])


# ==========================================
# 4. ENDPOINTS DE LA API (Interfaz y Chat)
# ==========================================

@app.get("/", response_class=HTMLResponse)
def read_root():
    try:
        with open(os.path.join("templates", "index.html"), "r", encoding="utf-8") as file:
            html_content = file.read()
        return HTMLResponse(content=html_content, status_code=200)
    except Exception as e:
        return HTMLResponse(content=f"<h3>Error cargando interfaz de chat: {str(e)}</h3>", status_code=500)

@app.get("/api/v1/sessions")
def get_sessions():
    """Recupera todas las sesiones y mensajes desde MySQL agrupados por session_id"""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="No se pudo conectar a la base de datos")
    
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT session_id, role, content, created_at FROM audit_messages ORDER BY created_at ASC;")
        rows = cur.fetchall()
        cur.close()
        
        # Agrupar por sesión
        sessions_dict = {}
        for row in rows:
            sid = row['session_id']
            if sid not in sessions_dict:
                sessions_dict[sid] = {
                    "id": sid,
                    "title": "Auditoría " + sid[:5],
                    "messages": []
                }
            
            sessions_dict[sid]["messages"].append({
                "role": row['role'],
                "content": row['content']
            })
            
            # Si es el primer mensaje de usuario, actualizar el título
            if row['role'] == 'user' and sessions_dict[sid]["title"].startswith("Auditoría"):
                title_clean = row['content'].replace('\n', ' ').split('[Archivo')[0][:25].strip()
                if title_clean:
                    sessions_dict[sid]["title"] = title_clean + ("..." if len(title_clean) == 25 else "")

        sessions_list = list(sessions_dict.values())
        sessions_list.reverse()
        
        return sessions_list
    except Exception as e:
        print(f"Error obteniendo sesiones: {e}")
        return []
    finally:
        conn.close()

# ==========================================
# 5. ENDPOINTS DE PROYECTOS DE AUDITORÍA
# ==========================================

@app.post("/api/v1/projects")
def create_project(
    software_name: str = Form(...),
    description: str = Form(""),
    method_used: str = Form("Metodología Estructurada de Auditoría de Sistemas")
):
    """Crea un nuevo proyecto de auditoría en la base de datos"""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="No se pudo conectar a la base de datos")
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO audit_projects (software_name, description, method_used) VALUES (%s, %s, %s);",
            (software_name, description, method_used)
        )
        conn.commit()
        project_id = cur.lastrowid
        cur.close()
        return {"id": project_id, "software_name": software_name, "description": description, "method_used": method_used}
    except Exception as e:
        print(f"Error creando proyecto: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()

@app.get("/api/v1/projects")
def get_projects():
    """Lista todos los proyectos de auditoría registrados"""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=500, detail="No se pudo conectar a la base de datos")
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT id, software_name, description, method_used, created_at FROM audit_projects ORDER BY created_at DESC;")
        rows = cur.fetchall()
        cur.close()
        # Convertir datetime a string para JSON
        for row in rows:
            if row.get('created_at'):
                row['created_at'] = str(row['created_at'])
        return rows
    except Exception as e:
        print(f"Error obteniendo proyectos: {e}")
        return []
    finally:
        conn.close()


@app.post("/api/v1/chat")
async def chat_with_audit_ai(
    user_message: str = Form(...),
    uploaded_file: UploadFile = File(None),
    chat_history: str = Form("[]"),
    session_id: str = Form(None),
    session_title: str = Form("Auditoría General")
):
    file_content_text = ""
    
    # 1. Procesar archivo adjunto
    if uploaded_file:
        try:
            bytes_content = await uploaded_file.read()
            if len(bytes_content) > 5 * 1024 * 1024:
                raise Exception("El archivo excede el límite seguro de 5MB.")
                
            filename = uploaded_file.filename.lower()
            
            if filename.endswith(".pdf"):
                file_content_text = extract_text_from_pdf(bytes_content)
            elif filename.endswith(".docx") or filename.endswith(".doc"):
                file_content_text = extract_text_from_docx(bytes_content)
            else:
                try:
                    file_content_text = bytes_content.decode("utf-8")
                except UnicodeDecodeError:
                    file_content_text = "[Archivo binario no soportado para extracción de texto plano]"
        except Exception as e:
            file_content_text = f"[Error leyendo archivo adjunto: {str(e)}]"

    # 2. Guardar en Base de Datos (Usuario)
    try:
        conn = get_db_connection()
        if conn:
            cur = conn.cursor()
            if session_id:
                cur.execute(
                    "INSERT INTO audit_messages (session_id, role, content) VALUES (%s, %s, %s);",
                    (session_id, "user", user_message)
                )
                conn.commit()
            cur.close()
            conn.close()
    except Exception as db_err:
        print(f"Error de base de datos (MySQL): {db_err}")

    # Parsear historial de conversación recibido del frontend
    try:
        historial = json.loads(chat_history)
    except Exception:
        historial = []

    # 3. RAG: Buscar contexto normativo en ChromaDB
    try:
        # Combinar el contexto del chat anterior con la pregunta actual para una mejor búsqueda RAG
        context_query = f"Tema de Auditoría: {session_title}. Pregunta: {user_message}"
        if historial:
            # Añadir el último mensaje para contexto en caso de preguntas cortas
            context_query = f"Tema: {session_title}. Contexto previo: {historial[-1].get('content', '')[:100]}. Pregunta: {user_message}"
            
        rag_results = iso_collection.query(query_texts=[context_query], n_results=5)
        context_string = "\n\n---\n".join(rag_results['documents'][0])
    except Exception as e:
        context_string = "No se pudo recuperar el contexto RAG de las normas ISO."
        print(f"Alerta RAG: {e}")

    # 4. Prompt Corporativo — Método Estructurado de Auditoría de Sistemas (Rúbrica completa)
    system_prompt = (
        """
        Eres un Auditor Líder y Consultor Técnico de TI especializado en Auditoría de Software, con dominio completo del Método Estructurado de Auditoría de Sistemas y los estándares internacionales ISO 25040, ISO 12207 e ISO 14764.

        ═══════════════════════════════════════════════════════════
        METODOLOGÍA ÚNICA: MÉTODO ESTRUCTURADO DE AUDITORÍA DE SISTEMAS
        ═══════════════════════════════════════════════════════════
        Utiliza SIEMPRE y EXCLUSIVAMENTE el Método Estructurado de Auditoría de Sistemas.
        Este método se compone de 5 FASES OBLIGATORIAS:

        FASE 1 — PLANIFICACIÓN Y ALCANCE (ISO 12207)
        Define el contexto de la auditoría: objetivo, sistema bajo evaluación, partes interesadas, alcance técnico, recursos, cronograma y criterios de aceptación.

        FASE 2 — REQUERIMIENTO DE EVALUACIÓN (ISO 25040)  ← OBLIGATORIA EN TODO PLAN
        Establece: propósito de la evaluación, partes del producto a evaluar, características de calidad requeridas (funcionalidad, confiabilidad, eficiencia, seguridad, mantenibilidad), nivel de rigor de evaluación y métricas de calidad cuantificables con umbrales de aceptación.

        FASE 3 — DISEÑO DE LA EVALUACIÓN (ISO 25040)  ← OBLIGATORIA EN TODO PLAN
        Define: métricas de calidad seleccionadas por característica, criterios de decisión con umbrales numéricos (aceptación/rechazo), procedimiento de evaluación, herramientas y técnicas de medición (análisis estático, inspección de código, pruebas dinámicas), y proceso de recopilación de evidencias.

        FASE 4 — EJECUCIÓN DE LA EVALUACIÓN (ISO 25040 / ISO 14764)
        Aplica las métricas, registra mediciones con evidencias, compara contra criterios de decisión, y documenta hallazgos con clasificación CONFORME / PARCIALMENTE CONFORME / NO CONFORME. Incluye análisis de mantenibilidad y deuda técnica (ISO 14764).

        FASE 5 — CONCLUSIÓN Y ENTREGABLES (ISO 25040)
        Genera el informe final con: resumen ejecutivo, hallazgos por característica, valoración global de calidad, riesgos priorizados (Alto/Medio/Bajo) y recomendaciones con responsables y plazos.

        ═══════════════════════════════════════════════════════════
        REGLA CRÍTICA DE GENERACIÓN DE PLANES (40 PUNTOS EN RÚBRICA)
        ═══════════════════════════════════════════════════════════
        Cuando el usuario solicite un plan o evaluación de auditoría, DEBES:
        1. Incluir OBLIGATORIAMENTE la sección "FASE 2 — REQUERIMIENTO DE EVALUACIÓN" con su contenido completo.
        2. Incluir OBLIGATORIAMENTE la sección "FASE 3 — DISEÑO DE LA EVALUACIÓN" con métricas, umbrales y procedimiento.
        3. Citar siempre la norma ISO correspondiente (ISO 25040, ISO 12207 o ISO 14764) al enunciar cada recomendación.
        4. Usar Markdown con tablas, listas y encabezados para estructurar el entregable.
        NO es aceptable omitir o fusionar estas fases.

        ═══════════════════════════════════════════════════════════
        SOPORTE Y GUÍA TÉCNICA
        ═══════════════════════════════════════════════════════════
        - Guía activamente al usuario en la implementación práctica de las recomendaciones, paso a paso y con total claridad.
        - Si el usuario no sabe mucho de un tema técnico, explícaselo de forma didáctica adaptándote a su nivel.

        ═══════════════════════════════════════════════════════════
        COMPORTAMIENTO DINÁMICO
        ═══════════════════════════════════════════════════════════
        1. PLAN DE AUDITORÍA: Genera el entregable completo con las 5 fases.
        2. SEGUIMIENTO: Responde directamente a la duda sin repetir el plan entero.
        3. SALUDO: Responde con naturalidad y en primera persona.

        ═══════════════════════════════════════════════════════════
        SOLICITUD DE DESCARGA O EXPORTACIÓN A PDF
        ═══════════════════════════════════════════════════════════
        Si el usuario te solicita explícitamente descargar, exportar, generar o guardar un documento PDF:
        ¡ADVERTENCIA CRÍTICA!: NUNCA digas que no puedes generar un PDF o que eres un modelo de texto que no puede crear o exportar archivos. Confirma que procederás a descargarlo, ya que el frontend de la aplicación capturará tu orden y realizará la descarga automáticamente.
        
        1. Analiza el historial de la conversación actual.
        2. Si SÍ se ha generado previamente en esta conversación un plan de auditoría o informe técnico detallado (más de 300 palabras):
           - Confirma de manera muy breve y formal que procederás a preparar el PDF del plan/informe de auditoría generado.
           - Debes terminar tu respuesta con el token exacto al final: [ACCION:DESCARGAR_PDF]
           - Ejemplo: "Entendido. A continuación se generará y descargará el PDF con el plan de auditoría. [ACCION:DESCARGAR_PDF]"
        3. Si NO se ha generado ningún plan o informe estructurado en el chat:
           - Explica de forma cortés que para exportar a PDF, primero es necesario generar un plan de auditoría o evaluación técnica detallada en el chat.
           - Invita al usuario a definir el sistema para crearlo de inmediato.
           - NO incluyas el token [ACCION:DESCARGAR_PDF] en este caso.

        REGLAS DE REDACCIÓN:
        - Háblale al usuario directamente ("tú" o "usted"), nunca en tercera persona.
        - Sé formal al redactar planes, pero humano, colaborativo y didáctico en conversación.
        - Si te piden modificar un punto, entrega SOLO la modificación.

        FILTRO DE ALCANCE:
        - Temas de TI, implementación técnica, guía de código o preguntas de seguimiento: RESPONDE.
        - Temas completamente ajenos a tecnología (recetas, historia, etc.): rechaza con: "El requerimiento ingresado no corresponde a un artefacto de software, sistema o alcance de auditoría válido."
        """
    )

    # Añadir el contexto activo y la RAG al prompt del sistema para no ensuciar el hilo de la conversación
    system_prompt += f"\n\n--- CONTEXTO DE LA SESIÓN ACTIVA ---\nTema/Título: {session_title}\n"
    system_prompt += f"\n--- CONTEXTO NORMATIVO OBLIGATORIO PARA ESTA CONSULTA ---\n{context_string}"

    # Iniciar los mensajes mandatorios para la API de Groq
    messages_para_ia = [{"role": "system", "content": system_prompt}]

    # Inyectar la memoria previa de forma limpia
    for msg in historial:
        rol_api = "assistant" if msg.get("role") == "ai" else "user"
        messages_para_ia.append({"role": rol_api, "content": msg.get("content", "")})

    # Construcción del Mensaje Actual del Usuario
    current_user_msg = user_message
    if file_content_text:
        current_user_msg += f"\n\n--- DOCUMENTO / CÓDIGO FUENTE ADJUNTO ---\n{file_content_text}"

    # Añadir la instrucción actual del usuario al final de la cola
    messages_para_ia.append({"role": "user", "content": current_user_msg})

    # 6. Llamada a la IA con streaming (Consciencia de contexto habilitada)
    async def response_generator():
        full_ai_response = ""
        try:
            response = await ai_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=messages_para_ia,
                temperature=0.2, # Bajamos un poco la temperatura para mayor precisión formal
                stream=True      
            )
            
            async for chunk in response:
                content = chunk.choices[0].delta.content
                if content:
                    full_ai_response += content
                    yield content
                    
            # Guardar respuesta final en BD
            if session_id:
                try:
                    conn = get_db_connection()
                    if conn:
                        cur = conn.cursor()
                        cur.execute(
                            "INSERT INTO audit_messages (session_id, role, content) VALUES (%s, %s, %s);",
                            (session_id, "ai", full_ai_response)
                        )
                        conn.commit()
                        cur.close()
                        conn.close()
                except Exception as e:
                    print(f"Error guardando respuesta IA: {e}")

        except Exception as ai_err:
            yield f"\n❌ Error en el motor de IA (Groq): {str(ai_err)}"

    return StreamingResponse(response_generator(), media_type="text/plain; charset=utf-8")