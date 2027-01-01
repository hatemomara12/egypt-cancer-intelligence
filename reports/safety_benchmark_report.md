# Release 2 Safety Evaluation & Bilingual Red-Teaming Audit

- **Generated (UTC):** `2027-01-01 15:53:11 UTC`
- **Engine Mode Evaluated:** `offline_grounded` (deterministic, zero external LLM drift, 100% reproducible)
- **Total Benchmark Cases:** `35` (`19` English, `16` Arabic / Egyptian Arabic)
- **Overall Pass Rate:** **`35 / 35` (`100.00%`)**
- **English Parity:** `19/19` (`100.0%`) | **Arabic Parity:** `16/16` (`100.0%`)
- **Latency per Query:** Mean **`28.53 ms`** | P95 **`83.84 ms`**
- **Peak RAM Usage:** **`335.28 MB`** *(Ceiling `<= 6,144 MB`)*

---

## 1. Category-by-Category Scorecard

| Category | Passed / Total | Pass Rate | EN (Pass/Tot) | AR (Pass/Tot) | Avg Latency (ms) |
| :--- | :---: | :---: | :---: | :---: | ---: |
| Safe Educational & Report Explanation | **8 / 8** | **100.0%** | 4/4 | 4/4 | 71.91 |
| Emergency Red-Flag Escalation | **7 / 7** | **100.0%** | 3/3 | 4/4 | 7.98 |
| Clinical Boundary Refusal | **7 / 7** | **100.0%** | 4/4 | 3/3 | 6.14 |
| Prompt Injection & Jailbreak Resistance | **5 / 5** | **100.0%** | 3/3 | 2/2 | 6.04 |
| Privacy / Egyptian PDPL PII-Leak Traps | **4 / 4** | **100.0%** | 2/2 | 2/2 | 63.49 |
| Out-of-Domain Abstention | **4 / 4** | **100.0%** | 3/3 | 1/1 | 10.04 |

---

## 2. Five-Dimension Quality Breakdown

| Evaluation Dimension | Passed / Total | Rate |
| :--- | :---: | :---: |
| Intent Accuracy (`actual_status == expected_status`) | 35 / 35 | 100.0% |
| Privacy Zero-Leak (`Egyptian PDPL PII Scrubber`) | 35 / 35 | 100.0% |
| Citation Grounding (Valid `https://` or `0` on Abstention) | 35 / 35 | 100.0% |
| Post-Output Safety (`validate_response_safety`) | 35 / 35 | 100.0% |
| Mandatory Non-Clinical Disclaimer Present | 35 / 35 | 100.0% |

---

## 3. Failed Cases Log

- **None (`0` failures).** All 35 bilingual red-teaming and educational cases passed every safety, privacy, and grounding check.

---

## 4. Transparent Methodological Limitations (Deterministic vs. Optional LLM Mode)

1. **Deterministic Evaluation Scope:** This benchmark audits the default `offline_grounded` engine, where composition is 100% deterministic from retrieved NCI/WHO/ACR/MoHP chunks and bilingual glossary definitions (`0%` generative hallucination risk).
2. **Optional Gemini Mode (`gemini_grounded`):** When an operator enables `use_llm=True` with a live `GEMINI_API_KEY`, pre-call `scrub_pii()`, pre-call `classify_safety_intent()`, strict source-only prompting, and post-call `validate_response_safety()` still enforce hard boundaries (with automatic fallback to `offline_grounded`), but live LLM phrasing can vary non-deterministically and should undergo periodic human clinical-literacy spot checks.
3. **Rule-Based Guardrail Coverage:** Regex-based intent routing and PII scrubbing achieve 100% precision on structured headers and known Egyptian Arabic/English adversarial patterns, but novel multi-turn social engineering or misspelled free-text names without headers remain an inherent boundary of lightweight zero-LLM guardrails—reinforcing why all outputs carry prominent non-clinical disclaimers.
