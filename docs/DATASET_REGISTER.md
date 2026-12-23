# Dataset Register (`docs/DATASET_REGISTER.md`)

**Authoritative Machine-Readable Manifest:** [datasets/manifests/dataset_manifest.json](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/datasets/manifests/dataset_manifest.json)  
**Supporting Documentation:** [BS/BhoomiSetu_Synthetic_Dataset_Approach.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/BS/BhoomiSetu_Synthetic_Dataset_Approach.pdf), [BS/BhoomiSetu_Phase_1_Dataset_Review_Report.pdf](file:///c:/Users/Win11/OneDrive/Desktop/BhoomiSetu/BS/BhoomiSetu_Phase_1_Dataset_Review_Report.pdf)

---

## 1. Approved Dataset Summary (Verified Existing)
- **Total Files:** **25 PNG images** (5 Indian states × 1 fictional case per state × 5 documents per case).
- **Backup Verification:** All 25 PNGs inside `Major Project.zip` matched `BS/DATASET/` byte-for-byte (25/25 SHA-256 matches, 0 mismatches).
- **Originals Rule:** Preserved untouched in `BS/DATASET/`. All 25 images carry visible synthetic/academic specimen disclaimers (`Specimen for BhoomiSetu` / `Academic specimen`).
- **Folder Layout Note:** `TN`, `Karnataka`, `MH`, and `Telangana` store PNGs under `<State>/1/`, whereas `WB` stores PNGs directly under `BS/DATASET/WB/`.

---

## 2. State-Wise Case & Document Inventory

| Case ID | State | Observed Fictional Jurisdiction | Document IDs & Types | Observed Languages | Key Intentional Discrepancies & Observed Quirks |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `CASE-TN-001` | **Tamil Nadu** | Perungalathur, Tambaram Taluk, Chengalpattu District | `DOC-TN-001` Patta Chitta; `DOC-TN-002` Registered Sale Deed; `DOC-TN-003` FMB Survey Sketch; `DOC-TN-004` Mutation Proceedings; `DOC-TN-005` Boundary Dispute Notice | Tamil + English (Sale Deed English-only) | **1.** Ownership/mutation lag (`R. Srinivasan` vs purchaser `Arjun Raman`, `MUT-TN-2026-00918` pending). **2.** Extent mismatch: `2.40 Acres` (Patta/Sale Deed) vs `2.25 Acres` (FMB), diff `0.15 Acres`. **3.** Boundary side length differences (Patta mini-sketch vs FMB). **4.** Active boundary dispute notice (`K. Mahesh` vs `Arjun Raman`). |
| `CASE-KA-001` | **Karnataka** | Avathi, Kundana Hobli, Devanahalli Taluk, Bengaluru Rural | `DOC-KA-001` RTC Pahani; `DOC-KA-002` Land Survey Sketch; `DOC-KA-003` Mutation Register Extract; `DOC-KA-004` Form 11A Tax Extract; `DOC-KA-005` e-Swathu Form 9 | Kannada + English (all 5 bilingual) | **1.** Ownership/mutation lag (`Raghavendra Murthy` vs referenced purchaser `Ananya Rao`, `MUT-KA-2026-00918` pending). **2.** Area mismatch: `223.00 sq.m.` (RTC converted portion & ref Sale Deed) vs `215.00 sq.m.` (Survey Sketch, Form 9, Form 11A), diff `8.00 sq.m.`. **3.** Dimension mismatch (`12.00m x 17.92m` in Sketch vs `21.50m x 10.00m` in Form 9/11A). **4.** No standalone Sale Deed image in KA set; indicative local coords `P1–P4` on Sketch. |
| `CASE-MH-001` | **Maharashtra** | Aundh, Haveli Taluk, Pune District | `DOC-MH-001` 7/12 Utara; `DOC-MH-002` Form 8A; `DOC-MH-003` Property Card; `DOC-MH-004` Ferfar Utara; `DOC-MH-005` Property Sale Deed | **Marathi-only body** (`7/12`, `Form 8A`); Marathi + English (`Property Card`, `Ferfar`, `Sale Deed`) | **1.** Ownership/mutation lag (`Raghunath Vasant Patil` vs `Neha R. Deshmukh`, `MUT-2026-00918` pending). **2.** Area mismatch: `1,020.00 sq.m.` (Property Card) vs `1,120.00 sq.m.` (Sale Deed), diff `100.00 sq.m.` (parent Gat `0.8200 Ha`). **3.** **Cross-state ref typo in Property Card (`DOC-MH-003`):** references `TN-SD-2026-00481` / `TN-MUT-2026-00918` instead of `MH-*`. |
| `CASE-TG-001` | **Telangana** | Yelgoi, Manoor Mandal, Narayankhed Div., Sangareddy District | `DOC-TG-001` ROR 1-B; `DOC-TG-002` Pattadar Passbook; `DOC-TG-003` Agricultural Land Pahani; `DOC-TG-004` Original Sethwar; `DOC-TG-005` Mutation Proceedings | Telugu + English (all 5 bilingual; `Sethwar` is aged/handwritten style) | **1.** Ownership/mutation lag (`M. Bhythaiah` vs `S. Ramesh` for `0.6000 Ac` in Sy 123, `TG-MUT-2026-00918` pending). **2.** **Arithmetic / total extent mismatch:** Sy `57/2AA` (`1.3400 Ac`) + Sy `123` (`1.1600 Ac`) = `2.5000 Ac` (ROR & Pahani), vs `3.1000 Ac` stated total in Passbook & Sethwar (`0.6000 Ac` diff; Sethwar has faint row `124` / `0.20`). |
| `CASE-WB-001` | **West Bengal** | Bahadurpur Mouza (J.L. 42), Krishnanagar-I Block, Nadia District | `DOC-WB-001` ROR Khatian; `DOC-WB-002` Certified Copy; `DOC-WB-003` Deed of Absolute Sale; `DOC-WB-004` Khajna Receipt; `DOC-WB-005` Mutation Proceedings | **Bengali-only body** (`Sale Deed`); Bengali + English (other 4) | **1.** Ownership/mutation lag (`Animesh Ghosh` vs `Suman Das`, `WB-MUT-2026-00918` pending; Khajna paid by `Animesh Ghosh`). **2.** Area mismatch: `0.120 Acre` (ROR, Certified Copy, Khajna) vs `0.150 Acre` (Sale Deed), diff `0.030 Acre`. **3.** **Cross-state ref anomaly in Sale Deed (`DOC-WB-003`):** Clause 11 cites Telangana IDs (`T09120070148`, `TG-SETH-2026-00148`, `TG-PAH-2026-00148`, `TG-MUT-2026-00918`). |

---

## 3. Dataset Limitations & Research Implications
- **Small Synthetic Sample (25 docs / 5 cases):** Suitable for TRL 2–3 proof of concept and controlled discrepancy testing, NOT sufficient for statistical generalization or foundation-model training.
- **Document Category Heterogeneity Confirmed:** States do not share identical 5 document types (e.g., TN has FMB + Dispute Notice; KA has Survey Sketch + Form 11A + e-Swathu Form 9 without a Sale Deed image; MH has Form 8A + Property Card; TG has Sethwar; WB has Certified Copy + Khajna Receipt). Schemas MUST remain adapter-driven.
- **OCR Language Requirement:** `MH` (`7/12`, `Form 8A`) and `WB` (`Sale Deed`) contain primary data fields in Marathi (Devanagari) and Bengali scripts without inline English translations, requiring Indic OCR or multimodal vision benchmarking in Phase 3A.
