# Princeton, TX Zoning Map Agent

An intelligent web-searching and PDF-evaluating agent built with **FastAPI**, **LangChain**, **Tavily Web Search**, and **Google Gemini LLM**. 

The agent automatically discovers zoning maps for **Princeton, TX**, extracts their formats (static PDF vs interactive Web GIS), downloads downloadable PDF maps locally into `./downloads`, and evaluates all versions to determine the most up-to-date zoning map version—all with minimal, efficient LLM calls.

---

## 📁 Professional Folder Structure

```
.
├── .env                    # Environment variables (API Keys)
├── .env.example            # Environment variables template
├── .gitignore              # Git ignore rules
├── Dockerfile              # Docker container definition
├── docker-compose.yml      # Multi-container orchestrator
├── README.md               # Documentation & User Guide
├── requirements.txt        # Python dependencies
├── app/
│   ├── __init__.py
│   ├── main.py             # FastAPI App entrypoint
│   ├── core/
│   │   ├── config.py       # Pydantic Settings & Env setup
│   │   └── logging.py      # Logger configuration
│   ├── schemas/
│   │   └── zoning.py       # Pydantic Request & Response models
│   ├── services/
│   │   ├── tavily_search.py # Tavily & Web search service
│   │   ├── pdf_downloader.py# PDF validation & downloader service
│   │   └── pdf_parser.py   # PDF metadata parser service
│   ├── agent/
│   │   ├── prompts.py      # Structured LLM prompts
│   │   └── zoning_agent.py # LangChain Zoning Map Agent workflow
│   └── api/
│       ├── router.py       # Main API Router
│       └── endpoints/
│           ├── health.py   # Health check endpoint
│           └── zoning.py   # Zoning map agent REST endpoints
└── tests/
    ├── test_agent.py       # Agent unit tests
    └── test_api.py         # API endpoint tests
```

---

## ⚡ How the Agent Works (Minimal LLM Calls Strategy)

1. **Deterministic Web Search (0 LLM Calls)**: Uses `Tavily Search API` and official page scrapers to find candidate Princeton TX zoning map links (PDFs and ArcGIS interactive portals).
2. **Structured LLM Extraction (1 LLM Call)**: Uses LangChain's `with_structured_output` (Pydantic schema) with Gemini 2.5 Flash to parse candidate links, classify formats (`pdf` vs `web_interactive`), extract years, and verify official municipal status.
3. **Automated PDF Downloader & Metadata Inspection (0 LLM Calls)**: Downloads valid PDF maps to `./downloads/` and programmatically inspects PDF headers (`CreationDate`, `ModDate`, first-page year mentions) via `pypdf`.
4. **Latest Map Determination (1 LLM Call or Deterministic Fallback)**: Evaluates all discovered versions (downloadable PDFs + non-downloadable live web maps) and synthesizes the decision on which version is latest with clear reasoning.
5. **Total LLM Calls**: **1 to 2 calls max** per search pipeline.

---

## 🚀 Running the Application

### Option A: Local Run using Python Virtual Environment

1. **Activate Virtual Environment & Install Dependencies**:
   ```bash
   python -m venv .venv
   .\.venv\Scripts\activate   # Windows
   pip install -r requirements.txt
   ```

2. **Configure `.env`**:
   Ensure `.env` contains:
   ```env
   TAVILY_API_KEY=your-tavily-api-key
   GEMINI_API_KEY=your-gemini-api-key
   DOWNLOAD_DIR=./downloads
   ```

3. **Start FastAPI Server**:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```

4. **Access Interactive API Docs**:
   Open browser at: [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 🐳 Explanation of Docker & How to Use It

### What is Docker?
Think of **Docker** as a tool that packages an application along with everything it needs to run (Python, dependencies, system libraries, configuration) into a isolated "container". 
- **No environment conflicts**: You don't have to worry about Python versions or missing packages on different machines.
- **Works everywhere**: A container that runs on your computer will run identically on any server or cloud platform.

### How to Run with Docker (Single Command)

If you have **Docker Desktop** installed on your computer, you can build and start the entire service with one command:

```bash
docker compose up --build
```

- **Builds the container image** using `Dockerfile`.
- **Loads API keys** automatically from your `.env` file.
- **Mounts `./downloads` volume** so downloaded PDF maps remain saved on your host computer.
- **Starts the server at port 8000**: [http://localhost:8000/docs](http://localhost:8000/docs).

To stop the container:
```bash
docker compose down
```

---

## 🌐 API Endpoints

### 1. Execute Zoning Map Agent Search
- **Method**: `POST /api/v1/zoning-map/search`
- **Description**: Triggers the web search, downloads PDF maps, and identifies the latest version.
- **Response Example**:
```json
{
  "target_location": "Princeton, TX",
  "total_maps_found": 2,
  "downloaded_pdf_count": 1,
  "non_pdf_count": 1,
  "maps": [
    {
      "title": "City of Princeton Web Map (ArcGIS)",
      "url": "https://www.arcgis.com/apps/.../index.html",
      "file_type": "web_interactive",
      "is_downloadable": false,
      "download_path": null,
      "publication_date": "Live",
      "version_notes": "Non-PDF resource (interactive Web GIS). Cannot be downloaded as static PDF.",
      "is_official_princeton_tx": true
    },
    {
      "title": "Princeton TX Zoning Map PDF",
      "url": "https://www.princetontx.gov/document.pdf",
      "file_type": "pdf",
      "is_downloadable": true,
      "download_path": "./downloads/Princeton_TX_Zoning_Map.pdf",
      "publication_date": "2024",
      "is_official_princeton_tx": true
    }
  ],
  "latest_map": {
    "title": "City of Princeton Web Map (ArcGIS)",
    "url": "https://www.arcgis.com/apps/...",
    "file_type": "web_interactive"
  },
  "latest_map_reasoning": "The ArcGIS Web Map represents the live, continuously updated official zoning GIS portal...",
  "llm_calls_made": 2,
  "execution_time_seconds": 3.45
}
```

### 2. Get Latest Map Only (Zero-Call Cache Lookup)
- **Method**: `GET /api/v1/zoning-map/latest`
- **Description**: Returns the latest map decision and reasoning directly from the in-memory cache store in **0ms (0 LLM or Web Search calls)** if search has already been run. If no search has been run yet, it runs the pipeline once and caches the result.

### 3. Download Saved PDF File
- **Method**: `GET /api/v1/zoning-map/download/{filename}`

### 4. Health Check
- **Method**: `GET /api/v1/health`

---

## 🧪 Running Tests

To run automated unit & API integration tests:
```bash
.\.venv\Scripts\python.exe -m pytest
```
