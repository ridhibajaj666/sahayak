# 🏡 Sahayak — AI-Powered Rural Document Verification

> **सहायक** (Sahayak) — *one who assists*

An AI-powered assistant that processes and verifies handwritten Indian land documents to help bridge the rural credit gap. Built entirely for local, offline execution — no external LLM dependencies.

---

## The Problem

India's agricultural economy depends on millions of smallholder farmers who need credit for seeds, equipment, and sustenance between harvests. Banks require land ownership documents (खसरा/खतौनी) as collateral, but:

- **Documents are handwritten** in regional Indic scripts (Devanagari, Bengali, Tamil, etc.)
- **Records are decades old**, often faded, stained, or partially damaged
- **Manual verification** is slow, error-prone, and expensive
- **Tampering and forgery** are common concerns
- **Rural bank branches** lack sophisticated verification tools

This creates a **rural credit gap** — genuine farmers are denied loans because their legitimate documents cannot be efficiently verified.

## The Solution

Sahayak is a **3-layer AI pipeline** that automates document verification:

| Layer | Function | Components |
|-------|----------|------------|
| **Layer 1** | Preprocessing & OCR | Image enhancement, deskewing, binarization → Tesseract OCR with Indic language support |
| **Layer 2** | Field Extraction & Validation | Regex + heuristic field extraction → Schema normalization → Cross-field validation |
| **Layer 3** | Tampering Detection | ELA analysis, noise analysis, edge detection → Confidence heatmap generation |

The pipeline produces a **verdict** (APPROVED / SUSPICIOUS / REJECTED) with a confidence score, along with detailed audit trails for regulatory compliance.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                        Frontend (HTML/JS)                     │
│                     http://localhost:8000                      │
└──────────────┬───────────────────────────────┬───────────────┘
               │           REST API            │
┌──────────────▼───────────────────────────────▼───────────────┐
│                     FastAPI Backend                            │
│                                                               │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │  Layer 1: Preprocessing & OCR                           │  │
│  │  ┌──────────────┐  ┌───────────┐  ┌──────────────────┐  │  │
│  │  │ Preprocessor  │→│ OCR Engine│→│ Language Detect    │  │  │
│  │  └──────────────┘  └───────────┘  └──────────────────┘  │  │
│  └─────────────────────────────────────────────────────────┘  │
│                              │                                │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │  Layer 2: Field Extraction & Verification               │  │
│  │  ┌────────────────┐ ┌────────────┐ ┌──────────────────┐ │  │
│  │  │Field Extractor  │→│ Normalizer │→│   Validator      │ │  │
│  │  └────────────────┘ └────────────┘ └──────────────────┘ │  │
│  └─────────────────────────────────────────────────────────┘  │
│                              │                                │
│  ┌─────────────────────────────────────────────────────────┐  │
│  │  Layer 3: Tampering Detection                           │  │
│  │  ┌────────────────────┐  ┌────────────────────────────┐ │  │
│  │  │ Tampering Detector  │→│  Heatmap Generator         │ │  │
│  │  └────────────────────┘  └────────────────────────────┘ │  │
│  └─────────────────────────────────────────────────────────┘  │
│                              │                                │
│  ┌───────────────────────────▼─────────────────────────────┐  │
│  │  Verdict Engine: APPROVED / SUSPICIOUS / REJECTED       │  │
│  │  + Audit Logger                                         │  │
│  └─────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

---

## Prerequisites

### Python 3.10+

Download from [python.org](https://www.python.org/downloads/) or use your system package manager.

### Tesseract OCR 5.x

Sahayak uses Tesseract for OCR. You **must** install it separately along with Indic language packs.

#### Windows Installation

1. **Download** the installer from the [UB-Mannheim Tesseract wiki](https://github.com/UB-Mannheim/tesseract/wiki).
2. **Run the installer**. During installation:
   - Choose the install directory (default: `C:\Program Files\Tesseract-OCR`)
   - **Important:** Expand *"Additional script data"* and *"Additional language data"* and select the Indic languages you need:
     - Hindi (`hin`)
     - Marathi (`mar`)
     - Bengali (`ben`)
     - Tamil (`tam`)
     - Telugu (`tel`)
     - Kannada (`kan`)
     - Gujarati (`guj`)
     - Punjabi (`pan`)
     - Malayalam (`mal`)
     - Odia (`ori`)
3. **Add Tesseract to your system PATH**:
   - Open *System Properties → Environment Variables*
   - Under *System Variables*, find `Path` and click *Edit*
   - Add: `C:\Program Files\Tesseract-OCR`
4. **Verify** by opening a **new** terminal:
   ```bash
   tesseract --version
   tesseract --list-langs
   ```

#### Linux (Debian/Ubuntu)

```bash
sudo apt update
sudo apt install tesseract-ocr
# Install Indic language packs
sudo apt install tesseract-ocr-hin tesseract-ocr-mar tesseract-ocr-ben \
                 tesseract-ocr-tam tesseract-ocr-tel tesseract-ocr-kan \
                 tesseract-ocr-guj tesseract-ocr-pan tesseract-ocr-mal
```

#### macOS (Homebrew)

```bash
brew install tesseract
brew install tesseract-lang   # installs all language packs
```

---

## Quick Start

```bash
# 1. Clone or navigate to the project
cd sahayak

# 2. Run the setup & verification script
python setup.py

# 3. Install Python dependencies
cd backend
pip install -r requirements.txt

# 4. Start the server
uvicorn main:app --reload --port 8000
```

Then open **http://localhost:8000** in your browser.

---

## API Documentation

Once the server is running, interactive API docs are available at:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Serve frontend |
| `GET` | `/api/health` | Health check — Tesseract status, languages, system readiness |
| `GET` | `/api/languages` | List supported languages |
| `POST` | `/api/process` | **Full pipeline** — OCR + extraction + validation + tampering → verdict |
| `POST` | `/api/ocr` | OCR only — preprocessing + text extraction |
| `POST` | `/api/tampering` | Tampering detection only — ELA + heatmap |
| `GET` | `/api/audit/{document_id}` | Get audit trail for a specific document |
| `GET` | `/api/audits` | List all audit summaries |

### `POST /api/process`

**Request:**
- `file` (form-data, required): Image file (PNG, JPG, JPEG, TIFF, BMP)
- `language` (query, optional): Language code (`hin`, `eng`, `mar`, etc.) or `auto` (default)
- `document_type` (query, optional): Document type or `auto` (default)

**Response:**
```json
{
  "document_id": "uuid",
  "filename": "document.jpg",
  "language": "hin",
  "document_type": "khasra",
  "ocr": {
    "raw_text": "...",
    "confidence": 78.5,
    "structured_data": {}
  },
  "fields": [...],
  "validation": {
    "score": 85,
    "errors": [],
    "warnings": []
  },
  "tampering": {
    "tampering_score": 12.5,
    "analyses": [...]
  },
  "heatmap_url": "/results/uuid_heatmap.png",
  "verdict": "APPROVED",
  "verdict_confidence": 82.3,
  "processing_steps": [...],
  "total_duration": 3.45,
  "processed_at": "2026-06-22T19:00:00Z"
}
```

### `POST /api/ocr`

**Request:**
- `file` (form-data, required): Image file
- `language` (query, optional): Language code or `auto`

**Response:**
```json
{
  "raw_text": "extracted text...",
  "confidence": 78.5,
  "language": "hin",
  "structured_data": {}
}
```

### `POST /api/tampering`

**Request:**
- `file` (form-data, required): Image file

**Response:**
```json
{
  "tampering_score": 12.5,
  "analyses": [...],
  "heatmap_url": "/results/uuid_heatmap.png"
}
```

### `GET /api/health`

**Response:**
```json
{
  "status": "healthy",
  "tesseract_installed": true,
  "tesseract_version": "tesseract 5.3.0",
  "tesseract_languages": ["eng", "hin", "mar"],
  "supported_languages": ["hin", "mar", "ben", "tam", "tel", "kan", "guj", "pan", "mal", "ori", "eng"],
  "timestamp": "2026-06-22T19:00:00Z"
}
```

---

## Supported Languages

| Code | Language | Script |
|------|----------|--------|
| `hin` | Hindi | Devanagari |
| `mar` | Marathi | Devanagari |
| `ben` | Bengali | Bengali |
| `tam` | Tamil | Tamil |
| `tel` | Telugu | Telugu |
| `kan` | Kannada | Kannada |
| `guj` | Gujarati | Gujarati |
| `pan` | Punjabi | Gurmukhi |
| `mal` | Malayalam | Malayalam |
| `ori` | Odia | Odia |
| `san` | Sanskrit | Devanagari |
| `urd` | Urdu | Nastaliq |
| `eng` | English | Latin |

---

## Project Structure

```
sahayak/
├── README.md                   # This file
├── setup.py                    # Setup & verification script
│
├── backend/
│   ├── main.py                 # FastAPI application (entry point)
│   ├── config.py               # Configuration & constants
│   ├── requirements.txt        # Python dependencies
│   │
│   ├── models/
│   │   ├── schemas.py          # Pydantic data models (LandRecord, ExtractedField)
│   │   └── responses.py        # API response models
│   │
│   ├── pipeline/
│   │   ├── preprocessor.py     # Image preprocessing (deskew, denoise, binarize)
│   │   ├── ocr_engine.py       # Tesseract OCR wrapper
│   │   ├── field_extractor.py  # Regex/heuristic field extraction
│   │   ├── schema_normalizer.py# Field normalization across languages
│   │   ├── validator.py        # Cross-field validation rules
│   │   ├── tampering_detector.py # ELA, noise, edge analysis
│   │   ├── heatmap_generator.py  # Tampering heatmap visualization
│   │   └── audit_logger.py     # Audit trail logging
│   │
│   ├── utils/
│   │   └── language_detect.py  # Script/language detection
│   │
│   ├── uploads/                # Uploaded documents (auto-created)
│   ├── results/                # Generated heatmaps & outputs (auto-created)
│   └── audit_logs/             # Audit trail JSON files (auto-created)
│
└── frontend/
    ├── index.html              # Main UI
    ├── style.css               # Styles
    └── app.js                  # Frontend logic
```

---

## How It Works

### Layer 1 — Preprocessing & OCR

1. **Image Enhancement:** The uploaded document image is preprocessed to improve OCR accuracy:
   - Grayscale conversion
   - Adaptive thresholding and binarization
   - Noise removal (morphological operations)
   - Deskewing (correcting rotated scans)
   - Contrast enhancement (CLAHE)

2. **Language Detection:** If set to `auto`, a quick OCR pass identifies the dominant script (Devanagari, Bengali, Tamil, etc.) using Unicode range analysis.

3. **OCR Extraction:** Tesseract runs in the detected language mode, producing both raw text and structured data with word-level confidence scores.

### Layer 2 — Field Extraction & Verification

1. **Field Extraction:** Regex patterns and heuristics (tuned per language) identify key fields:
   - Khasra/Khatauni numbers
   - Village, Tehsil, District names
   - Owner name, Father's name
   - Area (bigha, acre, hectare)
   - Crop type, season

2. **Schema Normalization:** Extracted fields are normalized to a standard schema — transliterating units, standardizing date formats, and mapping regional field labels.

3. **Validation:** Cross-field consistency checks flag anomalies:
   - Required field presence
   - Area value sanity (within known district ranges)
   - Name format validation
   - Duplicate detection

### Layer 3 — Tampering Detection

1. **Error Level Analysis (ELA):** Re-compresses the image at a known quality and measures pixel differences. Tampered regions show different error levels.

2. **Noise Analysis:** Examines noise distribution across image blocks. Spliced regions often have inconsistent noise patterns.

3. **Edge Consistency:** Detects unnatural edge artifacts around text or stamps that might indicate digital manipulation.

4. **Heatmap Generation:** Produces a visual overlay highlighting suspicious regions for human review.

### Verdict Computation

The three layers produce scores that are combined into a final verdict:

| Condition | Verdict |
|-----------|---------|
| Tampering score > 60% | **REJECTED** |
| Tampering score > 30% OR Validation score < 50% | **SUSPICIOUS** |
| Otherwise | **APPROVED** |

Verdict confidence = weighted average: 40% validation + 30% OCR confidence + 30% inverse-tampering.

---

## Limitations & Future Work

### Current Limitations

- **OCR Accuracy:** Handwritten text recognition is inherently less accurate than printed text. Very old or damaged documents may produce low confidence scores.
- **Language Coverage:** Tesseract's Indic script models are trained on printed text; handwriting support varies by language.
- **Tampering Detection:** Statistical methods (ELA, noise analysis) work best on digital forgeries. Physical alterations (erasing, overwriting) are harder to detect without specialized imaging.
- **No ML Training:** The current pipeline uses rule-based extraction and statistical analysis. Future versions may incorporate fine-tuned ML models.

### Planned Improvements

- [ ] Fine-tuned Devanagari handwriting recognition model
- [ ] ML-based field extraction (named entity recognition for Indic text)
- [ ] Document classification (auto-detect khasra vs khatauni vs registry)
- [ ] Blockchain-backed audit trails
- [ ] Batch processing mode for bulk verification
- [ ] Mobile-responsive frontend with camera capture
- [ ] Integration with government land record databases (DigiLocker, Bhulekh)
- [ ] Multi-page document support

---

## License

This project is licensed under the **MIT License**.

```
MIT License

Copyright (c) 2026 Sahayak Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
