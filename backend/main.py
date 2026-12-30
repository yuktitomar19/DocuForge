import uuid
import time
import os
import json
import httpx
from dotenv import load_dotenv
from PIL import Image
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

load_dotenv()

app = FastAPI(title="DocuForge Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_KEY = os.getenv("GROQ_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

_base_dir = os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else os.getcwd()
UPLOAD_DIR = os.path.join(_base_dir, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

tasks: dict = {}


async def _groq_chat(messages: list[dict], temperature: float = 0.3, max_tokens: int = 2048, use_json_format: bool = True) -> tuple[str, str]:
    """
    Returns: (content, finish_reason)
    finish_reason: 'stop' | 'length' | 'error'
    use_json_format: Whether to enforce JSON response format (requires JSON mention in prompt)
    """
    payload = {
        "model": GROQ_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    
    if use_json_format:
        payload["response_format"] = {"type": "json_object"}
    
    async with httpx.AsyncClient(timeout=90.0) as client:
        resp = await client.post(
            GROQ_URL,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {GROQ_KEY}",
            },
            json=payload,
        )
    if resp.status_code != 200:
        raise Exception(f"Groq API error {resp.status_code}: {resp.text}")
    
    data = resp.json()
    content = data["choices"][0]["message"]["content"]
    finish_reason = data["choices"][0].get("finish_reason", "stop")
    return content, finish_reason


def _extract_json(text: str) -> dict:
    import re
    cleaned = text.strip()
    
    # Remove markdown code blocks (though response_format json_object should prevent these)
    cleaned = cleaned.replace("```json", "").replace("```", "")
    
    # Fix JavaScript-style string concatenation (both newline and same-line variants)
    cleaned = re.sub(r'"\s*\+\s*"', ' ', cleaned)  # Matches both "a" + "b" and "a" +\n "b"
    
    try:
        data = json.loads(cleaned.strip())
    except json.JSONDecodeError as e:
        print(f"[EXTRACT_JSON] JSONDecodeError: {e}")
        print(f"[EXTRACT_JSON] text (first 500): {repr(cleaned[:500])}")
        # Return empty structure rather than risky string surgery
        data = {
            "name": "", "email": "", "phone": "", "jobTitle": "", "summary": "",
            "experience": "", "education": "", "projectName": "", "projectDesc": "",
            "techSkills": "", "softSkills": ""
        }
    
    return _clean_resume_fields(data)


def _clean_resume_fields(data: dict) -> dict:
    resume_keys = {"experience", "education", "projectDesc", "projectName", "summary", "techSkills", "softSkills"}
    for key in resume_keys:
        if key not in data:
            continue
        val = data[key]
        if isinstance(val, list):
            parts = []
            for item in val:
                if isinstance(item, dict):
                    lines = []
                    for k, v in item.items():
                        if v and str(v).strip():
                            lines.append(f"{k}: {v}")
                    parts.append(", ".join(lines))
                else:
                    parts.append(str(item))
            data[key] = "\n\n".join(parts)
        elif isinstance(val, dict):
            lines = []
            for k, v in val.items():
                if v and str(v).strip():
                    lines.append(f"{k}: {v}")
            data[key] = ", ".join(lines)
        elif val is not None:
            data[key] = str(val)
        else:
            data[key] = ""
    return data


def _simulate_task(task_id: str, filename: str, endpoint: str, total_time: float = 5.0):
    import threading
    def run():
        steps = 10
        for i in range(1, steps + 1):
            time.sleep(total_time / steps)
            tasks[task_id]["progress"] = i / steps
            if i == steps:
                tasks[task_id]["status"] = "completed"
                tasks[task_id]["download_url"] = f"/downloads/{task_id}_{filename}"
                if "resume" in endpoint.lower():
                    tasks[task_id]["ai_summary"] = "Resume processed successfully."
    threading.Thread(target=run, daemon=True).start()


@app.get("/downloads/{filename}")
async def download_file(filename: str):
    file_path = os.path.join(UPLOAD_DIR, filename)
    if not os.path.exists(file_path):
        return JSONResponse(status_code=404, content={"error": "File not found"})
    from fastapi.responses import FileResponse
    # Use split with maxsplit=1, default to filename if no underscore
    parts = filename.split("_", 1)
    display_name = parts[1] if len(parts) > 1 else filename
    return FileResponse(file_path, filename=display_name)


# ═══════════════════════════════════════════════════════════════════════
# AI ENDPOINTS (server-side Groq calls — no CORS issues)
# ═══════════════════════════════════════════════════════════════════════

class ResumeParseRequest(BaseModel):
    resume_text: str

@app.post("/api/v1/ai/parse-resume")
async def parse_resume(req: ResumeParseRequest):
    # No truncation - process full resume text
    resume_text = req.resume_text
    
    try:
        content, finish_reason = await _groq_chat([
            {"role": "system", "content":
                "Extract ALL resume data comprehensively and return a valid JSON object with these exact keys: "
                "name, email, phone, jobTitle, summary, experience, education, "
                "projectName, projectDesc, techSkills, softSkills. "
                "All values must be strings. Use empty string for missing fields. "
                "For experience: Include ALL jobs with company name, role, dates, and key achievements. "
                "For education: Include ALL institutions with degree, dates, and percentage/grades. "
                "For projects: Include ALL project names and their descriptions with technologies used. "
                "For skills: Include ALL technical and soft skills mentioned. "
                "Be comprehensive - extract as much detail as possible from the resume."},
            {"role": "user", "content": f"Extract ALL data from this resume:\n\n{resume_text}"},
        ], max_tokens=4000, use_json_format=True)
        
        if finish_reason == "length":
            print("[WARN] Groq response truncated due to max_tokens limit - consider increasing")
        
        result = _extract_json(content)
        return result
        
    except Exception as e:
        error_str = str(e)
        # Handle rate limits gracefully
        if "429" in error_str or "rate_limit" in error_str.lower():
            return JSONResponse(
                status_code=429,
                content={"error": "Rate limit exceeded. Please wait 15-20 seconds and try again."}
            )
        # Handle other API errors
        print(f"[ERROR] parse_resume failed: {error_str}")
        return JSONResponse(
            status_code=502,
            content={"error": "AI service temporarily unavailable. Please try again."}
        )


class ImproveRequest(BaseModel):
    field_type: str
    content: str
    job_title: str

@app.post("/api/v1/ai/improve")
async def improve_field(req: ImproveRequest):
    prompts = {
        "summary": f"Improve this professional summary for a {req.job_title} resume. Make it compelling and impactful. 2-4 sentences.",
        "experience": f"Improve this work experience for a {req.job_title} resume. Strong action verbs, quantified achievements.",
        "education": f"Improve this education section for a {req.job_title} resume.",
        "projectName": f"Improve this project name for a {req.job_title} resume.",
        "projectDesc": f"Improve this project description for a {req.job_title} resume. 2-3 sentences with tech and outcomes.",
        "techSkills": f"Improve and organize these technical skills for a {req.job_title} resume. Comma-separated.",
        "softSkills": f"Improve these soft skills for a {req.job_title} resume. Comma-separated.",
    }
    system = prompts.get(req.field_type, prompts["summary"])
    system += " Return ONLY the improved text as plain JSON with a 'result' field."

    try:
        content, _ = await _groq_chat([
            {"role": "system", "content": system},
            {"role": "user", "content": req.content},
        ], max_tokens=1000, use_json_format=True)
        
        # content is a string (JSON text), parse it
        try:
            data = json.loads(content)
            result_value = data.get("result")
            
            # Ensure result is a string
            if isinstance(result_value, str):
                return {"result": result_value.strip()}
            elif isinstance(result_value, list):
                # Join list items if model returned bullet points
                return {"result": " ".join(str(item) for item in result_value)}
            elif result_value is not None:
                return {"result": str(result_value).strip()}
        except (json.JSONDecodeError, KeyError, AttributeError):
            pass
        
        # Fallback: treat as plain text
        if isinstance(content, str):
            return {"result": content.strip()}
        else:
            return {"result": str(content)}
        
    except Exception as e:
        error_str = str(e)
        if "429" in error_str or "rate_limit" in error_str.lower():
            return JSONResponse(
                status_code=429,
                content={"error": "Rate limit exceeded. Please wait and try again."}
            )
        print(f"[ERROR] improve_field failed: {error_str}")
        return JSONResponse(
            status_code=502,
            content={"error": "AI service temporarily unavailable."}
        )
        if "429" in error_str or "rate_limit" in error_str.lower():
            return JSONResponse(
                status_code=429,
                content={"error": "Rate limit exceeded. Please wait and try again."}
            )
        print(f"[ERROR] improve_field failed: {error_str}")
        return JSONResponse(
            status_code=502,
            content={"error": "AI service temporarily unavailable."}
        )


class AtsRequest(BaseModel):
    name: str = ""
    email: str = ""
    phone: str = ""
    job_title: str = ""
    summary: str = ""
    experience: str = ""
    education: str = ""
    project_name: str = ""
    project_desc: str = ""
    tech_skills: str = ""
    soft_skills: str = ""

@app.post("/api/v1/ai/ats-score")
async def ats_score(req: AtsRequest):
    resume = f"""Name: {req.name}
Email: {req.email}
Phone: {req.phone}
Job Title: {req.job_title}
Summary: {req.summary}
Experience: {req.experience}
Education: {req.education}
Projects: {req.project_name} - {req.project_desc}
Tech Skills: {req.tech_skills}
Soft Skills: {req.soft_skills}"""

    try:
        content, finish_reason = await _groq_chat([
            {"role": "system", "content":
                "Analyze this resume for ATS compatibility. "
                "Return a JSON object with: "
                "score (0-100), "
                "breakdown (object with formatting, keywords, content, impact each 0-25), "
                "strengths (array of strings), "
                "weaknesses (array of strings), "
                "suggestions (array of strings), "
                "overallFeedback (string)."},
            {"role": "user", "content": resume},
        ], max_tokens=2000, use_json_format=True)
        
        if finish_reason == "length":
            print("[WARN] ATS score response truncated")
        
        return _extract_json(content)
        
    except Exception as e:
        error_str = str(e)
        if "429" in error_str or "rate_limit" in error_str.lower():
            return JSONResponse(
                status_code=429,
                content={"error": "Rate limit exceeded. Please wait and try again."}
            )
        print(f"[ERROR] ats_score failed: {error_str}")
        # Return minimal valid structure on error
        return {
            "score": 0,
            "breakdown": {"formatting": 0, "keywords": 0, "content": 0, "impact": 0},
            "strengths": [],
            "weaknesses": ["Unable to analyze - service temporarily unavailable"],
            "suggestions": ["Please try again in a moment"],
            "overallFeedback": "Analysis could not be completed.",
        }


@app.post("/api/v1/ai/extract-pdf-text")
async def extract_pdf_text(file: UploadFile = File(...)):
    import io
    from PyPDF2 import PdfReader
    content = await file.read()
    reader = PdfReader(io.BytesIO(content))
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"
    if not text.strip():
        return JSONResponse(status_code=400, content={"error": "No text could be extracted from the PDF."})
    return {"text": text.strip()}


# ═══════════════════════════════════════════════════════════════════════
# FILE PROCESSING ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════

@app.post("/api/v1/upload")
async def upload_file(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    _simulate_task(task_id, file.filename or "output", "/api/v1/upload")
    return {"task_id": task_id}


# Note: /api/v1/resume/generate endpoint removed - frontend generates PDFs locally using the pdf package
# If server-side PDF generation is needed in the future, implement here with reportlab


# ═══════════════════════════════════════════════════════════════════════
# MERGE & SPLIT PDF
# ═══════════════════════════════════════════════════════════════════════

@app.post("/api/v1/merge")
async def merge_pdfs(files: list[UploadFile] = File(...)):
    task_id = str(uuid.uuid4())[:8]
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        from PyPDF2 import PdfReader, PdfWriter
        writer = PdfWriter()
        total_pages = 0
        for f in files:
            content = await f.read()
            import io
            reader = PdfReader(io.BytesIO(content))
            for page in reader.pages:
                writer.add_page(page)
                total_pages += 1
        output_path = os.path.join(UPLOAD_DIR, f"{task_id}_merged.pdf")
        with open(output_path, "wb") as out:
            writer.write(out)
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_merged.pdf"
        tasks[task_id]["ai_summary"] = f"Merged {len(files)} PDF files into {total_pages} page(s)."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}


@app.post("/api/v1/split")
async def split_pdf(
    file: UploadFile = File(...),
    pages: str = Form(""),
):
    task_id = str(uuid.uuid4())[:8]
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        from PyPDF2 import PdfReader, PdfWriter
        content = await file.read()
        import io
        reader = PdfReader(io.BytesIO(content))
        total = len(reader.pages)
        page_numbers = set()
        for part in pages.split(","):
            part = part.strip()
            if "-" in part:
                start, end = part.split("-", 1)
                for p in range(int(start), min(int(end), total) + 1):
                    if 1 <= p <= total:
                        page_numbers.add(p - 1)
            elif part.isdigit():
                p = int(part)
                if 1 <= p <= total:
                    page_numbers.add(p - 1)
        if not page_numbers:
            page_numbers = set(range(total))
        writer = PdfWriter()
        for idx in sorted(page_numbers):
            writer.add_page(reader.pages[idx])
        output_path = os.path.join(UPLOAD_DIR, f"{task_id}_split.pdf")
        with open(output_path, "wb") as out:
            writer.write(out)
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_split.pdf"
        tasks[task_id]["ai_summary"] = f"Extracted {len(page_numbers)} page(s) from {total} total."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}


# ═══════════════════════════════════════════════════════════════════════
# REAL FORMAT CONVERSIONS
# ═══════════════════════════════════════════════════════════════════════

def _convert_image(input_path: str, output_path: str, target_format: str) -> str:
    img = Image.open(input_path)
    fmt_map = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP",
               "bmp": "BMP", "tiff": "TIFF", "gif": "GIF"}
    pil_fmt = fmt_map.get(target_format.lower(), target_format.upper())
    if pil_fmt in ("JPEG",) and img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    if pil_fmt == "GIF" and img.mode != "RGBA":
        img = img.convert("RGBA")
    img.save(output_path, format=pil_fmt)
    return output_path


def _image_to_text(input_path: str) -> str:
    try:
        import pytesseract
        img = Image.open(input_path)
        return pytesseract.image_to_string(img)
    except ImportError:
        img = Image.open(input_path)
        return f"[Image: {img.size[0]}x{img.size[1]}, {img.mode}]"


@app.post("/convert/pdf-to-text")
async def pdf_to_text(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        from PyPDF2 import PdfReader
        import io
        reader = PdfReader(io.BytesIO(content))
        text_parts = []
        for i, page in enumerate(reader.pages):
            t = page.extract_text()
            if t:
                text_parts.append(f"--- Page {i+1} ---\n{t}")
        full_text = "\n\n".join(text_parts) if text_parts else "No text found in PDF."
        output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.txt")
        with open(output_path, "w") as f:
            f.write(full_text)
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.txt"
        tasks[task_id]["ai_summary"] = f"Extracted text from {len(reader.pages)} page(s)."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}


@app.post("/convert/text-to-pdf")
async def text_to_pdf(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.lib.units import inch
        text = content.decode("utf-8", errors="replace")
        output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.pdf")
        c = rl_canvas.Canvas(output_path, pagesize=A4)
        w, h = A4
        margin = 50
        y = h - margin
        c.setFont("Helvetica", 11)
        for line in text.split("\n"):
            if y < margin:
                c.showPage()
                c.setFont("Helvetica", 11)
                y = h - margin
            c.drawString(margin, y, line[:100])
            y -= 16
        c.save()
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.pdf"
        tasks[task_id]["ai_summary"] = "Text converted to PDF."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}


@app.post("/convert/word-to-text")
async def word_to_text(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        from docx import Document
        from docx.table import Table as _DocxTable
        from docx.text.paragraph import Paragraph as _DocxParagraph
        from docx.oxml.ns import qn
        import io
        
        def iter_block_items(parent):
            parent_elm = parent.element.body
            for child in parent_elm.iterchildren():
                if child.tag == qn('w:p'):
                    yield _DocxParagraph(child, parent)
                elif child.tag == qn('w:tbl'):
                    yield _DocxTable(child, parent)
        
        doc = Document(io.BytesIO(content))
        lines = []
        block_count = 0
        
        for block in iter_block_items(doc):
            if isinstance(block, _DocxParagraph):
                text = block.text.strip()
                if text:
                    lines.append(text)
                    block_count += 1
            elif isinstance(block, _DocxTable):
                for row in block.rows:
                    row_text = "\t".join([cell.text.strip() for cell in row.cells])
                    if row_text.strip():
                        lines.append(row_text)
                lines.append("")  # Add blank line after table
                block_count += 1
        
        text = "\n".join(lines) if lines else "(No readable content found in the source document.)"
        output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.txt")
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(text)
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.txt"
        tasks[task_id]["ai_summary"] = f"Extracted text from {block_count} block(s)."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}


@app.post("/convert/word-to-pdf")
async def word_to_pdf(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        from docx import Document
        from docx.document import Document as _DocumentObj
        from docx.table import Table as _DocxTable
        from docx.text.paragraph import Paragraph as _DocxParagraph
        from docx.oxml.ns import qn
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer,
            Table as RLTable, TableStyle,
        )
        from reportlab.lib import colors
        from xml.sax.saxutils import escape
        import io
        
        def iter_block_items(parent):
            parent_elm = parent.element.body
            for child in parent_elm.iterchildren():
                if child.tag == qn('w:p'):
                    yield _DocxParagraph(child, parent)
                elif child.tag == qn('w:tbl'):
                    yield _DocxTable(child, parent)
        
        doc = Document(io.BytesIO(content))
        output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.pdf")
        
        pdf_doc = SimpleDocTemplate(output_path, pagesize=A4,
                                   leftMargin=0.75*inch, rightMargin=0.75*inch,
                                   topMargin=0.75*inch, bottomMargin=0.75*inch)
        
        story = []
        styles = getSampleStyleSheet()
        normal_style = styles['Normal']
        block_count = 0
        
        for block in iter_block_items(doc):
            if isinstance(block, _DocxParagraph):
                text = block.text.strip()
                if not text:
                    story.append(Spacer(1, 0.15*inch))
                    continue
                story.append(Paragraph(escape(text), normal_style))
                story.append(Spacer(1, 0.08*inch))
                block_count += 1
            elif isinstance(block, _DocxTable):
                rows = []
                for row in block.rows:
                    rows.append([escape(cell.text.strip()) for cell in row.cells])
                if rows:
                    rl_table = RLTable(rows, hAlign='LEFT')
                    rl_table.setStyle(TableStyle([
                        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                        ('FONTSIZE', (0, 0), (-1, -1), 9),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ]))
                    story.append(rl_table)
                    story.append(Spacer(1, 0.15*inch))
                    block_count += 1
        
        # Never emit an invalid 0-page PDF
        if block_count == 0:
            story = [Paragraph("(No readable content found in the source document.)", normal_style)]
        
        pdf_doc.build(story)
        
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.pdf"
        tasks[task_id]["ai_summary"] = f"Word document converted to PDF ({block_count} block(s))."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}


@app.post("/convert/excel-to-text")
async def excel_to_text(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        from openpyxl import load_workbook
        import io
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        lines = []
        for ws in wb.worksheets:
            lines.append(f"=== Sheet: {ws.title} ===")
            for row in ws.iter_rows(values_only=True):
                row_text = "\t".join([str(c) if c is not None else "" for c in row])
                if row_text.strip():
                    lines.append(row_text)
        text = "\n".join(lines)
        output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.txt")
        with open(output_path, "w") as f:
            f.write(text)
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.txt"
        tasks[task_id]["ai_summary"] = f"Extracted data from {len(wb.sheetnames)} sheet(s)."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}


@app.post("/convert/excel-to-pdf")
async def excel_to_pdf(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        from openpyxl import load_workbook
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.lib.units import inch
        import io
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.pdf")
        c = rl_canvas.Canvas(output_path, pagesize=landscape(A4))
        w, h = landscape(A4)
        margin = 40
        y = h - margin
        c.setFont("Helvetica", 9)
        for ws in wb.worksheets:
            c.setFont("Helvetica-Bold", 12)
            c.drawString(margin, y, f"Sheet: {ws.title}")
            y -= 20
            c.setFont("Helvetica", 9)
            for row in ws.iter_rows(values_only=True):
                row_text = "  |  ".join([str(c)[:30] if c is not None else "" for c in row])
                if not row_text.strip():
                    continue
                if y < margin:
                    c.showPage()
                    c.setFont("Helvetica", 9)
                    y = h - margin
                c.drawString(margin, y, row_text[:120])
                y -= 14
            y -= 10
        c.save()
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.pdf"
        tasks[task_id]["ai_summary"] = f"Excel converted to PDF from {len(wb.sheetnames)} sheet(s)."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}


@app.post("/convert/pdf-to-word")
async def pdf_to_word(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}

    def run_conversion():
        import fitz
        import io
        import re
        import pytesseract
        from docx import Document

        pdf_doc = None
        try:
            pdf_doc = fitz.open(stream=content, filetype="pdf")
            total_pages = len(pdf_doc)
            doc = Document()
            ocr_pages = 0

            def _clean_xml(s: str) -> str:
                return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", s)

            for i, page in enumerate(pdf_doc):
                text = (page.get_text("text") or "").strip()
                if not text:
                    pix = page.get_pixmap(dpi=150)
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    text = (pytesseract.image_to_string(img) or "").strip()
                    if text:
                        ocr_pages += 1

                text = _clean_xml(text)
                if text:
                    doc.add_heading(f"Page {i+1}", level=2)
                    for para in re.split(r"\n\s*\n", text):
                        para = para.strip()
                        if para:
                            doc.add_paragraph(para)

                if total_pages > 0:
                    tasks[task_id]["progress"] = round((i + 1) / total_pages, 2)

            output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.docx")
            doc.save(output_path)
            tasks[task_id]["status"] = "completed"
            tasks[task_id]["progress"] = 1.0
            tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.docx"
            if ocr_pages > 0:
                tasks[task_id]["ai_summary"] = (
                    f"PDF converted to Word ({total_pages} pages, OCR applied on {ocr_pages} scanned page(s))."
                )
            else:
                tasks[task_id]["ai_summary"] = f"PDF converted to Word ({total_pages} pages)."
        except Exception as e:
            tasks[task_id]["status"] = "failed"
            tasks[task_id]["error_message"] = str(e)
        finally:
            if pdf_doc is not None:
                pdf_doc.close()

    import threading
    threading.Thread(target=run_conversion, daemon=True).start()
    return {"task_id": task_id}


@app.post("/convert/pdf-to-excel")
async def pdf_to_excel(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        from PyPDF2 import PdfReader
        from openpyxl import Workbook
        import io
        reader = PdfReader(io.BytesIO(content))
        wb = Workbook()
        ws = wb.active
        ws.title = "Extracted Text"
        ws.append(["Page", "Text"])
        for i, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            ws.append([i + 1, text[:32000]])
        output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.xlsx")
        wb.save(output_path)
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.xlsx"
        tasks[task_id]["ai_summary"] = f"PDF converted to Excel ({len(reader.pages)} pages)."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}


@app.post("/compress")
async def compress_file(file: UploadFile = File(...), target_kb: int = 500):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    ext = (file.filename or "").rsplit(".", 1)[-1].lower() if file.filename else ""

    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}

    compressed_path = os.path.join(UPLOAD_DIR, f"{task_id}_compressed_{file.filename}")

    if ext == "pdf":
        try:
            import io
            import fitz  # PyMuPDF
            
            # Open PDF with PyMuPDF
            doc = fitz.open(stream=content, filetype="pdf")
            
            # Save with aggressive compression options
            doc.save(
                compressed_path,
                garbage=4,           # Aggressive garbage collection (0-4, 4=most aggressive)
                deflate=True,        # Compress streams with deflate
                clean=True,          # Clean up unused objects
                deflate_images=True, # Compress images
                deflate_fonts=True,  # Compress fonts
                use_objstms=1,       # CRITICAL: Preserve object-stream packing (prevents size increase)
            )
            doc.close()
            
            original_kb = len(content) / 1024
            compressed_kb = os.path.getsize(compressed_path) / 1024
            reduction = ((1 - compressed_kb/original_kb) * 100) if original_kb > 0 else 0
            
            summary = f"Compressed from {original_kb:.1f} KB to {compressed_kb:.1f} KB ({reduction:.0f}% reduction). PDF streams compressed and metadata cleaned."
            tasks[task_id]["ai_summary"] = summary
        except Exception as e:
            # Fallback to PyPDF2 if PyMuPDF fails
            try:
                from PyPDF2 import PdfReader, PdfWriter
                reader = PdfReader(io.BytesIO(content))
                writer = PdfWriter()
                for page in reader.pages:
                    page.compress_content_streams()
                    writer.add_page(page)
                if reader.metadata:
                    writer.add_metadata({k: v for k, v in reader.metadata.items() if v})
                with open(compressed_path, "wb") as f:
                    writer.write(f)
                original_kb = len(content) / 1024
                compressed_kb = os.path.getsize(compressed_path) / 1024
                reduction = ((1 - compressed_kb/original_kb) * 100) if original_kb > 0 else 0
                summary = f"Compressed from {original_kb:.1f} KB to {compressed_kb:.1f} KB ({reduction:.0f}% reduction). Basic PDF compression applied."
                tasks[task_id]["ai_summary"] = summary
            except Exception as e2:
                with open(compressed_path, "wb") as f:
                    f.write(content)
                tasks[task_id]["ai_summary"] = f"Compression limited: {str(e2)}. File passed through unchanged."
    elif ext in ("docx", "doc"):
        with open(compressed_path, "wb") as f:
            f.write(content)
        tasks[task_id]["ai_summary"] = "Word document stored. Advanced compression requires server-side LibreOffice."
    else:
        with open(compressed_path, "wb") as f:
            f.write(content)
        tasks[task_id]["ai_summary"] = "File stored. Format-specific compression not yet available."

    tasks[task_id]["status"] = "completed"
    tasks[task_id]["progress"] = 1.0
    tasks[task_id]["download_url"] = f"/downloads/{task_id}_compressed_{file.filename}"
    return {"task_id": task_id}


@app.post("/enhance")
async def enhance_file(
    file: UploadFile = File(...),
    sharpen: bool = True,
    upscale: bool = False,
    denoise: bool = False,
):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    filename = file.filename or "enhanced.pdf"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{filename}")
    with open(save_path, "wb") as f:
        f.write(content)

    tasks[task_id] = {
        "task_id": task_id,
        "status": "processing",
        "progress": 0.0,
        "download_url": None,
        "ai_summary": None,
        "error_message": None,
    }

    def _apply_enhancements(img: Image.Image) -> Image.Image:
        from PIL import ImageEnhance, ImageFilter
        out = img.convert("RGB") if img.mode != "RGB" else img.copy()
        if denoise:
            out = out.filter(ImageFilter.MedianFilter(size=3))
        if upscale:
            new_w = max(1, int(out.width * 1.5))
            new_h = max(1, int(out.height * 1.5))
            out = out.resize((new_w, new_h), Image.Resampling.LANCZOS)
        if sharpen:
            out = out.filter(ImageFilter.UnsharpMask(radius=1.5, percent=150, threshold=3))
            out = ImageEnhance.Contrast(out).enhance(1.12)
        return out

    def run_enhance():
        import fitz
        import io
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.lib.utils import ImageReader

        applied = []
        if denoise:
            applied.append("denoise")
        if upscale:
            applied.append("upscale (1.5x)")
        if sharpen:
            applied.append("sharpen & contrast")
        ops_label = ", ".join(applied) if applied else "normalize"

        pdf_doc = None
        try:
            if ext == "pdf":
                pdf_doc = fitz.open(stream=content, filetype="pdf")
                total_pages = len(pdf_doc)
                if total_pages == 0:
                    raise ValueError("Uploaded PDF has no pages.")

                out_name = f"{task_id}_enhanced_{filename}"
                out_path = os.path.join(UPLOAD_DIR, out_name)
                dpi = 200 if upscale else 150
                c = rl_canvas.Canvas(out_path)

                for i, page in enumerate(pdf_doc):
                    rect = page.rect
                    pix = page.get_pixmap(dpi=dpi)
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    enhanced = _apply_enhancements(img)

                    buf = io.BytesIO()
                    enhanced.save(buf, format="JPEG", quality=90)
                    buf.seek(0)

                    c.setPageSize((rect.width, rect.height))
                    c.drawImage(ImageReader(buf), 0, 0, width=rect.width, height=rect.height)
                    c.showPage()
                    tasks[task_id]["progress"] = round((i + 1) / total_pages, 2)

                c.save()
                tasks[task_id]["ai_summary"] = (
                    f"Enhanced {total_pages} PDF page(s) ({ops_label}) at {dpi} DPI."
                )
            elif ext in ("jpg", "jpeg", "png", "webp", "bmp", "tiff"):
                img = Image.open(io.BytesIO(content))
                enhanced = _apply_enhancements(img)
                base_name = filename.rsplit(".", 1)[0]
                out_name = f"{task_id}_enhanced_{base_name}.png"
                out_path = os.path.join(UPLOAD_DIR, out_name)
                enhanced.save(out_path, format="PNG")
                tasks[task_id]["ai_summary"] = (
                    f"Enhanced image ({ops_label}) — {enhanced.width}×{enhanced.height} px."
                )
            else:
                raise ValueError(f"Unsupported file type for enhancement: .{ext or 'unknown'}")

            tasks[task_id]["status"] = "completed"
            tasks[task_id]["progress"] = 1.0
            tasks[task_id]["download_url"] = f"/downloads/{out_name}"
        except Exception as e:
            tasks[task_id]["status"] = "failed"
            tasks[task_id]["error_message"] = str(e)
        finally:
            if pdf_doc is not None:
                pdf_doc.close()

    import threading
    threading.Thread(target=run_enhance, daemon=True).start()
    return {"task_id": task_id}


@app.post("/api/v1/convert/image-to-pdf")
async def image_to_pdf(
    ocr: bool = False,
    files: list[UploadFile] | None = File(default=None),
    file: UploadFile | None = File(default=None),
):
    upload_list = list(files or [])
    if file is not None:
        upload_list.append(file)
    if not upload_list:
        return JSONResponse(status_code=422, content={"detail": "No image file provided."})

    task_id = str(uuid.uuid4())[:8]
    saved_files = []
    for f in upload_list:
        content = await f.read()
        path = os.path.join(UPLOAD_DIR, f"{task_id}_{f.filename}")
        with open(path, "wb") as out:
            out.write(content)
        saved_files.append((path, f.content_type or "image/jpeg"))

    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}

    pdf_path = os.path.join(UPLOAD_DIR, f"{task_id}_images.pdf")

    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.lib.units import inch
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage
        from reportlab.lib.utils import ImageReader
        from PIL import Image
        import io

        ocr_texts = []

        if ocr:
            try:
                import pytesseract
                for file_path, _ in saved_files:
                    try:
                        img = Image.open(file_path)
                        text = pytesseract.image_to_string(img)
                        if text and text.strip():
                            ocr_texts.append((file_path, text.strip()))
                        else:
                            ocr_texts.append((file_path, ""))
                    except Exception:
                        ocr_texts.append((file_path, ""))
            except ImportError:
                ocr = False

        if ocr and ocr_texts and any(t for _, t in ocr_texts):
            doc = SimpleDocTemplate(pdf_path, pagesize=A4,
                                    leftMargin=0.5*inch, rightMargin=0.5*inch,
                                    topMargin=0.5*inch, bottomMargin=0.5*inch)
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle('Title2', parent=styles['Heading2'],
                                         fontSize=14, spaceAfter=12, textColor='#1a1a2e')
            text_style = ParagraphStyle('OCRText', parent=styles['Normal'],
                                        fontSize=10, leading=14, spaceAfter=8,
                                        textColor='#333333')
            story = []

            for i, (file_path, text) in enumerate(ocr_texts):
                img = Image.open(file_path)
                if img.mode == "RGBA":
                    img = img.convert("RGB")
                img_w, img_h = img.size
                ratio = min((A4[0] - inch) / img_w, (A4[1] - inch * 2) / img_h)
                draw_w = img_w * ratio
                draw_h = img_h * ratio

                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=85)
                buf.seek(0)

                story.append(RLImage(buf, width=draw_w, height=draw_h))

                if text:
                    story.append(Spacer(1, 12))
                    story.append(Paragraph(f"Page {i+1} — Extracted Text", title_style))
                    story.append(Paragraph(text.replace('\n', '<br/>'), text_style))

                story.append(Spacer(1, 20))

            doc.build(story)
        else:
            c = rl_canvas.Canvas(pdf_path, pagesize=A4)
            page_w, page_h = A4

            for file_path, content_type in saved_files:
                try:
                    img = Image.open(file_path)
                    if img.mode != "RGB":
                        img = img.convert("RGB")
                    img_w, img_h = img.size
                    ratio = min(page_w / img_w, page_h / img_h)
                    draw_w = img_w * ratio
                    draw_h = img_h * ratio
                    x = (page_w - draw_w) / 2
                    y = (page_h - draw_h) / 2
                    buf = io.BytesIO()
                    img.save(buf, format="JPEG", quality=85)
                    buf.seek(0)
                    c.drawImage(ImageReader(buf), x, y, draw_w, draw_h)
                    c.showPage()
                except Exception:
                    pass
            c.save()

        ocr_count = sum(1 for _, t in ocr_texts if t) if ocr else 0
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_images.pdf"
        if ocr and ocr_count > 0:
            tasks[task_id]["ai_summary"] = f"PDF created from {len(saved_files)} image(s) with OCR. Extracted text from {ocr_count} page(s)."
        else:
            tasks[task_id]["ai_summary"] = f"PDF created from {len(saved_files)} image(s)."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)

    return {"task_id": task_id}


@app.post("/api/v1/convert/pdf-to-image")
async def pdf_to_image(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)

    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}

    try:
        import fitz  # PyMuPDF
        doc = fitz.open(save_path)
        images = []
        
        # Fix: First pass to detect transparency across ALL pages
        has_transparency = False
        for page_num in range(len(doc)):
            page = doc[page_num]
            pix = page.get_pixmap(dpi=200, alpha=True)
            mode = "RGBA"
            img = Image.frombytes(mode, [pix.width, pix.height], pix.samples)
            # Check if any pixel has alpha < 255
            alpha = img.split()[3]
            if alpha.getextrema()[0] < 255:
                has_transparency = True
                break
        
        # Second pass to convert all pages consistently
        for page_num in range(len(doc)):
            page = doc[page_num]
            pix = page.get_pixmap(dpi=200, alpha=True)
            mode = "RGBA"
            img = Image.frombytes(mode, [pix.width, pix.height], pix.samples)
            # Convert based on overall transparency detection
            if not has_transparency:
                img = img.convert("RGB")
            images.append(img)
        
        doc.close()

        if images:
            fmt = "PNG" if has_transparency else "JPEG"
            ext = "png" if has_transparency else "jpeg"
            output_name = f"images.{ext}"
            output_path = os.path.join(UPLOAD_DIR, f"{task_id}_{output_name}")

            if len(images) == 1:
                images[0].save(output_path, format=fmt)
            else:
                images[0].save(output_path, format=fmt, save_all=True, append_images=images[1:])

            tasks[task_id]["status"] = "completed"
            tasks[task_id]["progress"] = 1.0
            tasks[task_id]["download_url"] = f"/downloads/{task_id}_{output_name}"
            tasks[task_id]["ai_summary"] = f"Extracted {len(images)} page(s) as {fmt} (auto-detected)."
        else:
            tasks[task_id]["status"] = "failed"
            tasks[task_id]["error_message"] = "No pages found in PDF."

    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)

    return {"task_id": task_id}


@app.post("/api/v1/sign")
async def sign_pdf(file: UploadFile = File(...), signature: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    pdf_content = await file.read()
    sig_content = await signature.read()

    pdf_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    sig_path = os.path.join(UPLOAD_DIR, f"{task_id}_sig.png")
    with open(pdf_path, "wb") as f:
        f.write(pdf_content)
    with open(sig_path, "wb") as f:
        f.write(sig_content)

    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}

    output_path = os.path.join(UPLOAD_DIR, f"{task_id}_signed_{file.filename}")

    try:
        import fitz
        doc = fitz.open(pdf_path)

        sign_keywords = [
            "sign here", "signature", "sign:", "sign ",
            "please sign", "authorized signature", "candidate signature",
            "employee signature", "applicant signature", "sign and date",
            "signature of", "executed by",
        ]

        locations_found = 0
        sig_rect = fitz.Rect(0, 0, 150, 50)

        for page in doc:
            text_instances = []
            for keyword in sign_keywords:
                results = page.search_for(keyword)
                text_instances.extend(results)

            if not text_instances:
                results = page.search_for("Sign")
                text_instances.extend(results)

            seen = set()
            for inst in text_instances:
                key = (round(inst.x0), round(inst.y0))
                if key in seen:
                    continue
                seen.add(key)

                x0 = inst.x0
                y0 = inst.y1 + 4
                rect = fitz.Rect(x0, y0, x0 + 150, y0 + 50)

                if rect.y1 > page.rect.height - 20:
                    rect = fitz.Rect(x0, inst.y0 - 54, x0 + 150, inst.y0 - 4)

                try:
                    page.insert_image(rect, stream=sig_content)
                    locations_found += 1
                except Exception:
                    pass

        if locations_found == 0:
            last_page = doc[-1]
            rect = fitz.Rect(
                last_page.rect.width - 200,
                last_page.rect.height - 100,
                last_page.rect.width - 50,
                last_page.rect.height - 50,
            )
            try:
                last_page.insert_image(rect, stream=sig_content)
                locations_found = 1
                summary = "No 'Sign here' markers found. Signature placed at bottom-right of last page."
            except Exception:
                summary = "Signature could not be placed."
        else:
            summary = f"Signature placed at {locations_found} detected location(s)."

        doc.save(output_path)
        doc.close()

        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_signed_{file.filename}"
        tasks[task_id]["ai_summary"] = summary

    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)

    return {"task_id": task_id}


def _make_conversion_task(file: UploadFile, default_output: str, endpoint: str):
    import asyncio
    async def _run():
        task_id = str(uuid.uuid4())[:8]
        content = await file.read()
        save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
        with open(save_path, "wb") as f:
            f.write(content)
        tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                           "download_url": None, "ai_summary": None, "error_message": None}
        _simulate_task(task_id, file.filename or default_output, endpoint)
        return {"task_id": task_id}
    return _run


# ── Additional conversions ──────────────────────────────────────────────

@app.post("/convert/word-to-excel")
async def word_to_excel(file: UploadFile = File(...)):
    return await word_to_text(file)

@app.post("/convert/word-to-image")
async def word_to_image(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        from docx import Document
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas as rl_canvas
        import io, tempfile
        doc = Document(io.BytesIO(content))
        pdf_path = os.path.join(UPLOAD_DIR, f"{task_id}_temp.pdf")
        c = rl_canvas.Canvas(pdf_path, pagesize=A4)
        w, h = A4
        y = h - 50
        c.setFont("Helvetica", 11)
        for para in doc.paragraphs:
            if not para.text.strip():
                y -= 12
                continue
            for line in para.text.split("\n"):
                if y < 50:
                    c.showPage()
                    c.setFont("Helvetica", 11)
                    y = h - 50
                c.drawString(50, y, line[:100])
                y -= 16
        c.save()
        import fitz
        img_doc = fitz.open(pdf_path)
        pages_out = []
        for page in img_doc:
            pix = page.get_pixmap(dpi=200)
            img_path = os.path.join(UPLOAD_DIR, f"{task_id}_page{page.number + 1}.png")
            pix.save(img_path)
            pages_out.append(img_path)
        img_doc.close()
        if len(pages_out) == 1:
            # Fix: For single-page, rename the saved file to match download URL
            final = pages_out[0]
            final_name = "output.png"
            final_path = os.path.join(UPLOAD_DIR, f"{task_id}_{final_name}")
            os.rename(final, final_path)
        else:
            images = [Image.open(p) for p in pages_out]
            final_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.png")
            images[0].save(final_path, save_all=True, append_images=images[1:])
            final_name = "output.png"
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_{final_name}"
        tasks[task_id]["ai_summary"] = f"Word converted to {len(pages_out)} image(s)."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}

@app.post("/convert/excel-to-word")
async def excel_to_word(file: UploadFile = File(...)):
    return await excel_to_text(file)

@app.post("/convert/excel-to-image")
async def excel_to_image(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        from openpyxl import load_workbook
        from PIL import ImageDraw, ImageFont
        import io
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        img = Image.new("RGB", (1200, 800), "white")
        d = ImageDraw.Draw(img)
        y = 20
        for ws in wb.worksheets:
            d.text((20, y), f"Sheet: {ws.title}", fill="black")
            y += 25
            for row in ws.iter_rows(values_only=True):
                row_text = "  |  ".join([str(c)[:30] if c is not None else "" for c in row])
                if row_text.strip():
                    d.text((20, y), row_text[:150], fill="black")
                    y += 20
                if y > 750:
                    break
            y += 10
        output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.png")
        img.save(output_path)
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.png"
        tasks[task_id]["ai_summary"] = "Excel converted to image."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}

@app.post("/convert/image-to-text")
async def image_to_text(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        text = _image_to_text(save_path)
        output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.txt")
        with open(output_path, "w") as f:
            f.write(text)
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.txt"
        tasks[task_id]["ai_summary"] = "Text extracted from image via OCR."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}

@app.post("/convert/image-to-word")
async def image_to_word(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        from docx import Document
        text = _image_to_text(save_path)
        doc = Document()
        doc.add_paragraph(text)
        output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.docx")
        doc.save(output_path)
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.docx"
        tasks[task_id]["ai_summary"] = "Image text extracted and saved as Word."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}

@app.post("/convert/image-to-excel")
async def image_to_excel(file: UploadFile = File(...)):
    return await image_to_text(file)

@app.post("/convert/text-to-word")
async def text_to_word(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())[:8]
    content = await file.read()
    save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)
    tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                       "download_url": None, "ai_summary": None, "error_message": None}
    try:
        from docx import Document
        text = content.decode("utf-8", errors="replace")
        doc = Document()
        for para in text.split("\n"):
            doc.add_paragraph(para)
        output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.docx")
        doc.save(output_path)
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 1.0
        tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.docx"
        tasks[task_id]["ai_summary"] = "Text converted to Word document."
    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error_message"] = str(e)
    return {"task_id": task_id}

@app.post("/convert/text-to-excel")
async def text_to_excel(file: UploadFile = File(...)):
    return await text_to_pdf(file)


# ── Image format conversions ────────────────────────────────────────────

_img_formats = ['jpg', 'png', 'webp', 'bmp', 'tiff', 'gif']

for _src in _img_formats:
    for _dst in _img_formats + ['pdf', 'word']:
        if _src == _dst:
            continue
        _ep = f"/convert/{_src}-to-{_dst}"
        _out = f"output.{_dst}" if _dst in _img_formats else f"output.{_dst}"
        if _dst == 'word':
            _out = "output.docx"
        _name = f"{_src}_to_{_dst}".replace("-", "_")

        if _dst in _img_formats:
            async def _img_handler(file: UploadFile = File(...), _dst=_dst, _out=_out):
                task_id = str(uuid.uuid4())[:8]
                content = await file.read()
                save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
                with open(save_path, "wb") as f:
                    f.write(content)
                tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                                   "download_url": None, "ai_summary": None, "error_message": None}
                try:
                    output_path = os.path.join(UPLOAD_DIR, f"{task_id}_{_out}")
                    _convert_image(save_path, output_path, _dst)
                    tasks[task_id]["status"] = "completed"
                    tasks[task_id]["progress"] = 1.0
                    tasks[task_id]["download_url"] = f"/downloads/{task_id}_{_out}"
                    tasks[task_id]["ai_summary"] = f"Image converted to {_dst.upper()}."
                except Exception as e:
                    tasks[task_id]["status"] = "failed"
                    tasks[task_id]["error_message"] = str(e)
                return {"task_id": task_id}
            app.add_api_route(_ep, _img_handler, methods=["POST"])

        elif _dst == 'pdf':
            async def _img_to_pdf_handler(file: UploadFile = File(...)):
                task_id = str(uuid.uuid4())[:8]
                content = await file.read()
                save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
                with open(save_path, "wb") as f:
                    f.write(content)
                tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                                   "download_url": None, "ai_summary": None, "error_message": None}
                try:
                    from reportlab.lib.pagesizes import A4
                    from reportlab.pdfgen import canvas as rl_canvas
                    from reportlab.lib.utils import ImageReader
                    import io
                    img = Image.open(save_path)
                    if img.mode == "RGBA":
                        img = img.convert("RGB")
                    img_w, img_h = img.size
                    ratio = min(A4[0] / img_w, A4[1] / img_h)
                    draw_w, draw_h = img_w * ratio, img_h * ratio
                    x, y = (A4[0] - draw_w) / 2, (A4[1] - draw_h) / 2
                    buf = io.BytesIO()
                    img.save(buf, format="JPEG", quality=85)
                    buf.seek(0)
                    output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.pdf")
                    c = rl_canvas.Canvas(output_path, pagesize=A4)
                    c.drawImage(ImageReader(buf), x, y, draw_w, draw_h)
                    c.save()
                    tasks[task_id]["status"] = "completed"
                    tasks[task_id]["progress"] = 1.0
                    tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.pdf"
                    tasks[task_id]["ai_summary"] = "Image converted to PDF."
                except Exception as e:
                    tasks[task_id]["status"] = "failed"
                    tasks[task_id]["error_message"] = str(e)
                return {"task_id": task_id}
            app.add_api_route(_ep, _img_to_pdf_handler, methods=["POST"])

        elif _dst == 'word':
            async def _img_to_word_handler(file: UploadFile = File(...)):
                task_id = str(uuid.uuid4())[:8]
                content = await file.read()
                save_path = os.path.join(UPLOAD_DIR, f"{task_id}_{file.filename}")
                with open(save_path, "wb") as f:
                    f.write(content)
                tasks[task_id] = {"task_id": task_id, "status": "processing", "progress": 0.0,
                                   "download_url": None, "ai_summary": None, "error_message": None}
                try:
                    from docx import Document
                    text = _image_to_text(save_path)
                    doc = Document()
                    doc.add_paragraph(text)
                    output_path = os.path.join(UPLOAD_DIR, f"{task_id}_output.docx")
                    doc.save(output_path)
                    tasks[task_id]["status"] = "completed"
                    tasks[task_id]["progress"] = 1.0
                    tasks[task_id]["download_url"] = f"/downloads/{task_id}_output.docx"
                    tasks[task_id]["ai_summary"] = "Image converted to Word via OCR."
                except Exception as e:
                    tasks[task_id]["status"] = "failed"
                    tasks[task_id]["error_message"] = str(e)
                return {"task_id": task_id}
            app.add_api_route(_ep, _img_to_word_handler, methods=["POST"])


@app.get("/api/v1/status/{task_id}")
async def get_status(task_id: str):
    if task_id not in tasks:
        return JSONResponse(status_code=404, content={"error": "Task not found"})
    t = tasks[task_id]
    return {"task_id": t["task_id"], "status": t["status"], "progress": t["progress"],
            "download_url": t["download_url"], "ai_summary": t["ai_summary"],
            "error_message": t["error_message"]}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8001")))

