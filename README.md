# Clinical Guideline QA System

A FastAPI-based question-answering system that retrieves evidence-based answers from clinical guidelines using BM25 keyword retrieval and safety guardrails.

## Features

✨ **Evidence-Based Retrieval** - BM25 keyword search over section-aware guideline chunks
🔒 **Safety Guardrails** - Detects unsafe medical queries and emergency situations  
📄 **Smart Text Simplification** - Converts complex medical terminology to simple language  
🎯 **Citation Support** - Returns source chunks with relevant passages  
⚡ **Fast API** - Built with FastAPI for high-performance async endpoints  

## Project Structure

```
clinical_guideline_QA/
├── app/
│   ├── main.py                    # FastAPI application entry point
│   ├── api/
│   │   ├── ask.py                # Question answering endpoint
│   │   ├── health.py             # Health check endpoint
│   │   ├── ingest.py             # Guideline ingestion
│   │   ├── process.py            # Text processing
│   │   ├── embed.py              # Embedding generation
│   │   └── __init__.py
│   ├── core/
│   │   ├── config.py             # Configuration settings
│   │   ├── safety.py             # Safety checks & guardrails
│   │   └── __init__.py
│   ├── schemas/
│   │   ├── ask.py                # Request/response models
│   │   ├── ingest.py             # Ingestion models
│   │   └── __init__.py
│   └── services/
│       ├── retriever.py          # BM25 guideline retrieval
│       ├── chunker.py            # Text chunking
│       ├── cleaner.py            # Text cleaning
│       ├── embedder.py           # Embedding generation
│       ├── parser.py             # Document parsing
│       └── __init__.py
├── data/
│   ├── raw_guidelines/           # Original documents
│   ├── processed/                # Cleaned text
│   ├── chunks/                   # Text chunks
│   ├── embeddings/               # Vector embeddings + metadata
│   └── faiss_index/              # FAISS vector indices
├── frontend/
│   └── index.html                # Interactive web UI
├── tests/                        # Test suite (19 tests)
│   ├── test_chunking.py
│   ├── test_embedding.py
│   ├── test_ingest.py
│   ├── test_main.py
│   ├── test_retriever.py
│   └── test_safety.py
├── requirements.txt              # Python dependencies
├── .gitignore                    # Git ignore rules
├── .env.example                  # Environment template
└── README.md                     # This file
```

## Installation

### Prerequisites
- Python 3.10+
- pip or conda
- **Ollama** (for LLM-based answer generation) - Optional but recommended

### Setup

1. **Clone the repository:**
```bash
git clone https://github.com/YOUR_USERNAME/clinical-guideline-QA.git
cd clinical-guideline-QA
```

2. **Create a virtual environment:**
```bash
python -m venv venv
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate
```

3. **Install dependencies:**
```bash
pip install -r requirements.txt
```

4. **Configure environment:**
```bash
cp .env.example .env
# Edit .env with your settings
```

### Answer generation

Set `GEMINI_API_KEY` to enable Google Gemini. If no key is configured, the app
uses local guideline text extraction as a safe fallback.

### Serverless deployment

The project includes `api/index.py` and `vercel.json` for FastAPI deployment.
Set `GEMINI_API_KEY` and `GEMINI_MODEL` in the hosting provider environment.
The deployed bundle intentionally excludes PyTorch, Transformers,
Sentence-Transformers, FAISS, pandas, and Streamlit to stay below serverless
size limits. The `/api/ask` path uses BM25 ranking over the included guideline
metadata.

## Usage

### Start the API Server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

Access the interactive API docs at: `http://localhost:8001/docs`

### Run Tests

```bash
pytest tests/ -v
```

All tests should pass with `pytest tests/ -v`.

### Access the Web Interface

Open the mobile-friendly UI at `http://localhost:8001/ui` on the same machine.

To test from Android or iPhone on the same Wi-Fi network, open `http://<your-computer-ip>:8001/ui` in the mobile browser.

If you want to use the Streamlit UI instead, set `API_BASE_URL` to the backend address before running Streamlit.

Example:

```bash
set API_BASE_URL=http://<your-computer-ip>:8001
streamlit run streamlit_app.py
```

For a true native Android/iOS app, this backend still needs a separate mobile front end such as Flutter or React Native.

## API Endpoints

### Health Check
```
GET /health
```
Response: `{"status": "ok"}`

### Ask Question
```
POST /api/ask
Content-Type: application/json

{
  "question": "What is the first-line treatment for hypertension?",
  "mode": "simple"
}
```

`mode` is optional and accepts `simple` (the default) or `technical`. Simple mode
uses everyday language; technical mode uses concise clinical terminology. Both
modes are prompted to use only retrieved guideline context and cite its source
sections. The UI provides the same choice above the question field.

Response:
```json
{
  "question": "What is the first-line treatment for hypertension?",
  "answer": "For high blood pressure treatment: [answer with guideline section citations]",
  "citations": [
    {
      "source": "Clinical Guidelines",
      "section": "Section 1",
      "text": "[relevant excerpt]"
    }
  ],
  "status": "success",
  "fallback_used": false,
  "mode_used": "simple"
}
```

If Gemini is unavailable or fails, the API returns a direct extract from retrieved
guideline text with `fallback_used: true`; server logs include the provider error
and status code when available. The UI labels these answers as direct guideline
excerpts.

To try both modes locally, start the API with the command under **Start the API
Server**, open `http://localhost:8001/ui`, and select **Simple** or **Technical**
before submitting a question. Without `GEMINI_API_KEY`, answers use the labeled
extractive fallback. Run `pytest tests/ -v` to test the API contracts and fallback.

### Ingest Guideline
```
POST /api/ingest
Content-Type: multipart/form-data
```

### Generate Embeddings
```
POST /api/embed/{filename}
```

### Process Extracted Text
```
POST /api/process/{filename}
```

Both `{filename}` values are generated by the preceding workflow steps, for
example `guideline.txt` for processing and `guideline_chunks.json` for
embedding. Configure `MAX_UPLOAD_BYTES` and `CORS_ORIGINS` in the environment
to change the upload limit and allowed browser origins.

## Technical Stack

- **Backend**: FastAPI, Uvicorn
- **Search**: BM25 keyword retrieval over section-aware guideline chunks
- **Embeddings**: Sentence-Transformers (all-MiniLM-L6-v2)
- **Data Processing**: NumPy, scikit-learn
- **Safety**: Custom medical query detection
- **Testing**: pytest
- **Frontend**: HTML5, Tailwind CSS, Vanilla JavaScript

## Key Components

### Guideline Retrieval
- **Search**: BM25 keyword ranking over guideline chunk metadata
- **Chunk metadata**: Each chunk retains its topic/section heading

### Safety Guardrails
- Emergency detection (chest pain, choking, etc.)
- Unsupported diagnosis prevention
- Medical-only query validation

### Text Simplification
- Medical terminology → layman's terms
- Automatic abbreviation expansion
- Enhanced readability

## Testing

The project includes comprehensive tests:
- ✅ Text chunking and metadata
- ✅ Embedding generation
- ✅ Guideline ingestion
- ✅ API endpoints
- ✅ Retrieval ranking
- ✅ Safety checks

Run tests with coverage:
```bash
pytest tests/ -v --cov=app
```

## Environment Variables

Create a `.env` file:
```
APP_NAME=Clinical Guideline QA System
APP_VERSION=1.0.0
DEBUG=True
FAISS_INDEX_PATH=data/faiss_index
EMBEDDINGS_PATH=data/embeddings
```

## Deployment

### Docker (Optional)
```bash
docker build -t clinical-qa .
docker run -p 8000:8000 clinical-qa
```

### Production
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For issues and questions:
- Open an issue on GitHub
- Check existing issues for solutions
- Provide detailed reproduction steps

## Roadmap

- [ ] Multi-language support
- [ ] PDF upload support
- [ ] Advanced query understanding
- [ ] User feedback loop
- [ ] Analytics dashboard
