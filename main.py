from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
import psycopg2
from psycopg2.extras import RealDictCursor
import chromadb
import json
import io
import os
from openai import OpenAI
from pypdf import PdfReader
from docx import Document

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
chroma_client = chromadb.Client()
iso_collection = chroma_client.get_or_create_collection(name="iso_standards")

KNOWLEDGE_BASE = [
    {
        "id": "iso12207",
        "document": "ISO 12207: Marco de Procesos del Ciclo de Vida del Software. Rige la Fase de Planificación y Alcance Técnico, definiendo los límites del sistema, la gestión de configuración y verificación.",
        "meta": {"standard": "ISO 12207", "section": "Planificación"}
    },
    {
        "id": "iso25040",
        "document": "ISO 25040: Evaluación de la Calidad del Software (SQuaRE). Determina los Requerimientos de Evaluación midiendo características como adecuación funcional, eficiencia, seguridad y mantenibilidad.",
        "meta": {"standard": "ISO 25040", "section": "Requerimientos"}
    },
    {
        "id": "iso14764",
        "document": "ISO 14764: Mantenimiento del Software. Rige el Diseño de Evaluación, clasificando cambios en correctivos, adaptativos y preventivos, definiendo pruebas de regresión y análisis de deuda técnica.",
        "meta": {"standard": "ISO 14764", "section": "Diseño"}
    }
]

for item in KNOWLEDGE_BASE:
    iso_collection.upsert(documents=[item["document"]], metadatas=[item["meta"]], ids=[item["id"]])

# ==========================================
# 2. CONEXIÓN A POSTGRESQL (pgAdmin)
# ==========================================
def get_db_connection():
    try:
        return psycopg2.connect(
            host="localhost",
            database="postgres",
            user="postgres",
            password="yordan2026",
            cursor_factory=RealDictCursor
        )
    except Exception as e:
        print(f"Error conectando a PostgreSQL: {e}")
        return None

# ==========================================
# 3. CONFIGURACIÓN DEL SERVICIO DE IA (Groq)
# ==========================================
ai_client = OpenAI(
    base_url="https://api.groq.com/openai/v1",
    api_key="***REMOVED***" 
)

# ==========================================
# FUNCTIONS AUXILIARES: LECTURA DE ARCHIVOS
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

@app.post("/api/v1/chat")
async def chat_with_audit_ai(
    user_message: str = Form(...),
    uploaded_file: UploadFile = File(None)
):
    file_content_text = ""
    
    # 1. Procesar archivo adjunto si existe
    if uploaded_file:
        try:
            bytes_content = await uploaded_file.read()
            filename = uploaded_file.filename.lower()
            if filename.endswith(".pdf"):
                file_content_text = extract_text_from_pdf(bytes_content)
            elif filename.endswith(".docx") or filename.endswith(".doc"):
                file_content_text = extract_text_from_docx(bytes_content)
        except Exception as e:
            return {"status": "error", "response": f"⚠️ Error al leer el archivo adjunto: {str(e)}"}

    # 2. RAG: Buscar contexto normativo en ChromaDB
    try:
        rag_results = iso_collection.query(query_texts=[user_message], n_results=2)
        context_string = "\n".join(rag_results['documents'][0])
    except Exception as e:
        context_string = "No se pudo recuperar el contexto RAG de las normas ISO."
        print(f"Alerta RAG: {e}")

    # 3. Prompt del Sistema
    system_prompt = (
        "Actuas como un Auditor de Software Experto Senior y Consultor Tecnico. "
        "Tu objetivo es conversar en espanol de forma directa, ejecutiva y profesional. "
        "NUNCA uses frases de soporte como 'estoy funcionando correctamente' o 'listo para ayudarte en lo que necesites'. "
        "Si el usuario te saluda, responde brevemente con autoridad profesional y ofrece asistencia directa en la evaluacion del sistema.\n\n"
        "Contexto normativo recuperado por el RAG:\n"
        f"{context_string}\n\n"
        "REGLAS ESTRUCTURALES OBLIGATORIAS:\n"
        "1. No uses formato Markdown pesado. Si quieres resaltar un concepto importante o un titulo, escribe la palabra en MAYUSCULAS en lugar de usar asteriscos.\n"
        "2. Si te piden evaluar o planificar, entrega de manera nitida y ordenada con saltos de linea:\n"
        "   - FASES DE AUDITORIA (Planificacion ISO 12207, Ejecucion, Diseno de Pruebas e Informe).\n"
        "   - REQUERIMIENTO DE EVALUACION (Metricas de calidad bajo ISO 25040).\n"
        "   - DISENO DE EVALUACION (Estrategia, herramientas tecnicas como SonarQube o OWASP ZAP e indicadores bajo ISO 14764)."
    )

    full_user_input = user_message
    if file_content_text:
        full_user_input += f"\n\n[Información extraída del archivo adjunto]:\n{file_content_text}"

    # 4. Llamada al servicio de IA y persistencia
    try:
        chat_completion = ai_client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": full_user_input}
            ],
            model="llama-3.3-70b-versatile",  # <-- REEMPLAZA CON ESTE MODELO ACTUALIZADO
            temperature=0.4,
        )
        ai_response = chat_completion.choices[0].message.content.strip()
        
        # Intentar guardar en PostgreSQL (si falla, no bloquea la respuesta de la IA)
        try:
            conn = get_db_connection()
            if conn:
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO audit_projects (software_name, description) VALUES (%s, %s);",
                    ("Consulta Chat", user_message[:100])
                )
                conn.commit()
                cur.close()
                conn.close()
        except Exception as db_err:
            print(f"Error de base de datos (PostgreSQL): {db_err}")

        return {"status": "success", "response": ai_response}

    except Exception as ai_err:
        # Si la API Key de Groq expiró, no tiene saldo o falló la red, te lo dirá explícitamente en el chat
        return {"status": "error", "response": f"❌ Error en el motor de IA (Groq): {str(ai_err)}"}