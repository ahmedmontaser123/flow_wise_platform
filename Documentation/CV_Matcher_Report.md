# Report: `Prototyped_ATS/CV_Matcher.ipynb`

## 1. Overview

`CV_Matcher.ipynb` is a prototype of an **ATS / CV-to-job matching system**. It contains two different matching approaches:

1. **A deterministic rules-based engine** with an optional semantic layer — fully defined in **cell 1**, but **never actually called or executed** in the notebook.
2. **A simpler hybrid semantic engine** — defined and executed in **cell 3**, producing the only outputs in the notebook.

The notebook is a Colab notebook (metadata: `Python 3`, GPU `T4`), but the executed model is small and CPU-friendly. There are **5 cells**, one of which is empty, and **no markdown/documentation cells**.

| Cell | Type | Content | Executed? |
|---|---|---|---|
| 0 | Code | Example structured CV and job requirements | No outputs |
| 1 | Code | Complete rules-based ATS engine + semantic helpers | No outputs |
| 2 | Code | Raw job description and raw CV text | No outputs |
| 3 | Code | `HybridSemanticATSEngine` + demo run | Yes, 16 outputs |
| 4 | Code | Empty | No |

---

## 2. Packages used and why

There are no `pip install` cells. The notebook assumes the environment already has these packages.

### Standard library

| Package       | Where         | Why it is used                                                                                     |
| ------------- | ------------- | -------------------------------------------------------------------------------------------------- |
| `re`          | Cell 1        | Text normalization, splitting requirements, whole-word matching, PII redaction, whitespace cleanup |
| `json`        | Cells 1 and 3 | Loading config files, serializing the final report                                                 |
| `sys`         | Cell 1        | Printing a warning to `stderr` if the embedding model is unavailable                               |
| `dataclasses` | Cell 1        | Defining the `Criterion` result object                                                             |
| `argparse`    | Cell 1        | Imported but **never used**; apparently intended for a CLI that was not implemented                |
| `os`          | Cell 3        | Fallback download of the spaCy model via `os.system(...)`                                          |

### Third-party libraries

| Package                                           | Where         | Why it is used                                                                               |
| ------------------------------------------------- | ------------- | -------------------------------------------------------------------------------------------- |
| `sentence-transformers`                           | Cells 1 and 3 | Produces sentence/document embeddings using transformer bi-encoders                          |
| `spacy` + `en_core_web_sm`                        | Cell 3        | Lemmatization, lowercasing, stopword/punctuation removal before embedding                    |
| `scikit-learn`                                    | Cell 3        | `cosine_similarity` for whole-text and skill-vs-CV-chunk comparisons                         |
| `numpy`                                           | Cell 3        | `np.max(...)` to get the best matching CV chunk for each skill                               |
| `torch`                                           | Implicit      | Backend used by `sentence-transformers`                                                      |
| `huggingface_hub` / `transformers` / `tokenizers` | Implicit      | Model download and tokenization; the notebook output shows an unauthenticated HF Hub warning |
| Colab widget/tqdm libraries                       | Implicit      | Model-download progress bars shown in cell 3 outputs                                         |

### Embedding models referenced

| Model | Where | Characteristics |
|---|---|---|
| `intfloat/multilingual-e5-small` | Cell 1, `SentenceTransformerEmbedder` | Multilingual, CPU-friendly, requires a `"query: "` prefix. Intended for Arabic + English |
| `all-MiniLM-L6-v2` | Cell 3, executed engine | English-oriented, small and fast; standard max sequence length is 256 tokens |

**Important:** the executed cell uses `all-MiniLM-L6-v2`, while the more complete engine in cell 1 defaults to `multilingual-e5-small`. These are different models with different preprocessing requirements and similarity distributions.

---

## 3. Methodology

### 3.1 Input representation

The structured CV (`cv`) contains:

- Identity/contact fields: `full_name`, `email`, `phone`, `location`, `linkedin_url`
- `summary`
- `education`: list of dicts with `degree`, `University`, `field_of_study`, `graduation_year`
- `experience_level` and `experience_years`
- `skills`: list of strings
- `languages`: list of dicts with `language` and `proficiency`

The structured job (`job_req`) contains metadata (`title`, `company`, `description`) plus a `requirements` dict with different requirement formats:

- **Simple pair:** `["Mid-Level", True]` → value + required flag
- **Numeric range:** `{"min": 2, "max": 4, "required": True}`
- **List of pairs:** `[["Python", True], ["LangChain", True], ...]`
- **List of records:** `[{"degree": [...], "field_of_study": [...]}]`

The raw texts (`job_desc`, `cv_text`) are separate long strings used only by the executed semantic engine.

---

### 3.2 Rules-based methodology (cell 1)

The core flow is:

```text
Job requirements + structured CV
        ↓
Normalize keys and values
        ↓
For each job key, choose a rule type
        ↓
Produce one or more Criterion objects
        ↓
Separate required vs preferred
        ↓
Average each group → 0–100
        ↓
Weighted rules score
        ↓
Optional semantic score
        ↓
Final score = 0.70 × rules + 0.30 × semantic
```

#### Requirement formats and their evaluation

1. **Simple value / pair**
   - The CV value is compared against the requirement value.
   - For ordered fields, positions in an ordered list are compared.
   - For numbers, numeric comparison is used.
   - For text, acceptable alternatives are generated and whole-word matching is applied.

2. **Numeric range**
   - Below the minimum: score `0.5` if the gap is within `max(1, 20% of min)`, otherwise `0`.
   - Above the maximum: score `1.0` but add a note such as “above the requested range (overqualified?)”.

3. **Set rule** — list of pairs, e.g., skills
   - Every required element must exist in the CV list.
   - Matching is **exact after normalization**.
   - Alternative names can be supplied as a nested list, but there is no synonym/fuzzy matching.

4. **Record rule** — list of dicts, e.g., education or languages
   - The first key in each requirement dict is used as the identifier (`language`, `degree`).
   - The engine tries all CV entries, picks the best identifier match, then compares the remaining fields against that same entry.
   - This prevents, for example, matching English proficiency to an Arabic language record.

#### Scoring values

Each criterion gets:

| Score | Meaning |
|---|---|
| `1.0` | Met |
| `0.5` | Near miss |
| `0.0` | Not met |
| `None` | Candidate did not provide the data |

For ordered fields such as experience level:

- `closest`: same level = `1.0`, adjacent level = `0.5`, otherwise `0`
- `at_least`: same or higher = `1.0`, one level lower = `0.5`
- `at_most`: same or lower = `1.0`, one level higher = `0.5`

For numbers:

- `equal`: exact match only
- `at_least`: candidate must be ≥ required
- `at_most`: candidate must be ≤ required
- Near miss = gap within `max(1, 20% of required)`

#### Aggregation

For each group:

```text
group_score = 100 × Σ(score or 0) / number_of_criteria
```

Then:

```text
rules_score = Σ(weight × group_score) / Σ(weight)
final_score = rules_score                      if semantic is unavailable
final_score = 0.70 × rules_score + 0.30 × semantic_score   otherwise
```

Default weights are **equal for required and preferred** (`W_REQUIRED = W_PREFERRED = 1`).

---

### 3.3 Semantic methodology (cell 1, defined but not executed)

The intended semantic path is:

1. Build a single text for the job:
   - Use `job["description"]` if present.
   - Otherwise build lines such as `Skills - required: Python, RAG; preferred: AWS`.

2. Build a single text for the CV:
   - Use `cv["cv_text"]` if present, after redaction.
   - Otherwise build lines from CV fields while excluding identity fields.

3. Redact PII:
   - Remove emails, links/LinkedIn, phone numbers with 9+ digits, and name parts.

4. Embed both texts using `SentenceTransformerEmbedder`.
5. Compute cosine similarity.
6. Map similarity to 0–100 using `sem_lo` and `sem_hi`.

The notebook defines a `calibrate()` helper for choosing `sem_lo` and `sem_hi` from labeled CVs, but it is not used.

**Important implementation detail:** in `ATS.match()`, the code computes `span = (sem_hi - sem_lo) or 1.0` but never uses it. The semantic score is simply:

```python
semantic = raw_cos * 100
```

So the documented `sem_lo=0.70` / `sem_hi=0.90` calibration is currently dead logic.

---

### 3.4 Executed hybrid methodology (cell 3)

The only executed engine is `HybridSemanticATSEngine`. Its flow is:

```text
Raw CV text + raw job text + required skills list
                    ↓
        spaCy cleaning (lemma, lowercase,
        remove stopwords, punctuation, spaces, length ≤ 1)
                    ↓
        Embed cleaned CV and cleaned job
                    ↓
        Cosine similarity → overall score
                    ↓
        Split raw CV into lines/chunks
                    ↓
        Embed each skill name and each CV chunk
                    ↓
        Similarity matrix: skills × CV chunks
                    ↓
        For each skill:
          exact substring match OR semantic max ≥ 0.45
                    ↓
        Count mandatory skills found
                    ↓
        Final report
```

#### Step-by-step

1. **Load spaCy**
   - `spacy.load("en_core_web_sm")`
   - If missing, attempts `python -m spacy download en_core_web_sm` via `os.system`.

2. **Load the embedder**
   - `SentenceTransformer("all-MiniLM-L6-v2")`

3. **`clean_text`**
   - Lemmatizes tokens.
   - Lowercases.
   - Removes stopwords, punctuation, whitespace, and tokens of length ≤ 1.
   - Joins tokens with spaces.

4. **Whole-text similarity**
   - Embeds cleaned CV and cleaned job description.
   - Computes `cosine_similarity(job_emb, cv_emb)`.
   - This becomes `overall_semantic_similarity_score`.

5. **Skill-level matching**
   - Extracts skill names from `req_skills_list`, e.g. `job_req["requirements"]["skills"]`.
   - Embeds each skill name.
   - Splits the **raw CV text by newline** into chunks and embeds each chunk.
   - Computes a `skills × chunks` cosine similarity matrix.
   - For each skill:
     - **Exact match:** skill string appears in cleaned CV or raw CV.
     - **Semantic match:** best similarity against any CV chunk ≥ `0.45`.
     - `is_found = is_exact or is_semantic`.
     - `confidence_score = 1.0` if exact, otherwise the best similarity score.
     - `match_type = "Exact Match"`, `"Semantic Match"`, or `"Not Found"`.

6. **Mandatory counting**
   - Counts how many `is_mandatory=True` skills were found.
   - Preferred skills are reported individually but do not affect an aggregate score.

7. **Quality label**
   - `≥ 0.50` → `"Strong Match"`
   - `≥ 0.30` → `"Moderate Match"`
   - otherwise → `"Weak Match"`

The executed cell only uses the **skills** requirement. It ignores education, experience, location, languages, and all other job requirements from `job_req`.

---

## 4. All functions defined in the notebook

### 4.1 Helper functions (cell 1)

| Function | Purpose |
|---|---|
| `norm(s)` | Lowercases text, removes symbols except `+ # . -`, collapses whitespace, strips trailing dots |
| `lower_keys(d)` | Returns a copy of a dict with first-level keys lowercased |
| `is_pair(x)` | Checks whether `x` is `[value, True/False]` |
| `is_range(x)` | Checks whether `x` is a dict containing `min` and/or `max` (optionally `required`) |
| `pair(x)` | Splits `[value, required]`; treats non-pairs as preferred |
| `req_of(spec)` | Returns the required flag of a requirement; ranges default to `True` |
| `empty(v)` | Returns `True` for `None`, `""`, `[]`, or `{}` |
| `spec_empty(v)` | Checks whether HR left a requirement empty; ranges are never considered empty |
| `pretty(key)` | Converts `experience_level` → `Experience level` for display |
| `flat_strings(v)` | Recursively flattens nested dicts/lists/numbers into a list of strings |
| `alternatives(jval)` | Turns a text requirement into acceptable alternatives; removes “related field(s)” and splits on commas, “or”, and “/” |
| `idx(options, value)` | Finds the normalized position of a value inside an ordered options list |

### 4.2 `Criterion` dataclass (cell 1)

| Member | Purpose |
|---|---|
| `key` | Original job key, for grouping in the dashboard |
| `name` | Human-readable criterion name |
| `required` | Whether the criterion is required or preferred |
| `score` | `1.0`, `0.5`, `0.0`, or `None` |
| `detail` | Short explanation of the candidate value vs required value |
| `note` | Optional note, e.g. overqualified |
| `status` | Property returning `met`, `near_miss`, `not_met`, or `not_provided` |
| `as_dict()` | Converts the criterion to a JSON-ready dictionary |

### 4.3 Value and key evaluation (cell 1)

| Function | Purpose |
|---|---|
| `num_score(c, n, mode)` | Compares two numbers using `equal`, `at_least`, or `at_most`, including near-miss logic |
| `score_value(rk, jval, cvval, cfg)` | Compares one requirement value with one CV value; dispatches to ordered, numeric, or text matching |
| `eval_single(key, label, spec, cvval, cfg, rk=None)` | Evaluates one requirement, including numeric ranges, and returns a `Criterion` |
| `eval_set(key, items, cvval)` | Evaluates a list of required/preferred items, e.g. skills, using exact set membership |
| `eval_records(key, specs, cvval, cfg)` | Evaluates record-style requirements such as education and languages, matching each requirement to the best CV entry |
| `eval_key(key, spec, cv, cfg)` | Chooses the correct evaluation strategy for one job key; returns `None` for unsupported formats |
| `evaluate(job, cv, cfg)` | Main rules engine loop; returns `(criteria, unsupported_keys)` |

### 4.4 Semantic helpers (cell 1)

| Function/class | Purpose |
|---|---|
| `SentenceTransformerEmbedder(model="intfloat/multilingual-e5-small", prefix="query: ")` | Loads a sentence-transformers model and embeds texts with a prefix |
| `.embed(texts)` | Encodes a list of texts into normalized vectors and returns them as lists |
| `cosine(a, b)` | Manual cosine similarity implementation for two vectors |
| `redact(text, cv)` | Removes emails, links/LinkedIn, long phone numbers, and candidate name parts from raw text |
| `_flat_cv(v)` | Converts a CV value into a single string while skipping `EXCLUDE_TEXT` fields |
| `cv_to_text(cv)` | Builds the full CV text for embedding; uses `cv_text` after redaction if available |
| `_collect(spec)` | Collects `(text, required)` tuples from any job requirement format |
| `job_to_text(job)` | Builds the full job text for embedding; uses `description` as-is if available |

### 4.5 Aggregation and public API (cell 1)

| Function/class | Purpose |
|---|---|
| `_group(criteria)` | Summarizes a group into `{met, total, score}`; treats `None` as `0` in the average |
| `load_config(path=None)` | Builds configuration from defaults plus an optional JSON config file |
| `ATS(embedder="auto", config=None, sem_lo=0.70, sem_hi=0.90)` | Main system class; loads the embedder and configuration |
| `ATS._vec(text)` | Returns a cached embedding for a text |
| `ATS.match(job, cv, job_description_text=None, cv_text=None)` | Runs rules and semantic matching and returns a complete result dict |
| `calibrate(ats, job, labeled)` | Prints raw cosine similarities for labeled CVs so HR can choose `sem_lo` and `sem_hi` |
| `run_ats(job_data, cv_data_list, config_path=None, job_description_text=None, cv_text=None)` | Convenience wrapper for one or many CVs; returns one result or a list |

### 4.6 Executed engine (cell 3)

| Function | Purpose |
|---|---|
| `HybridSemanticATSEngine.__init__(semantic_model_name='all-MiniLM-L6-v2')` | Loads spaCy `en_core_web_sm` and the sentence-transformers model |
| `HybridSemanticATSEngine.clean_text(raw_text)` | Cleans text using spaCy lemmatization and stopword/punctuation filtering |
| `HybridSemanticATSEngine.evaluate(raw_cv_text, raw_job_text, req_skills_list, semantic_threshold=0.45)` | Performs whole-text semantic similarity, exact/semantic skill matching, mandatory counting, and report generation |

### 4.7 Constants and configuration (cell 1)

| Constant | Meaning |
|---|---|
| `LEVELS = ["Intern", "Junior", "Mid-Level", "Senior", "Lead"]` | Ordered experience levels |
| `DEGREES = ["Diploma", "Bachelor's", "Master's", "PhD"]` | Ordered academic degrees |
| `PROFICIENCY = ["Basic", "Intermediate", "Fluent", "Native"]` | Ordered language proficiency |
| `DEFAULT_ORDINALS` | Default ordered fields and comparison modes |
| `W_REQUIRED`, `W_PREFERRED` | Group weights inside the rules score; both `1` |
| `W_RULES`, `W_SEMANTIC` | Final weights; `0.70` and `0.30` |
| `IGNORED_KEYS` | `description`, `cv_text` are not treated as requirements |
| `EXCLUDE_TEXT` | Identity/noise fields excluded from embedding text |

### 4.8 Data objects created in the notebook

| Object | Cell | Purpose |
|---|---|---|
| `cv` | 0 | Structured example CV |
| `job_req` | 0 | Structured example job with `requirements` nested |
| `job_desc` | 2 | Full raw job advertisement |
| `cv_text` | 2 | Full raw CV text |
| `job_skills_requirements` | 3 | Extracted `job_req["requirements"]["skills"]` |
| `engine` | 3 | `HybridSemanticATSEngine` instance |
| `result` | 3 | Output report from the executed engine |

---

## 5. Executed results

The notebook output is:

```text
overall_semantic_similarity_score: 0.637
mandatory_skills_matched: 4 من أصل 11   ("4 out of 11")
match_quality: Strong Match
```

### Mandatory skills

| Skill | Match type | Confidence |
|---|---|---|
| Python | Exact Match | 1.0 |
| LLM architectures | Not Found | 0.4393 |
| Prompt Engineering | Not Found | 0.4308 |
| Context Allocation | Not Found | 0.2798 |
| RAG Pipelines | Exact Match | 1.0 |
| Vector Databases | Not Found | 0.3842 |
| Knowledge Graphs | Not Found | 0.3693 |
| LangChain | Exact Match | 1.0 |
| LangGraph | Semantic Match | 0.4674 |
| LlamaIndex | Not Found | 0.3332 |
| AI Governance & Compliance | Not Found | 0.3704 |

**Result: 4 of 11 mandatory skills found.** Three are genuine exact matches; **LangGraph is a borderline semantic match at `0.4674`**, just above the `0.45` threshold. The CV does not mention LangGraph, so this is likely a false positive caused by similarity to the LangChain/agentic lines in the CV.

### Preferred skills

None of the 9 preferred skills were found. Their best scores ranged from `0.2396` to `0.4142`, all below the threshold.

### Key observations from the result

- `"Vector Databases"` was not found even though the CV mentions **ChromaDB**, a vector database. The model has no synonym/ontology knowledge.
- `"Prompt Engineering"` was not found even though the CV discusses LLM/RAG systems. The phrase is genuinely absent from the raw CV, but related experience exists.
- `"LLM architectures"` scored `0.4393`, just below threshold.
- `"Python"` was found by substring matching.
- `"RAG Pipelines"` and `"LangChain"` were found by exact substring matching.
- The overall score of `0.637` and the mandatory ratio of `4/11` tell different stories. The `"Strong Match"` label is based **only** on the overall semantic score, not on the mandatory skill ratio.
- The report mixes English and Arabic (`"4 من أصل 11"`), which could complicate frontend/API consumption.

---

## 6. Supplementary cross-check: what the rules engine produces

I ran the cell 1 rules engine separately with `embedder=None` on the same example, passing `job_req["requirements"]`.

Result:

| Metric | Value |
|---|---|
| Final score | `16.9` |
| Rules score | `16.9` |
| Required met | `2 / 16` |
| Required score | `15.6` |
| Preferred met | `2 / 11` |
| Preferred score | `18.2` |

Matched items included location, Bachelor's degree, English language, and English proficiency. All 11 required skills were marked **not listed**, because `eval_set` requires exact normalized equality and the CV stores `"Python Programming"` rather than `"Python"`, `"RAG Pipelines"` is not in the structured `skills` list, and so on.

If the full `job_req` object is passed instead of `job_req["requirements"]`, the engine returns `0.0` and marks `requirements` as an unsupported key, because it expects a flat requirements dict.

This is a major inconsistency: the same CV/job pair receives **`63.7`** from the executed semantic demo and **`16.9`** from the structured rules engine. The two engines are not measuring the same thing, and neither is production-ready without reconciliation.

---

## 7. Findings and risks

### Critical

1. **Latent bug in `eval_records`**
   In the “no entry matches the identifier” branch, the call is:

   ```python
   eval_single(key, label, req_of(v), 0.0, f"no entry matches '{ident}'")
   ```

   The fifth positional argument should be `cfg`, not a detail string. If a candidate has language records but none matching the requested language, this will raise a `TypeError` when `score_value` tries `cfg["ordinals"]`.

2. **Input-shape mismatch**
   The sample job nests requirements under `"requirements"`, but `ATS.match()` and `run_ats()` expect the flat requirements dict. Passing the full job silently produces a meaningless result.

3. **`sem_lo` / `sem_hi` calibration is not applied**
   `ATS.match()` computes `span` but ignores it and uses `semantic = raw_cos * 100`. The documented calibration behavior does not exist.

4. **Exact skill matching is too strict**
   `eval_set` requires exact normalized string equality. `"Python"` does not match `"Python Programming"`; `"RAG Pipelines"` does not match `"RAG"`. This makes the rules engine report a strong CV as almost entirely missing required skills.

### High

5. **The executed semantic score is based on long, truncated text**
   `all-MiniLM-L6-v2` has a standard maximum sequence length of 256 tokens. The full job advertisement is much longer than that, so the overall similarity is likely computed from only the first portion of the text, which is largely company/culture description.

6. **Skill semantic matching uses arbitrary thresholds**
   The `0.45` threshold produces a false positive for `LangGraph` and near-misses for several other skills. There is no calibration and no margin between “related technology” and “same technology.”

7. **“Strong Match” ignores mandatory skill failures**
   A candidate missing 7 of 11 mandatory skills is labeled `"Strong Match"` because the whole-text cosine is `0.637`. Mandatory requirements should gate or strongly influence the quality label.

8. **Two engines, two models, two scales**
   The notebook defines an e5-based engine with 0–100 scores and a MiniLM-based engine with 0–1 scores. The executed report does not produce a final combined score. Integration will require choosing one architecture and one scale.

### Medium

9. **Required and preferred have equal weight**
   `W_REQUIRED = W_PREFERRED = 1`. In most ATS designs, mandatory requirements should carry more weight.

10. **Missing data is treated as zero**
    `_group` uses `sum(c.score or 0 ...)`, so `not_provided` fields reduce the score rather than being excluded or handled separately.

11. **PII handling is inconsistent**
    `redact()` exists in cell 1 but is not used by the executed cell 3. The notebook also hardcodes a real name, email, phone number, and LinkedIn URL.

12. **English-only spaCy pipeline and English-centric MiniLM**
    The cell 1 design mentions multilingual/Arabic support, but the executed pipeline uses `en_core_web_sm` and an English-oriented MiniLM model. Arabic CVs would be poorly handled.

13. **No tests or documentation**
    There are no markdown explanations, no unit tests, no dependency pinning, and no CLI despite the `argparse` import and the “CLI” section comment.

14. **`run_ats` reloads the embedding model on every call**
    Each call constructs a new `ATS`, which reloads the model. For batch screening this is expensive.

15. **`calibrate()` uses different text than `match()`**
    `calibrate()` uses `job_to_text` / `cv_to_text` from structured fields, while `match()` may use manually supplied `job_description_text` / `cv_text`. Calibration may not reflect production inputs.

### Low

16. `job_l` in `ATS.match()` is assigned but unused.
17. `description`/`title`/`company` are not ignored, so passing a full job object creates criteria for them.
18. Above-range numeric values are scored `1.0` with only a note, even if HR may consider them overqualified.
19. `alternatives()` splits on `/`, so `"AI/ML engineering"` becomes `"ai"` and `"ml engineering"`, which can cause broad matches.
20. Cell 4 is empty, and `CV_Examples.json` / `Jobs_Examples.json` are not loaded by the notebook.

---

## 8. Recommendations

### Functional fixes

1. **Choose one architecture**
   - Use the structured rules engine for hard requirements.
   - Use semantic matching as a supporting signal, not as the primary decision.
   - Remove or clearly separate the unused cell 1 demo code if it is not going to be called.

2. **Fix `eval_records`**
   Replace the broken call with the correct signature, e.g.:

   ```python
   eval_single(key, label, v, None, cfg, rk=k)
   ```

3. **Fix the input contract**
   - Either make `ATS.match()` accept the full job object and read `job["requirements"]`.
   - Or enforce that callers pass only `job["requirements"]`.
   - Add validation and a clear error message.

4. **Apply semantic calibration**
   Use `sem_lo` and `sem_hi` in `ATS.match()`:

   ```python
   semantic = max(0.0, min(100.0, (raw_cos - self.sem_lo) / span * 100))
   ```

   Then calibrate on labeled CVs.

5. **Improve skill matching**
   - Add aliases/synonyms: `Python` ↔ `Python Programming`, `ChromaDB` ↔ `Vector Databases`, `RAG` ↔ `RAG Pipelines`.
   - Use a skill ontology or embedding-based expansion.
   - Keep `LangChain` and `LangGraph` distinct; a generic threshold will confuse them.

### Semantic improvements

6. **Chunk the job description and CV properly**
   - Split the job into requirement-level chunks and the CV into sections.
   - Compute per-requirement best-match similarity instead of one cosine over a long document.
   - Avoid MiniLM truncation by chunking before embedding.

7. **Use the right model**
   - For Arabic/English CVs, use `multilingual-e5-small` or a stronger multilingual model.
   - Consider a cross-encoder reranker for final scoring.
   - Pin model revisions and cache them locally.

8. **Calibrate thresholds with real labeled data**
   Do not use hardcoded `0.45` / `0.50` / `0.30` values without measuring precision and recall on actual HR decisions.

### Scoring and reporting

9. **Gate on mandatory requirements**
   A candidate missing most mandatory skills should not be labeled `"Strong Match"`.
   Show separate required/preferred summaries and a mandatory coverage percentage.

10. **Use a consistent scale**
    Return all scores as 0–100, or all as 0–1, and document it.

11. **Handle missing data explicitly**
    Exclude `not_provided` from the denominator or report it separately rather than scoring it as zero.

### Engineering and privacy

12. **Redact PII everywhere**
    Apply `redact()` before embedding or logging, and remove the hardcoded personal data from the notebook.

13. **Add tests**
    Cover:
    - numeric near-miss cases
    - ordered comparisons
    - range handling
    - `eval_records` with missing identifiers
    - unsupported keys
    - empty CV fields
    - exact vs semantic skill matching

14. **Add documentation and configuration**
    Use markdown cells, load examples from `CV_Examples.json` / `Jobs_Examples.json`, and externalize weights, thresholds, and model names.

15. **Remove unused imports and code**
    `argparse` is unused; the “CLI” section has no CLI entry point. Either implement it or remove it.

---

## 9. Bottom line

The notebook contains a **well-structured deterministic ATS prototype** and a **simpler executed semantic demo**, but they are not integrated. The semantic demo reports **63.7% similarity** and **4/11 mandatory skills**, yet labels the candidate a **“Strong Match”** because the quality label ignores mandatory coverage. The rules engine, when run manually, gives **16.9%** on the same pair because it requires exact skill-string equality.

Before production use, the priorities are:

1. Fix the `eval_records` bug and the job-input contract.
2. Decide on one engine and one scoring scale.
3. Add synonym/ontology-aware skill matching.
4. Chunk long texts and calibrate semantic thresholds.
5. Make mandatory requirements actually constrain the final decision.
6. Apply PII redaction consistently and remove hardcoded personal data.
