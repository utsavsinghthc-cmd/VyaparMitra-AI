VYAPARMITRA AI — FULL LOCAL PILOT
WINDOWS SETUP
1. Extract ZIP and open the folder in VS Code.
2. PowerShell:
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
3. Copy .env.example to .env.
4. Open .env and paste your NEW IBM API key in WATSONX_API_KEY.
5. Run: py app.py
6. Open: http://127.0.0.1:5000
7. Register a vendor account.

MODULES
- Vendor registration, login, secure password hashing and session.
- Overview dashboard with monthly sales total, chat count, stock count and low-stock list.
- AI assistant with chat history, Hindi/Hinglish or English preference.
- Voice input using browser SpeechRecognition where available.
- Text-to-speech Listen button on assistant responses.
- Image upload and browser preview (8 MB limit).
- Inventory add/list/delete.
- Basic sales ledger and totals.
- Vendor profile and language preference.
- Admin page and activity log (admin role must be assigned manually).

IMPORTANT LIMITATIONS
- Image is uploaded and previewed, but current Llama text-chat endpoint does not analyse image pixels.
- Browser voice features vary by browser/device. Current Chrome or Edge is recommended.
- Scheme content is guidance only; confirm current eligibility and details on official government portals.
- Never enter/share UPI PIN, OTP, CVV or bank passwords in chat.
- IBM API calls are only free if your own Lite quota and model entitlement cover them. This project does not enable paid services.
- Never upload .env to GitHub.
- The API key previously pasted into chat is considered exposed. Revoke/rotate it in IBM Cloud and use a newly generated key locally.
ADMIN ACCESS
After creating your account, use SQLite to set your own role:
UPDATE users SET role='admin' WHERE email='your-email@example.com';
Database: instance/vyaparmitra.db

========================================
RAG UPDATE (PS 29 CORE REQUIREMENT)
========================================
Ab assistant local RAG pipeline use karta hai:
1. knowledge_base/ folder ke .txt documents load hote hain.
2. Documents paragraph passages mein split hote hain.
3. Query ke words se lightweight BM25-style lexical retrieval hota hai (no paid embedding API / no external vector database).
4. Top relevant passages IBM watsonx model ko context ke roop mein bheje jaate hain.
5. Assistant ko retrieved facts ke saath [Source: Document Title] citation dene ko kaha jaata hai.

Knowledge base mein apne verified government/vendor documents add karne ke liye:
- knowledge_base folder mein .txt file banao.
- Har alag topic/passage ke beech ek blank line rakho.
- Document ka clear naam rakho, jaise pm_svanidhi_guidelines.txt.
- App restart karo. Naye documents next query par automatically load ho jayenge.

IMPORTANT:
- Current RAG retriever local BM25-style keyword retrieval hai; ye dense-vector/embedding RAG nahi hai.
- Starter knowledge files educational guidance hain, official government notifications ka replacement nahi. Scheme rules, dates, eligibility, benefits aur application windows official portals par verify karein.
- WATSONX_MODEL_ID=meta-llama/llama-3-3-70b-instruct. API key sirf local .env mein rakhein; GitHub/ZIP/chat mein kabhi share na karein.
- /health endpoint mein rag_enabled true aur knowledge_passages count check kar sakte hain. Ye local retrieval status batata hai, IBM API access ka proof nahi.
