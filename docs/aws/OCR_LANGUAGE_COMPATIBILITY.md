# Multilingual OCR Language Compatibility Matrix (`docs/aws/OCR_LANGUAGE_COMPATIBILITY.md`)

**Assessment Date:** 2026-12-19  
**Source Basis:** Official Amazon Textract documentation (`docs.aws.amazon.com/textract`) + direct dataset script observations from [DATASET_REGISTER.md](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/docs/DATASET_REGISTER.md).  
**Status:** Preliminary compatibility analysis only — **zero documents uploaded to AWS; zero chargeable OCR calls made**. Final provider selection requires Phase 3A benchmarking against the 25 approved records.

---

## 1. Official Amazon Textract Support by API Category
- **Category 1 (English only):** `AnalyzeDocument – Queries`, `AnalyzeExpense`, `AnalyzeID`, and handwriting recognition.
- **Category 2 (en, fr, de, it, pt, es):** `AnalyzeDocument – Forms` (key-value pairs).
- **Category 3 (40+ languages, includes *Hindi*):** `DetectDocumentText`, `Tables`, `Signatures`, `Layout` — **does NOT list Tamil, Kannada, Marathi, Telugu, or Bengali**.

## 2. Dataset Language & Provider Compatibility Matrix

| Language | Script | Dataset Presence (25 PNGs) | Textract `DetectText`/Tables/Layout | Textract `Forms`/Queries | Recommended Primary / Fallback | Phase 3A Benchmark Needed? |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| **English** | Latin | All 5 states (bilingual labels; TN Sale Deed English-only) | **Supported** (`$0.0015`/pg raw; `$0.015`/pg tables) | Forms: Yes; Queries: Yes | **Local Tesseract** first; **Textract** selective fallback | Yes |
| **Tamil** | Tamil | `TN` (4 bilingual docs) | **Not supported** | **Not supported** | **Tesseract (`tam+eng`)** / **PaddleOCR** / **Bedrock Nova Lite vision** | Yes |
| **Kannada** | Kannada | `KA` (5 bilingual docs) | **Not supported** | **Not supported** | **Tesseract (`kan+eng`)** / **PaddleOCR** / **Bedrock Nova Lite vision** | Yes |
| **Marathi** | Devanagari | `MH` (**2 Marathi-only bodies**: `7/12`, `Form 8A`; 3 bilingual) | **Not explicitly listed** *(Hindi shares Devanagari — untested)* | **Not supported** | **Tesseract (`mar+eng`)** / **PaddleOCR** / **Bedrock Nova Lite vision** | **Critical** |
| **Telugu** | Telugu | `TG` (5 bilingual; `Sethwar` aged/handwritten style) | **Not supported** | **Not supported** | **Tesseract (`tel+eng`)** / **PaddleOCR** / **Bedrock Nova Lite vision** | **Critical** |
| **Bengali** | Bengali | `WB` (**1 Bengali-only body**: `Sale Deed`; 4 bilingual) | **Not supported** | **Not supported** | **Tesseract (`ben+eng`)** / **PaddleOCR** / **Bedrock Nova Lite vision** | **Critical** |

## 3. Architectural Takeaway (`DEC-004`)
Amazon Textract **cannot** serve as the sole OCR engine for BhoomiSetu's 5-state dataset. Phase 3A must benchmark a **hybrid OCR pipeline behind an `OCRProvider` adapter**:
1. **Tesseract 5** with Indic language packs (`eng`, `tam`, `kan`, `mar`, `tel`, `ben`) — free, local, offline.
2. **PaddleOCR** — strong table/layout and multilingual support (verify Indic language pack quality locally).
3. **Amazon Textract** — selective fallback solely for English/Latin printed forms & table layouts where local OCR underperforms.
4. **Multimodal Vision LLM (Bedrock Nova Lite / Pro)** — high-value benchmark candidate for Marathi-only, Bengali-only, and aged/handwritten `Sethwar` records (subject to cost caps).
