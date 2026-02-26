import os
import hashlib
from dotenv import load_dotenv

from langchain_community.vectorstores import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader
from langchain_groq import ChatGroq
from langchain_community.embeddings import HuggingFaceEmbeddings

load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# --- NEW DIRECTORY STRUCTURE ---
DOCS_DIR = "./documents"
DB_BASE_DIR = "./vector_stores"

# Create folders if they don't exist
os.makedirs(DOCS_DIR, exist_ok=True)
os.makedirs(DB_BASE_DIR, exist_ok=True)

# Track the currently active database in memory
_active_db = None
_active_doc_name = None

def get_db_path(filename):
    # Each PDF gets its own Chroma folder (e.g., ./vector_stores/John.pdf/)
    return os.path.join(DB_BASE_DIR, filename)

def get_file_hash(path):
    hasher = hashlib.md5()
    with open(path, "rb") as f:
        hasher.update(f.read())
    return hasher.hexdigest()

def embeddings_on_local_vectordb():
    return HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        model_kwargs={"token": os.getenv("HF_TOKEN")}
    )

def initialize_rag(filename):
    """Initializes the RAG system for a SPECIFIC document."""
    global _active_db, _active_doc_name
    
    pdf_path = os.path.join(DOCS_DIR, filename)
    db_dir = get_db_path(filename)
    hash_file = os.path.join(db_dir, "doc_hash.txt")

    if not os.path.exists(pdf_path):
        return False

    os.makedirs(db_dir, exist_ok=True)
    pdf_hash = get_file_hash(pdf_path)
    rebuild = True

    if os.path.exists(hash_file):
        with open(hash_file, "r") as f:
            if f.read().strip() == pdf_hash:
                rebuild = False

    embedding_model = embeddings_on_local_vectordb()

    if rebuild:
        print(f"Building embeddings for {filename}...")
        loader = PyPDFLoader(pdf_path)
        docs = loader.load()
        
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
        texts = text_splitter.split_documents(docs)
        
        _active_db = Chroma.from_documents(documents=texts, embedding=embedding_model, persist_directory=db_dir)
        
        with open(hash_file, "w") as f:
            f.write(pdf_hash)
    else:
        print(f"Loading existing embeddings for {filename}...")
        _active_db = Chroma(persist_directory=db_dir, embedding_function=embedding_model)

    _active_doc_name = filename
    return True

def ask_question(question, filename):
    """Answers a question using the specific document's DB."""
    global _active_db, _active_doc_name
    
    # If we switch to a new document on the frontend, load its DB first
    if _active_doc_name != filename:
        success = initialize_rag(filename)
        if not success:
            return "Error: Could not load the requested document."

    retriever = _active_db.as_retriever(search_kwargs={"k": 10})
    docs = retriever.invoke(question)

    context = "\n\n".join(d.page_content for d in docs)

    llm = ChatGroq(
        model="llama-3.1-8b-instant",
        temperature=0,
        groq_api_key=GROQ_API_KEY
    )
    
    prompt = f"""
    Use the following extracted parts of the PDF to answer the question. 
    Context: {context}
    Question: {question}
    """
    
    response = llm.invoke(prompt)
    return response.content