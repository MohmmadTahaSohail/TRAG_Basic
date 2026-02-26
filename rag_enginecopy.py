import os
from dotenv import load_dotenv
import hashlib

from langchain_community.vectorstores import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader
from langchain_groq import ChatGroq
from langchain_community.embeddings import HuggingFaceEmbeddings

load_dotenv()
# GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GROQ_API_KEY=os.getenv("GROQ_API_KEY")

# if not GOOGLE_API_KEY:
#     print("GOOGLE_API_KEY missing in .env")
PDF_PATH = "John.pdf"
DB_DIR="./ChromaDB"
HASH_FILE = os.path.join(DB_DIR, "doc_hash.txt")

def load_documents():
    loader=PyPDFLoader(PDF_PATH)
    docs=loader.load()
    return docs

def split_documents(docs):
    text_splitter=RecursiveCharacterTextSplitter(chunk_size=1000,chunk_overlap=100)
    document=text_splitter.split_documents(docs)
    return document

def embeddings_on_local_vectordb():
    embedding_model= HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        model_kwargs={"token": os.getenv("HF_TOKEN")}
        )
    # chromadb.persist()
    return embedding_model

def build_vectordb(texts):
    embedding_model=embeddings_on_local_vectordb()
    chromadb = Chroma.from_documents(
    documents=texts,
    embedding=embedding_model,
    persist_directory="./ChromaDB"
    )
    return chromadb

def load_vectordb():
    embedding_model =embeddings_on_local_vectordb()
    vectordb = Chroma(
        persist_directory="./ChromaDB",
        embedding_function=embedding_model
    )
    return vectordb

def ask_question(question):

    # load DB
    vectordb = load_vectordb()
    retriever = vectordb.as_retriever(search_kwargs={"k": 10})

    # retrieve similar chunks
    docs = retriever.invoke(question)

    # combine into context
    context = "\n\n".join(d.page_content for d in docs)

    # create Groq LLM
    llm = ChatGroq(
        model="llama-3.1-8b-instant",
        temperature=0,
        groq_api_key=GROQ_API_KEY
    )
    prompt = f"""
    Use the following extracted parts of the PDF to answer the question in deatil if user required the answer to be in deatiled or elaborated format.
    If the answer is not contained in the text below do similarity search on the document or text and answer in deatil related to the document don't say anything irrilated to the document.
    Context:
    {context}
    Question:
    {question}"""
    response = llm.invoke(prompt)
    return response.content


def get_file_hash(path):
    hasher = hashlib.md5()
    with open(path, "rb") as f:
        hasher.update(f.read())
    return hasher.hexdigest()

if __name__ == "__main__":

    os.makedirs(DB_DIR, exist_ok=True)

    pdf_hash = get_file_hash(PDF_PATH)
    rebuild = True

    if os.path.exists(HASH_FILE):
        with open(HASH_FILE, "r") as f:
            if f.read().strip() == pdf_hash:
                rebuild = False

    if rebuild:
        print("New document detected. Building embeddings...")
        docs = load_documents()
        texts = split_documents(docs)
        build_vectordb(texts)

        with open(HASH_FILE, "w") as f:
            f.write(pdf_hash)

        print("Vector DB created!")
    else:
        print("Using existing embeddings.")

    while True:
        q = input("\nAsk about the PDF (type 'Bye' to stop): ")
        if q.lower() == "bye":
            break

        answer = ask_question(q)
        print("\nAnswer:", answer)