import { useState, useRef, useEffect } from 'react';
import { Send, User, Bot, Loader2, Paperclip, FileText, Menu, X, Trash2 } from 'lucide-react';
import './App.css';

function App() {
  const [documents, setDocuments] = useState([]);
  const [activeDoc, setActiveDoc] = useState(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(false); // Sidebar hidden by default
  
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const fileInputRef = useRef(null);

  const fetchDocuments = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/documents');
      const data = await res.json();
      setDocuments(data.documents);
      
      if (data.documents.length > 0 && !activeDoc) {
        setActiveDoc(data.documents[0]);
        setMessages([{ role: 'bot', text: `I am ready to answer questions about ${data.documents[0]}.` }]);
      }
    } catch (err) {
      console.error("Failed to load documents", err);
    }
  };

  useEffect(() => {
    fetchDocuments();
  }, []);

  const handleSelectDocument = (docName) => {
    setActiveDoc(docName);
    setMessages([{ role: 'bot', text: `Switched to ${docName}. What would you like to know?` }]);
    setIsSidebarOpen(false); // Auto-close sidebar on mobile/small screens after selection
  };

  // --- NEW DELETE LOGIC ---
  const handleDeleteDocument = async (e, docName) => {
    e.stopPropagation(); // Prevents triggering handleSelectDocument
    if (!window.confirm(`Are you sure you want to delete ${docName}?`)) return;

    try {
      const response = await fetch(`http://localhost:8000/api/documents/${docName}`, {
        method: 'DELETE',
      });

      if (!response.ok) throw new Error('Delete failed');

      // Update UI
      const updatedDocs = documents.filter(doc => doc !== docName);
      setDocuments(updatedDocs);
      
      if (activeDoc === docName) {
        setActiveDoc(updatedDocs.length > 0 ? updatedDocs[0] : null);
        setMessages([{ role: 'bot', text: `Document deleted. ${updatedDocs.length > 0 ? `Switched to ${updatedDocs[0]}.` : "Please upload a new document."}` }]);
      }
    } catch (error) {
      alert("Error deleting document.");
    }
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    setIsUploading(true);
    setMessages((prev) => [...prev, { role: 'bot', text: `Uploading and analyzing ${file.name}...` }]);

    try {
      const response = await fetch('http://localhost:8000/api/upload', {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) throw new Error('Upload failed');
      
      await fetchDocuments(); 
      setActiveDoc(file.name); 
      setMessages([{ role: 'bot', text: `Success! I have read "${file.name}". Ask me anything!` }]);
    } catch (error) {
      setMessages((prev) => [...prev, { role: 'bot', text: 'Error uploading document.' }]);
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = ''; 
    }
  };

  const sendMessage = async (e) => {
    e.preventDefault();
    if (!input.trim() || isLoading || isUploading || !activeDoc) return;

    const userQuestion = input;
    setInput('');
    setMessages((prev) => [...prev, { role: 'user', text: userQuestion }]);
    setIsLoading(true);

    try {
      const response = await fetch('http://localhost:8000/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: userQuestion, filename: activeDoc }), 
      });

      const data = await response.json();
      setMessages((prev) => [...prev, { role: 'bot', text: data.answer }]);
    } catch (error) {
      setMessages((prev) => [...prev, { role: 'bot', text: 'Error communicating with server.' }]);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="layout-container">
      {/* SIDEBAR */}
      <aside className={`sidebar ${isSidebarOpen ? 'open' : ''}`}>
        <div className="sidebar-header">
          <h2>My Documents</h2>
          <button className="icon-btn close-btn" onClick={() => setIsSidebarOpen(false)}>
            <X size={20} />
          </button>
        </div>
        <div className="doc-list">
          {documents.length === 0 ? (
            <p className="no-docs">No documents uploaded yet.</p>
          ) : (
            documents.map((doc) => (
              <div 
                key={doc} 
                className={`doc-item ${activeDoc === doc ? 'active' : ''}`}
                onClick={() => handleSelectDocument(doc)}
              >
                <div className="doc-info">
                  <FileText size={18} />
                  <span className="doc-name" title={doc}>{doc}</span>
                </div>
                {/* Trash Button */}
                <button 
                  className="trash-btn" 
                  onClick={(e) => handleDeleteDocument(e, doc)}
                  title="Delete Document"
                >
                  <Trash2 size={16} />
                </button>
              </div>
            ))
          )}
        </div>
      </aside>

      {/* OVERLAY FOR MOBILE/COLLAPSED VIEW */}
      {isSidebarOpen && <div className="overlay" onClick={() => setIsSidebarOpen(false)}></div>}

      {/* MAIN CHAT AREA */}
      <main className="app-container">
        <header className="header">
          <button className="icon-btn menu-btn" onClick={() => setIsSidebarOpen(true)}>
            <Menu size={24} />
          </button>
          <h1>{activeDoc ? `Chatting with: ${activeDoc}` : "Document AI Assistant"}</h1>
        </header>

        <div className="chat-window">
          {!activeDoc && <div className="no-doc-warning">Please open the menu to upload or select a document to start chatting.</div>}
          
          {messages.map((msg, idx) => (
            <div key={idx} className={`message-wrapper ${msg.role}`}>
              <div className="avatar">
                {msg.role === 'user' ? <User size={20} /> : <Bot size={20} />}
              </div>
              <div className="message-bubble">{msg.text}</div>
            </div>
          ))}
          {(isLoading || isUploading) && (
            <div className="message-wrapper bot">
              <div className="avatar"><Bot size={20} /></div>
              <div className="message-bubble loading">
                <Loader2 className="spinner" size={20} /> {isUploading ? "Processing document..." : "Thinking..."}
              </div>
            </div>
          )}
        </div>

        <form onSubmit={sendMessage} className="input-form">
          <input type="file" accept=".pdf" style={{ display: 'none' }} ref={fileInputRef} onChange={handleFileUpload} />
          <button type="button" className="upload-btn" onClick={() => fileInputRef.current.click()} disabled={isLoading || isUploading}>
            <Paperclip size={20} />
          </button>
          <input type="text" value={input} onChange={(e) => setInput(e.target.value)} placeholder={activeDoc ? "Type your question here..." : "Select a document first..."} disabled={isLoading || isUploading || !activeDoc} />
          <button type="submit" disabled={isLoading || isUploading || !input.trim() || !activeDoc}>
            <Send size={20} />
          </button>
        </form>
      </main>
    </div>
  );
}

export default App;