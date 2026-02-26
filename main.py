from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import shutil
import os
import rag_engine

app = FastAPI(title="Multi-Document RAG API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class QuestionRequest(BaseModel):
    question: str
    filename: str

@app.on_event("startup")
async def startup_event():
    os.makedirs(rag_engine.DOCS_DIR, exist_ok=True)
    os.makedirs(rag_engine.DB_BASE_DIR, exist_ok=True)
    print("Server started. Folders ready.")

@app.get("/api/documents")
async def get_documents():
    if not os.path.exists(rag_engine.DOCS_DIR):
        return {"documents": []}
    files = [f for f in os.listdir(rag_engine.DOCS_DIR) if f.endswith('.pdf')]
    return {"documents": files}

@app.post("/api/upload")
async def upload_document(file: UploadFile = File(...)):
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed.")
    
    try:
        file_path = os.path.join(rag_engine.DOCS_DIR, file.filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        rag_engine.initialize_rag(file.filename)
        return {"message": "Success", "filename": file.filename}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

# --- NEW ENDPOINT: Delete Document ---
@app.delete("/api/documents/{filename}")
async def delete_document(filename: str):
    try:
        # 1. Delete the PDF file
        pdf_path = os.path.join(rag_engine.DOCS_DIR, filename)
        if os.path.exists(pdf_path):
            os.remove(pdf_path)
            
        # 2. Delete the Vector DB directory
        db_dir = rag_engine.get_db_path(filename)
        if os.path.exists(db_dir):
            shutil.rmtree(db_dir)
            
        # 3. Clear active memory if the deleted file was active
        if rag_engine._active_doc_name == filename:
            rag_engine._active_doc_name = None
            rag_engine._active_db = None
            
        return {"message": f"Successfully deleted {filename}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete document: {str(e)}")

@app.post("/api/chat")
async def chat_with_pdf(req: QuestionRequest):
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    if not req.filename:
        raise HTTPException(status_code=400, detail="No document selected.")
        
    try:
        answer = rag_engine.ask_question(req.question, req.filename)
        return {"answer": answer}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Server error: {str(e)}")