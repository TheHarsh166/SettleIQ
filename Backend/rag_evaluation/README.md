# SettleIQ Synthetic RAG Evaluation Dataset & Methodology

> **Important**: All documents in `policies/` are **SYNTHETIC TEST POLICIES** created solely to evaluate SettleIQ's RAG ingestion, pgvector retrieval, and Gemini QA pipeline. They are **not** official PayU, PayPal, or banking policies.

---

## 1. Files Included
- `policies/SYNTHETIC_Payment_Settlement_Policy_v1.0.pdf` (`SYN-POL-SETTLEMENT-001`, v1.0, `SETTLEMENT`, 3 pages, 3 chunks)
- `policies/SYNTHETIC_Refund_and_Cancellation_Policy_v1.0.pdf` (`SYN-POL-REFUND-001`, v1.0, `REFUND`, 3 pages, 3 chunks)
- `policies/SYNTHETIC_Transaction_Exception_Policy_v1.0.pdf` (`SYN-POL-EXCEPTION-001`, v1.0, `EXCEPTION`, 3 pages, 3 chunks)
- `dataset.json`: 50 ground-truth questions with expected answers, document IDs, filenames, page numbers, sections, verbatim evidence snippets, and categories.
- `dataset.csv`: Human-readable CSV export of the 50 ground-truth questions.
- `generate_dataset.py`: Reproducible generator script that builds the 3 PDFs using PyMuPDF and verifies compatibility with `extract_pages_from_pdf()` and `split_pages_into_chunks()`.

---

## 2. Question Distribution (50 Total)
| Category | Count | Description |
|---|---:|---|
| `direct_factual` | 18 | Single-fact lookups across all 3 policies (6 per document) |
| `multi_condition` | 10 | Questions with conditional thresholds, cut-off times, or status interactions |
| `paraphrased` | 8 | Reworded operational questions testing semantic retrieval beyond exact keyword match |
| `multi_section` | 6 | Questions requiring synthesis across multiple sections/pages of a policy |
| `insufficient_information` | 8 | Out-of-scope questions whose answers do not exist in any of the 3 policies |

---

## 3. Relevance Definition & Evaluation Methodology
- **Retrieval Relevance**: A retrieved chunk is considered **relevant** if its `document_name` matches `expected_document_name` AND its `page_number` is in `expected_page_numbers`.
- **Retrieval Metrics** (computed over the 42 answerable queries; the 8 `insufficient_information` queries evaluate abstention/thresholding):
  - **Recall@K** (`K = 1, 3, 5`): Fraction of valid answerable queries where at least one relevant chunk appears in the top `K` results from `search_policy_chunks()`.
  - **MRR (Mean Reciprocal Rank)**: Mean of `1 / rank` of the first relevant chunk across valid answerable queries (`0` if none in top `K`).
- **Answer Evaluation Metrics** (`answer_policy_question()`):
  - **Citation Correctness**: Deterministic check that `sources` is non-empty for answerable queries and matches `expected_document_name` and `expected_page_numbers` (and `sources == []` with `grounded == False` for `insufficient_information` queries).
  - **Answer Faithfulness & Unsupported Claim Detection**: Evaluated via human review comparing generated answers against `expected_answer` and `expected_evidence` (never treating LLM self-evaluation as objective ground truth).

---

## 4. How to Upload the Policies Using the Existing Application

### Option A: Via the Policy Assistant UI
1. Open the SettleIQ frontend **Policy Assistant** page (local or deployed).
2. Upload each PDF from `Backend/rag_evaluation/policies/` with its matching `document_type`:
   - `SYNTHETIC_Payment_Settlement_Policy_v1.0.pdf` → `SETTLEMENT`
   - `SYNTHETIC_Refund_and_Cancellation_Policy_v1.0.pdf` → `REFUND`
   - `SYNTHETIC_Transaction_Exception_Policy_v1.0.pdf` → `EXCEPTION`

### Option B: Via `POST /api/v1/policies/upload` (curl / PowerShell)
```powershell
curl.exe -X POST "https://settleiq-gjby.onrender.com/api/v1/policies/upload" `
  -F "file=@Backend/rag_evaluation/policies/SYNTHETIC_Payment_Settlement_Policy_v1.0.pdf;type=application/pdf" `
  -F "document_type=SETTLEMENT"

curl.exe -X POST "https://settleiq-gjby.onrender.com/api/v1/policies/upload" `
  -F "file=@Backend/rag_evaluation/policies/SYNTHETIC_Refund_and_Cancellation_Policy_v1.0.pdf;type=application/pdf" `
  -F "document_type=REFUND"

curl.exe -X POST "https://settleiq-gjby.onrender.com/api/v1/policies/upload" `
  -F "file=@Backend/rag_evaluation/policies/SYNTHETIC_Transaction_Exception_Policy_v1.0.pdf;type=application/pdf" `
  -F "document_type=EXCEPTION"
```
*(Use `http://127.0.0.1:8000/api/v1/policies/upload` if uploading to a local FastAPI server.)*

---

## 5. How to Verify Uploaded Records, Chunks, and Embeddings in Neon
1. **Via API**:
   - `GET /api/v1/policies` should return `total: 3`, each with `processing_status: "COMPLETED"` and `page_count: 3`.
2. **Via SQL in Neon Console (SQL Editor)**:
   ```sql
   SELECT id, document_name, document_type, page_count, processing_status
   FROM payment_policies
   ORDER BY created_at DESC;

   SELECT p.document_name, COUNT(c.id) AS chunk_count,
          COUNT(c.embedding) AS embedded_chunks
   FROM payment_policies p
   JOIN policy_chunks c ON c.payment_policy_id = p.id
   GROUP BY p.document_name;
   ```
   Each policy should show `chunk_count = 3` and `embedded_chunks = 3` (768-dimensional vectors).
