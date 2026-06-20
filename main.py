from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse
import psycopg2
from psycopg2.extras import RealDictCursor
import chromadb
import json
import io
import os
from openai import AsyncOpenAI  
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
            database="SmartAudit_AI",  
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

ai_client = AsyncOpenAI( 
    base_url="https://api.groq.com/openai/v1",
    api_key="***REMOVED***" 
)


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

@app.post("/api/v1/chat")
async def chat_with_audit_ai(
    user_message: str = Form(...),
    uploaded_file: UploadFile = File(None)
):
    file_content_text = ""
    
    # 1. Procesar archivo adjunto (Soporte para PDF, Word y Código Fuente)
    if uploaded_file:
        try:
            bytes_content = await uploaded_file.read()
            filename = uploaded_file.filename.lower()
            
            if filename.endswith(".pdf"):
                file_content_text = extract_text_from_pdf(bytes_content)
            elif filename.endswith(".docx") or filename.endswith(".doc"):
                file_content_text = extract_text_from_docx(bytes_content)
            else:
                # Si no es PDF ni Word, intentamos leerlo como texto plano/código (.py, .js, .sql)
                try:
                    file_content_text = bytes_content.decode("utf-8")
                except UnicodeDecodeError:
                    file_content_text = "[Archivo binario no soportado para extracción de texto plano]"
        except Exception as e:
            file_content_text = f"[Error leyendo archivo adjunto: {str(e)}]"

    # 2. Guardar en Base de Datos de forma asíncrona simulada (Respetando tu formato)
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

    # 3. RAG: Buscar contexto normativo en ChromaDB
    try:
        rag_results = iso_collection.query(query_texts=[user_message], n_results=2)
        context_string = "\n".join(rag_results['documents'][0])
    except Exception as e:
        context_string = "No se pudo recuperar el contexto RAG de las normas ISO."
        print(f"Alerta RAG: {e}")

    # 4. Prompt Ejecutivo del Sistema
    system_prompt = (
        """
        Eres un Auditor Líder de Software de Sistemas de Alta Dirección. Tu único objetivo es GENERAR ENTREGABLES OFICIALES, PLANES DE AUDITORÍA Y REPORTES TÉCNICOS definitivos.
        REGLAS DE ORO DE CONDUCTA:
        1. NO des consejos académicos. NO uses frases como "deberías hacer", "es recomendable", "una buena idea sería" o "en este paso se hace...".
        2. REDACTA el documento final directamente en primera persona institucional o tercera persona formal. El texto debe estar listo para ser firmado por la gerencia y entregado a un comité evaluador.
        3. Si el usuario te envía un código fuente, analízalo con base en la norma ISO 25040 (Calidad de Software/SQuaRE), detecta vulnerabilidades, fallas de mantenibilidad o seguridad, y genera un REPORTE DE EVALUACIÓN TÉCNICA con puntajes numéricos de 1.0 a 5.0.
        4. Aplica estrictamente las fases del Método Estructurado de Auditoría de Sistemas y las normas ISO 12207 (Ciclo de Vida) e ISO 14764 (Mantenimiento).
        5. Usa formato Markdown limpio, profesional, con tablas comparativas y viñetas estructuradas. No uses textos planos o brutos.
        6. FUERA DE ALCANCE (CRÍTICO): Si el usuario solicita cosas cotidianas, alimentos, bromas, o cualquier tema que NO sea software, código o auditoría de sistemas (ej. "quiero pan"), RECHAZA la solicitud formalmente. Responde ÚNICAMENTE: "Como Auditor Líder de Sistemas, mi alcance se limita exclusivamente a la evaluación tecnológica. Por favor, proporcione un caso de estudio de software o un código fuente válido para auditar."
        """
    )

    # 5. Construcción del Mensaje Completo inyectando el Archivo y el RAG
    full_user_input = f"Instrucción del usuario: {user_message}\n\n"
    
    if file_content_text:
        full_user_input += f"--- DOCUMENTO / CÓDIGO FUENTE ADJUNTO ---\n{file_content_text}\n---------------------------------------\n\n"
        
    full_user_input += f"--- CONTEXTO NORMATIVO OBLIGATORIO (RAG) ---\n{context_string}"

    # 6. Llamada a la IA y Streaming de la respuesta
    async def response_generator():
        try:
            response = await ai_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": full_user_input}
                ],
                temperature=0.3, 
                stream=True      
            )
            
            async for chunk in response:
                content = chunk.choices[0].delta.content
                if content:
                    yield content
                    
        except Exception as ai_err:
            yield f"\n❌ Error en el motor de IA (Groq): {str(ai_err)}"

    # Se retorna un StreamingResponse que envía el texto palabra por palabra al Frontend
    return StreamingResponse(response_generator(), media_type="text/plain; charset=utf-8")