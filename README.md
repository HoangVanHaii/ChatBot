# HỆ THỐNG AI AGENT TRẢ LỜI KHÁCH HÀNG TỰ ĐỘNG DỰA TRÊN KIẾN TRÚC RAG
## (AI CUSTOMER SUPPORT AGENT USING RAG ARCHITECTURE)

---

## I. GIỚI THIỆU DỰ ÁN

Đây là hệ thống **AI Customer Support Agent** hoàn chỉnh được thiết kế theo kiến trúc **RAG (Retrieval-Augmented Generation)** và mô hình phân tầng **Layered Architecture**. Hệ thống cho phép khách hàng đặt câu hỏi và nhận câu trả lời chính xác, đáng tin cậy dựa trên nguồn tài liệu tri thức nội bộ do doanh nghiệp/quản trị viên cung cấp.

### Điểm nổi bật của hệ thống:
1. **Kiến trúc RAG nâng cao với Google Gemini**:
   - Sử dụng **Google Gemini 2.5 Flash** (`gemini-2.5-flash`) qua `ChatGoogleGenerativeAI` làm LLM chính.
   - Sử dụng **Gemini Embedding** (`gemini-embedding-001`) qua `GoogleGenerativeAIEmbeddings` để vector hóa văn bản (768 chiều).
   - Tách biệt hoàn toàn mô hình embedding và mô hình chat.
2. **Cơ chế Fallback & Human Handoff thông minh 2 lớp**:
   - **Lớp 1 (Early Fallback tại Retrieval)**: Nếu không có đoạn tài liệu nào đạt ngưỡng tương đồng `SIMILARITY_THRESHOLD >= 0.65`, hệ thống **không gọi LLM** để tiết kiệm chi phí và triệt tiêu hoàn toàn ảo giác (hallucination).
   - **Lớp 2 (LLM Fallback Decision)**: Nếu tài liệu mơ hồ hoặc không đủ thông tin, mô hình trả về Structured Output với `is_fallback = true`.
   - Khi kích hoạt Fallback: Hệ thống tự động tạo **Support Ticket** ở trạng thái `WAITING` và chuyển giao diện hội thoại sang trạng thái chờ nhân viên CSKH tiếp nhận.
3. **Phân tách lưu trữ dữ liệu chuyên biệt**:
   - **PostgreSQL 16**: Lưu dữ liệu có cấu trúc (Users, Documents metadata, Chunks, Conversations, Messages, Support Tickets).
   - **MinIO Object Storage**: Quản lý toàn bộ file tài liệu gốc (.pdf, .docx, .txt), bảo vệ chống trùng lặp qua mã băm SHA-256.
   - **FAISS (Facebook AI Similarity Search)**: Lưu trữ vector embeddings cục bộ và thực hiện semantic search với độ trễ cực thấp.
4. **Giám sát chất lượng AI bằng LangSmith**:
   - Truy vết toàn diện (Tracing) toàn bộ chuỗi: Câu hỏi → Vector Query → FAISS Retrieval → Prompt Formatting → Gemini Generation → Structured Output.
   - Dự án giám sát: `jobmatch-vn`.
5. **Bảo mật chuẩn OWASP**:
   - Mã hóa mật khẩu bằng thuật toán **Argon2id** (OWASP recommended).
   - Phân quyền theo vai trò (RBAC): `ADMIN`, `SUPPORT_STAFF`, `CUSTOMER`.
   - Phòng chống tấn công **SSRF (Server-Side Request Forgery)** khi cào FAQ website.
   - Phòng chống **Prompt Injection** nhúng trong tài liệu.

---

## II. BẢNG CÔNG NGHỆ (TECHNOLOGY STACK)

| Thành Phần | Công Nghệ Sử Dụng | Phiên Bản | Trách Nhiệm |
| :--- | :--- | :--- | :--- |
| **Backend Framework** | **FastAPI** | `^0.115` / `^0.162` | RESTful API Server, DI, BackgroundTasks, CORS |
| **Database ORM** | **SQLAlchemy 2.0 (Async)** | `^2.0.36` | ORM bất đồng bộ, Declarative Base, Relationships |
| **Database Driver** | **asyncpg** | `^0.32.0` | Driver kết nối PostgreSQL hiệu năng cao |
| **Database Migration** | **Alembic** | `^1.14.0` | Quản lý phiên bản lược đồ cơ sở dữ liệu |
| **Relational DB** | **PostgreSQL** | `16-alpine` | Lưu trữ dữ liệu nghiệp vụ, metadata và chat history |
| **Object Storage** | **MinIO** | `latest` | S3-compatible Object Storage lưu trữ file tài liệu gốc |
| **Vector Database** | **FAISS (faiss-cpu)** | `^1.16.0` | Lưu trữ vector embeddings và semantic search |
| **LLM Model** | **Google Gemini 2.5 Flash** | `gemini-2.5-flash` | Sinh câu trả lời CSKH gãy gọn, chính xác |
| **Embedding Model** | **Gemini Embedding** | `gemini-embedding-001` | Chuyển đổi văn bản thành vector 768 chiều |
| **AI Framework** | **LangChain & LCEL** | `^1.5.0` / `^0.2` | Xây dựng RAG Chain, PromptTemplate, Output Parser |
| **Observability** | **LangSmith** | `^0.14` | Giám sát độ trễ, token, debug prompt và tracing |
| **Frontend UI** | **Streamlit** | `^1.67.0` | Giao diện Khách hàng, Admin và Nhân viên CSKH |
| **Data Analytics** | **Pandas & Matplotlib** | `^3.1` / `^3.11` | Thống kê KPI, vẽ biểu đồ tròn/cột tự động |
| **Document Loaders** | **PyMuPDF, python-docx, BS4** | Mới nhất | Đọc PDF, DOCX, TXT và cào dữ liệu web an toàn |
| **Security & Auth** | **Argon2-cffi & PyJWT** | Mới nhất | Mã hóa mật khẩu Argon2id và cấp phát JWT token |
| **Testing** | **Pytest & pytest-asyncio** | `^9.2` | Kiểm thử tự động toàn diện Backend và RAG |
| **Containerization** | **Docker & Docker Compose** | Mới nhất | Đóng gói và triển khai 4 services độc lập |

---

## III. THIẾT KẾ KIẾN TRÚC TỔNG THỂ

### 1. Sơ đồ phân tầng hệ thống (Layered Architecture)

```mermaid
graph TD
    subgraph FRONTEND_LAYER["1. TẦNG TRÌNH DIỄN (Streamlit Frontend - Port 8501)"]
        UI_Customer["Khách Hàng (Customer Chat UI)"]
        UI_Admin["Quản Trị Viên (Admin Dashboard)"]
        UI_Staff["Nhân Viên CSKH (Support Dashboard)"]
    end

    subgraph API_GATEWAY["2. TẦNG GIAO TIẾP API (FastAPI - Port 8000)"]
        Router_Auth["/api/v1/auth"]
        Router_Users["/api/v1/users"]
        Router_Docs["/api/v1/documents"]
        Router_Chat["/api/v1/chat"]
        Router_Conv["/api/v1/conversations"]
        Router_Supp["/api/v1/support"]
        Router_Ana["/api/v1/analytics"]
    end

    subgraph SERVICE_LAYER["3. TẦNG NGHIỆP VỤ (Service Layer)"]
        S_Auth["AuthService"]
        S_User["UserService"]
        S_Doc["DocumentService"]
        S_Conv["ConversationService"]
        S_Supp["SupportService"]
        S_Ana["AnalyticsService (Pandas)"]
    end

    subgraph AI_RAG_LAYER["4. TẦNG TRÍ TUỆ NHÂN TẠO & RAG (AI Core)"]
        RAG_Sys["RAGSystem Orchestrator"]
        LC_Chain["LangChain LCEL Pipeline"]
        Gemini_Chat["ChatGoogleGenerativeAI (gemini-2.5-flash)"]
        Gemini_Embed["GoogleGenerativeAIEmbeddings (gemini-embedding-001)"]
        LangSmith_Trace["LangSmith Tracing (jobmatch-vn)"]
    end

    subgraph STORAGE_LAYER["5. TẦNG LƯU TRỮ CHUYÊN BIỆT"]
        PG_DB[("PostgreSQL 16 (Dữ liệu có cấu trúc)")]
        MinIO_Store[("MinIO Object Storage (File gốc PDF/DOCX)")]
        FAISS_Store[("FAISS Vector Store (storage/faiss)")]
    end

    FRONTEND_LAYER -->|REST API / JWT Bearer| API_GATEWAY
    API_GATEWAY --> SERVICE_LAYER
    S_Doc -->|Extract & Ingest| Gemini_Embed
    Gemini_Embed -->|Add Vectors| FAISS_Store
    S_Doc -->|Store File| MinIO_Store
    S_Conv --> RAG_Sys
    RAG_Sys -->|1. Semantic Search| FAISS_Store
    RAG_Sys -->|2. Context + Prompt| LC_Chain
    LC_Chain -->|3. Generate Answer| Gemini_Chat
    LC_Chain -.->|Trace Runs| LangSmith_Trace
    SERVICE_LAYER --> PG_DB
```

---

## IV. DATABASE ERD (LƯỢC ĐỒ CƠ SỞ DỮ LIỆU)

```mermaid
erDiagram
    users ||--o{ documents : "uploads"
    users ||--o{ conversations : "participates"
    users ||--o{ support_tickets : "creates_as_customer"
    users ||--o{ support_tickets : "assigned_as_staff"
    
    documents ||--o{ document_chunks : "contains (cascade delete)"
    
    conversations ||--o{ chat_history : "records (cascade delete)"
    conversations ||--o{ support_tickets : "escalates (cascade delete)"

    users {
        uuid id PK
        string full_name
        string email UK
        string hashed_password "Argon2id"
        enum role "ADMIN, CUSTOMER, SUPPORT_STAFF"
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    documents {
        uuid id PK
        string filename
        string original_filename
        string object_key UK "MinIO path"
        string bucket_name
        string file_type "pdf, docx, txt, web"
        bigint file_size
        string file_hash "SHA-256 deduplication"
        enum source_type "UPLOAD, WEB"
        string source_url
        string category
        text content_summary
        enum processing_status "PENDING, PROCESSING, COMPLETED, FAILED, DELETING"
        text error_message
        uuid uploaded_by FK
        timestamp upload_date
        timestamp updated_at
    }

    document_chunks {
        uuid id PK
        uuid document_id FK
        int chunk_index
        text content
        string faiss_vector_id "Map FAISS Index"
        int token_count
        timestamp created_at
    }

    conversations {
        uuid id PK
        uuid customer_id FK
        string title
        enum status "ACTIVE, WAITING, IN_PROGRESS, RESOLVED, CLOSED"
        timestamp created_at
        timestamp updated_at
    }

    chat_history {
        uuid id PK
        uuid conversation_id FK
        enum sender_type "CUSTOMER, AI, STAFF"
        text message
        boolean is_fallback "Đánh dấu fallback"
        timestamp created_at
    }

    support_tickets {
        uuid id PK
        uuid conversation_id FK
        uuid customer_id FK
        uuid assigned_staff_id FK
        string subject
        text description
        enum status "WAITING, IN_PROGRESS, RESOLVED"
        timestamp created_at
        timestamp updated_at
        timestamp resolved_at
    }

    system_settings {
        int id PK
        string setting_key UK
        text setting_value
        string description
        timestamp updated_at
    }
```

---

## V. LUỒNG XỬ LÝ RAG & HUMAN HANDOFF

```mermaid
sequenceDiagram
    autonumber
    actor Customer as Khách Hàng
    participant FE as Streamlit UI
    participant API as FastAPI Backend
    participant FAISS as FAISS Vector Store
    participant Gemini as Google Gemini 2.5 Flash
    participant DB as PostgreSQL
    actor Staff as Nhân Viên CSKH

    Customer->>FE: Nhập câu hỏi thắc mắc
    FE->>API: POST /api/v1/chat (JWT + message)
    API->>DB: Lưu tin nhắn khách hàng (chat_history)
    API->>DB: Lấy 6 tin nhắn gần nhất làm context
    API->>FAISS: Truy vấn tương đồng (Embedding câu hỏi)
    
    alt Không tìm thấy chunks hoặc Score < 0.65 (Early Fallback)
        FAISS-->>API: 0 chunks phù hợp
        API->>DB: Cập nhật hội thoại sang WAITING
        API->>DB: Tự động tạo SupportTicket (status=WAITING)
        API-->>FE: Phản hồi thông báo đã chuyển tiếp sang nhân viên (is_fallback=True)
    else Tìm thấy Context đạt ngưỡng
        FAISS-->>API: Trả về Top-K chunks + Score
        API->>Gemini: Gửi Prompt: CONTEXT + LỊCH SỬ + CÂU HỎI
        Gemini-->>API: Trả về RAGOutput (answer, is_fallback, confidence_score)
        
        alt Gemini xác nhận thiếu thông tin (is_fallback=True)
            API->>DB: Cập nhật hội thoại WAITING & Tạo SupportTicket
            API-->>FE: Trả lời kèm thông báo chuyển tiếp nhân viên
        else Trả lời thành công (is_fallback=False)
            API->>DB: Lưu phản hồi AI (is_fallback=False)
            API-->>FE: Trả lời khách hàng kèm Nguồn trích dẫn (sources)
        end
    end

    opt Khi có Support Ticket phát sinh
        Staff->>API: GET /api/v1/support/tickets (Xem danh sách chờ)
        Staff->>API: POST /api/v1/support/tickets/{id}/assign (Nhận xử lý)
        Staff->>API: POST /api/v1/support/tickets/{id}/reply (Gửi câu trả lời)
        API->>DB: Lưu tin nhắn nhân viên (sender_type=STAFF)
        FE->>Customer: Khách hàng nhận phản hồi trực tiếp từ nhân viên
        Staff->>API: PATCH /api/v1/support/tickets/{id}/status (Hoàn tất RESOLVED)
    end
```

---

## VI. CẤU TRÚC THƯ MỤC PROJECT

```
Chatbot/
├── .env.example                     # Mẫu biến môi trường đầy đủ
├── .gitignore                       # Danh sách file loại trừ Git
├── docker-compose.yml               # Cấu hình triển khai 4 containers (DB, MinIO, Backend, Frontend)
├── README.md                        # Toàn bộ tài liệu kỹ thuật và hướng dẫn
├── storage/
│   └── faiss/                       # Thư mục lưu trữ vector index FAISS cục bộ
│       └── .gitkeep
│
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   │   └── 001_initial_database_schema.py   # Migration khởi tạo 7 bảng
│   │   ├── env.py                               # Async migration runner
│   │   └── script.py.mako
│   ├── alembic.ini                              # Cấu hình Alembic CLI
│   ├── Dockerfile                               # Multi-stage Dockerfile cho Backend
│   ├── requirements.txt                         # Danh sách thư viện Backend
│   ├── scripts/
│   │   ├── __init__.py
│   │   └── seed_data.py                         # Script khởi tạo tài khoản mẫu (Admin, Staff, Customer)
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_auth_security.py                # Kiểm thử Argon2id & JWT token
│   │   ├── test_data_ingestion.py               # Kiểm thử DataLoader, TextChunker, Anti-SSRF
│   │   ├── test_rag_core.py                     # Kiểm thử FAISS scoring, RAG prompt & Early Fallback
│   │   └── test_api_endpoints.py                # Kiểm thử Analytics formula & Support lifecycle
│   └── app/
│       ├── __init__.py
│       ├── main.py                              # FastAPI Lifespan, CORS, Exception Handlers
│       ├── api/
│       │   └── v1/
│       │       ├── router.py                    # Main Router v1
│       │       └── endpoints/
│       │           ├── auth.py                  # POST /register, POST /login, GET /me
│       │           ├── users.py                 # GET /users, POST /users, PATCH /users/{id}
│       │           ├── documents.py             # POST /upload, POST /scrape, GET /documents, DELETE
│       │           ├── chat.py                  # POST /chat (RAG + Fallback)
│       │           ├── conversations.py         # GET, POST, PATCH /conversations
│       │           ├── support.py               # GET, POST, PATCH /support/tickets
│       │           └── analytics.py             # GET /analytics (Pandas KPIs)
│       ├── core/
│       │   ├── config.py                        # Pydantic Settings v2 & LangSmith mapping
│       │   ├── security.py                      # Argon2id hasher & JWT encoder/decoder
│       │   ├── dependencies.py                  # DB Injection & Role-Based Access Control (RBAC)
│       │   └── exceptions.py                    # Custom AppException & JSON Handlers
│       ├── db/
│       │   ├── base.py                          # SQLAlchemy 2.0 DeclarativeBase
│       │   └── database.py                      # Async Engine & Sessionmaker
│       ├── models/
│       │   ├── enums.py                         # UserRole, DocumentStatus, TicketStatus,...
│       │   ├── user.py, document.py, chunk.py, conversation.py, chat_history.py, support_ticket.py, system_setting.py
│       │   └── __init__.py
│       ├── repositories/
│       │   ├── base.py                          # Generic Async CRUD Repository
│       │   ├── user_repository.py, document_repository.py, chunk_repository.py
│       │   ├── conversation_repository.py, chat_history_repository.py, ticket_repository.py
│       │   └── __init__.py
│       ├── schemas/
│       │   ├── auth.py, token.py, user.py, document.py, chat.py, conversation.py, support.py, analytics.py
│       │   └── __init__.py
│       ├── services/
│       │   ├── auth_service.py, user_service.py, document_service.py
│       │   ├── conversation_service.py, support_service.py, analytics_service.py
│       │   └── __init__.py
│       ├── storage/
│       │   ├── minio_storage.py                 # MinIO Client (Upload, Download, Presigned URL)
│       │   └── __init__.py
│       └── ai/
│           ├── loaders/
│           │   ├── data_loader.py               # PyMuPDF, docx, txt, text cleaning, sha256
│           │   └── web_scraper.py               # BeautifulSoup4, Anti-SSRF, URL validation
│           ├── chunking/
│           │   └── text_chunker.py              # LangChain RecursiveCharacterTextSplitter
│           ├── embeddings/
│           │   └── embedding_service.py         # GoogleGenerativeAIEmbeddings (gemini-embedding-001)
│           ├── vectorstore/
│           │   └── faiss_store.py               # FAISS index persistence, scoring calibration
│           ├── chains/
│           │   ├── prompt_templates.py          # Customer Support System Prompt & RAGOutput
│           │   └── rag_chain.py                 # LangChain LCEL + gemini-2.5-flash
│           └── rag_system.py                    # RAG Orchestrator & Two-stage Fallback Decision
│
└── frontend/
    ├── Dockerfile                               # Streamlit Dockerfile
    ├── requirements.txt                         # Dependencies frontend
    ├── app.py                                   # Entrypoint Streamlit & Authentication router
    ├── services/
    │   ├── api_client.py                        # HTTPX Client gọi Backend API
    │   └── __init__.py
    └── pages/
        ├── customer_chat.py                     # Giao diện Chat Khách hàng + Nguồn tài liệu
        ├── admin_dashboard.py                   # Bảng điều khiển Admin (Tài liệu, User, Biểu đồ)
        ├── support_dashboard.py                 # Bảng điều khiển CSKH (Xử lý Ticket, Chat)
        └── __init__.py
```

---

## VII. HƯỚNG DẪN CÀI ĐẶT VÀ TRIỂN KHAI

### Cách 1: Triển khai nhanh với Docker Compose (Khuyên dùng)

Chỉ cần một lệnh duy nhất để khởi động toàn bộ 4 dịch vụ:

1. **Chuẩn bị file cấu hình**:
   ```bash
   cp .env.example .env
   ```
   *Mở file `.env` và điền `GOOGLE_API_KEY` của bạn.*

2. **Khởi chạy hệ thống**:
   ```bash
   docker compose up -d --build
   ```

3. **Khởi tạo tài khoản mẫu (Seed data)**:
   ```bash
   docker compose exec backend python scripts/seed_data.py
   ```

4. **Truy cập ứng dụng**:
   - **Giao diện người dùng (Streamlit Frontend)**: [http://localhost:8501](http://localhost:8501)
   - **Tài liệu API tương tác (FastAPI Swagger UI)**: [http://localhost:8000/docs](http://localhost:8000/docs)
   - **Bảng điều khiển MinIO Web Console**: [http://localhost:9001](http://localhost:9001) (User: `minioadmin` / Pass: `minioadmin123`)

---

### Cách 2: Chạy trực tiếp trên máy cục bộ (Local Development)

#### Yêu cầu:
- Python 3.11.x
- PostgreSQL 16 (chạy tại port 5432)
- MinIO (chạy tại port 9000)

#### Bước 1: Cài đặt Dependencies
```bash
# Cài đặt thư viện Backend
pip install -r backend/requirements.txt

# Cài đặt thư viện Frontend
pip install -r frontend/requirements.txt
```

#### Bước 2: Cấu hình Môi trường
Tạo file `.env` tại thư mục gốc từ `.env.example`:
```env
GOOGLE_API_KEY=AIzaSy...your_gemini_api_key...
DATABASE_URL=postgresql+asyncpg://postgres:postgres_password@localhost:5432/ai_customer_support
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin123
```

#### Bước 3: Di chuyển cơ sở dữ liệu (Alembic Migration)
```bash
cd backend
alembic upgrade head
python scripts/seed_data.py
cd ..
```

#### Bước 4: Khởi chạy Backend FastAPI
```bash
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

#### Bước 5: Khởi chạy Frontend Streamlit (Mở terminal mới)
```bash
cd frontend
streamlit run app.py --server.port=8501
```

---

## VIII. DANH SÁCH TÀI KHOẢN MẪU ĐỂ DEMO

Sau khi chạy `seed_data.py`, bạn có thể đăng nhập ngay với 3 tài khoản demo ứng với 3 vai trò:

| Vai trò | Email đăng nhập | Mật khẩu mặc định | Giao diện tương ứng |
| :--- | :--- | :--- | :--- |
| **Quản Trị Viên (Admin)** | `admin@example.com` | `Admin@123456` | Toàn quyền: Admin Dashboard, Chat, Support, Demo Switcher |
| **Nhân Viên CSKH (Staff)**| `staff@example.com` | `Staff@123456` | Support Staff Dashboard: Tiếp nhận và giải quyết Tickets |
| **Khách Hàng (Customer)** | `customer@example.com` | `Customer@123456` | Customer Chat UI: Hỏi đáp với RAG AI Agent |

---

## IX. KỊCH BẢN DEMO BẢO VỆ ĐỒ ÁN (DEMO SCRIPT)

Dưới đây là kịch bản chuẩn từng bước để trình bày và bảo vệ đồ án trước Giảng viên / Hội đồng:

### Bước 1: Đăng nhập Quản Trị Viên & Khám phá Analytics
1. Đăng nhập bằng tài khoản `admin@example.com` / `Admin@123456`.
2. Mở tab **Tổng Quan & Phân Tích (Analytics)**:
   - Trình bày các thẻ KPI: Tổng tin nhắn, Tổng cuộc hội thoại, Tỷ lệ Fallback, Tỷ lệ AI thành công.
   - Giới thiệu biểu đồ tròn (Pie Chart) và biểu đồ cột theo ngày (Bar Chart) được tính toán tự động bằng **Pandas** và render bằng **Matplotlib**.

### Bước 2: Nạp tri thức vào Knowledge Base (Data Ingestion)
1. Mở tab **Quản Lý Tri Thức (Knowledge Base)**.
2. Tải lên một file PDF/DOCX (ví dụ: Chính sách hoàn tiền, quy định bảo hành).
3. Hệ thống lưu file gốc vào **MinIO**, băm **SHA-256** chống trùng lặp, chia đoạn văn bản bằng **RecursiveCharacterTextSplitter**, vector hóa qua **Gemini Embedding** và lập chỉ mục trong **FAISS**.
4. Demo tính năng cào FAQ từ Website: Nhập một link FAQ công khai -> Xem nội dung được bóc tách và lọc rác bằng **BeautifulSoup4** với cơ chế bảo vệ **Anti-SSRF**.

### Bước 3: Khách hàng trò chuyện và Trích dẫn nguồn tài liệu
1. Dùng thanh điều hướng bên Sidebar, chuyển sang giao diện **Customer Chat Interface** (hoặc đăng nhập bằng `customer@example.com`).
2. Đặt câu hỏi đúng trọng tâm tài liệu vừa nạp (ví dụ: *"Thời hạn đổi trả hàng là bao nhiêu ngày?"*).
3. **Quan sát kết quả**:
   - AI Agent trả lời lịch sự bằng tiếng Việt.
   - Hộp mở rộng `📚 Nguồn tài liệu tham khảo`: Hiển thị tên file gốc, đoạn số mấy, trích dẫn văn bản và điểm tương đồng `Similarity Score`.

### Bước 4: Demo kịch bản Fallback & Chuyển tiếp nhân viên (Human Handoff)
1. Đặt một câu hỏi **không hề có** trong tài liệu (ví dụ: *"Công ty có bán vé máy bay đi sao Hỏa không?"*).
2. **Quan sát cơ chế Fallback kích hoạt**:
   - Retrieval nhận diện điểm tương đồng dưới ngưỡng `0.65` -> Không gọi LLM (Early Fallback).
   - Giao diện hiển thị cảnh báo: *"⚠️ Hệ thống chưa tìm thấy thông tin phù hợp. Yêu cầu của bạn đã được chuyển đến nhân viên chăm sóc khách hàng."*
   - Phiên hội thoại tự động chuyển trạng thái `WAITING` và tạo một **Support Ticket**.

### Bước 5: Nhân viên CSKH tiếp nhận và xử lý Ticket
1. Chuyển sang giao diện **Support Staff Dashboard** (hoặc đăng nhập bằng `staff@example.com`).
2. Trong danh sách hàng đợi `WAITING`, ticket mới tạo từ câu hỏi trên xuất hiện ngay lập tức.
3. Nhấn vào ticket để xem:
   - Toàn bộ ngữ cảnh cuộc trò chuyện trước đó giữa Khách hàng và AI.
4. Nhấn **"🤝 Tiếp nhận xử lý Ticket"** -> Trạng thái đổi sang `IN_PROGRESS`.
5. Nhập câu trả lời trực tiếp cho khách hàng (ví dụ: *"Dạ chào bạn, hiện công ty chưa kinh doanh dịch vụ này ạ..."*) -> Nhấn **Gửi phản hồi**.
6. Quay lại màn hình Khách hàng: Tin nhắn của Nhân viên xuất hiện với avatar `👨‍💼 [Nhân viên CSKH]`.
7. Nhân viên nhấn **"✅ Hoàn tất & Đóng yêu cầu"** -> Ticket chuyển sang `RESOLVED`.

---

## X. KIỂM THỬ TỰ ĐỘNG (AUTOMATED TESTING)

Toàn bộ logic nghiệp vụ, bảo mật, RAG và Ingestion đều được bao phủ bởi **Pytest**:

```bash
# Chạy toàn bộ 18 bài test kiểm thử tự động
python -m pytest backend/tests/ -o asyncio_mode=auto -v
```

### Danh mục bài kiểm thử:
1. `test_auth_security.py`:
   - `test_argon2_password_hashing`: Kiểm tra tính toàn vẹn và chống trích xuất của thuật toán Argon2id.
   - `test_jwt_token_lifecycle`: Kiểm tra cấp phát, giải mã và hết hạn JWT token.
   - `test_invalid_jwt_token`: Kiểm tra từ chối token giả mạo hoặc sai định dạng.
2. `test_data_ingestion.py`:
   - `test_data_loader_clean_text`: Kiểm tra làm sạch ký tự vô nghĩa và chuẩn hóa khoảng trắng bằng Regex.
   - `test_data_loader_sha256`: Kiểm tra mã băm SHA-256 chống tải file trùng lặp.
   - `test_data_loader_empty_content`: Kiểm tra chặn file rỗng.
   - `test_text_chunker_basic`: Kiểm tra phân đoạn văn bản bảo toàn ranh giới câu.
   - `test_text_chunker_overlap_validation`: Kiểm tra ràng buộc overlap < chunk_size.
   - `test_web_scraper_ssrf_protection`: Kiểm tra chặn đứng các IP nội bộ, loopback và metadata IP.
3. `test_rag_core.py`:
   - `test_rag_output_schema`: Kiểm tra tính hợp lệ của Pydantic Structured Output.
   - `test_rag_output_fallback_schema`: Kiểm tra cấu trúc fallback.
   - `test_rag_prompt_formatting`: Kiểm tra định dạng prompt 4 thành phần (System, Context, History, Question).
   - `test_faiss_similarity_score_conversion`: Kiểm tra công thức chuyển đổi L2 distance sang Similarity Score [0.0, 1.0].
   - `test_history_context_builder`: Kiểm tra gom cụm 6 tin nhắn gần nhất.
   - `test_rag_system_early_fallback`: Kiểm tra tự động chuyển Fallback khi không có chunk đạt ngưỡng.
4. `test_api_endpoints.py`:
   - `test_analytics_calculation_formulas`: Kiểm tra công thức tính Fallback Rate và Success Rate bằng Pandas.
   - `test_conversation_status_transitions`: Kiểm tra trạng thái hội thoại.
   - `test_ticket_status_workflow`: Kiểm tra vòng đời Ticket (WAITING → IN_PROGRESS → RESOLVED).

**Kết quả:** `18 passed in 2.41s (100% Passed)`.

---

## XI. TÀI LIỆU API & TỔNG KẾT BẢO VỆ

- **Swagger UI Interactive**: `http://localhost:8000/docs`
- **ReDoc Documentation**: `http://localhost:8000/redoc`

Đồ án đáp ứng đầy đủ và vượt trội các yêu cầu môn học:
- ✅ **Clean Code & SOLID Principles**: Phân tách rõ ràng giữa Router, Service, Repository, DB và AI Core.
- ✅ **Google Gemini API**: Tích hợp chuẩn qua `langchain-google-genai` với `gemini-2.5-flash` và `gemini-embedding-001`.
- ✅ **Không Hardcode**: Toàn bộ cấu hình nạp từ biến môi trường qua Pydantic Settings.
- ✅ **Đầy đủ Demo thực tế**: Chạy trực quan với Streamlit, quản lý file qua MinIO, vector qua FAISS, và database qua PostgreSQL.

