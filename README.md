# Medical Research Search · Phase 2

**Al al-Bayt University · Information Retrieval 902333 · Medical Research Search Team**

Search 1,000 BEIR TREC-COVID records in a local Flask application. The system keeps the Phase 1 document IDs, Boolean search and TF-IDF cosine ranker. It adds positional search and lets users compare rankings before and after query expansion.

[Project PDF and team contributions](docs/Phase2_Project.pdf) · [Run locally](#start) · [Evaluation findings](#findings) · [Test evidence](evidence/)

## Phase 2 submission

| Requirement | Code and evidence |
|---|---|
| Collection and setup | [Documents](Step_03_Preprocessing/dataset/documents.csv) · [Sampling procedure and IDs](Step_03_Preprocessing/dataset/dataset_report.json) · [Dependencies](requirements.txt) |
| Retrieval evaluation | [Information needs](evaluation/queries.csv) · [Judgments](evaluation/judgments.csv) · [Metrics](evaluate.py) · [Top five IDs and scores](evaluation/v3_results.csv) |
| Query syntax | [Parser and postings](engine.py) · [Positive, negative and invalid cases](test_phase2.py) |
| Reformulation | [Feedback term selection](feedback.py) · [Full expansion](evaluation/v1_results.csv) · [Weighted dictionary](evaluation/results.csv) · [Weighted feedback](evaluation/v3_results.csv) |
| Text processing and compression | [Stopword comparison](app.py) · [Text & Index](evidence/index-1360.png) · [JSON and gzip verification](evidence/verification.json) |
| Positional index | [Build, search and reload](engine.py) · [Persistence tests](test_phase2.py) |
| Web interface | [Flask routes](app.py) · [Desktop](evidence/evaluation-1360.png) · [Mobile](evidence/evaluation-360.png) · [Browser checks](browser_test.py) |

## Start

Extract the whole ZIP. Use Python 3.10 or later (tested on 3.12). Windows users can double-click Start.bat or run these commands in PowerShell from this folder.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

On macOS/Linux use python3 to create the environment and .venv/bin/python in place of the Windows executable. Open http://127.0.0.1:5050 when the server starts. Ctrl+C exits. The application reads the bundled CSV and needs no network after installation.

## Web interface

Use these links after starting Flask. Each page runs against the same 1,000 records.

| Page | Example | Preview |
|---|---|---|
| [Home](http://127.0.0.1:5050/) | Open any of the five sections | [Home](evidence/test-1360.png) |
| [Search](http://127.0.0.1:5050/search) | Try `covid NEAR/3 vaccine` in Proximity mode | [Search](evidence/search-1360.png) |
| [Reformulation](http://127.0.0.1:5050/reformulation) | Compare Q7 before and after feedback. Green highlights new arrivals, regardless of relevance. | [Comparison](evidence/reformulation-1360.png) |
| [Text & Index](http://127.0.0.1:5050/index) | Trace `immune response` and compare stopword settings | [Index](evidence/index-1360.png) |
| [Compression](http://127.0.0.1:5050/compression) | Check exact byte counts and restored postings | [Compression](evidence/compression-1360.png) |
| [Evaluation](http://127.0.0.1:5050/evaluation) | Inspect top-five metrics. Green highlights judged positives. | [Scores](evidence/evaluation-1360.png) |

## Reproduction

Stop the running web server with Ctrl+C. In PowerShell, run `.\.venv\Scripts\Activate.ps1` to activate the environment or replace `python` below with `.\.venv\Scripts\python.exe`. On macOS or Linux, run `source .venv/bin/activate`. Run each command from the project root.

```sh
python Testing/test_system.py
python -m unittest -v test_phase2 test_v3
python evaluate.py
python audit.py
python compare.py
```

The test suites cover [15 Phase 1 tests](evidence/phase1.txt) and [20 Phase 2 tests](evidence/phase2.txt). The optional browser test runs separately. See the [reference environment](evidence/environment.txt) for the package versions used in the recorded run.

- `evaluate.py` writes V2 results and weight comparisons.
- `audit.py` checks V2 on the additional 41 topics.
- `compare.py` writes V3 results for both groups and replaces the blank review template. Save any manual judgments separately first.
- V1 results are an archived baseline. The application reads these scores from the bundled CSV.

For an optional browser check stop the server, install playwright with pip, run `python -m playwright install chromium`, then `python browser_test.py`. The check starts its own server on port 5050. See evidence/ for captured desktop and narrow screens, test logs and the index verification record.

## Search modes

| Mode | Input | Behavior |
|---|---|---|
| Ranked | coronavirus transmission | Phase 1 TF-IDF cosine, positive scores, top 5/10/20/50. Toggle expansion for an optional second query. |
| Keyword | rapid testing | All processed terms, any order |
| Boolean | covid AND NOT vaccine | NOT, AND, OR in descending priority. Parentheses supported. |
| Exact phrase | "immune response" | 29 matches. "covid vaccine" has none. Quotes required. |
| Proximity | covid NEAR/3 vaccine | Two matching documents. NEAR/1 has none. Positive token distance in either order. |

In engine.py, build_positions retains all normalized tokens including numbers and stopwords without stemming. Positions count from zero, with one unused position between title and abstract. Phrase searches cannot cross that boundary. Proximity uses the combined sequence including the gap. A missing quote, zero distance or blank input produces a validation message. Indexed matching intersects posting keys before checking adjacency or distance. The Text & Index shows a real match and the title-only stopword experiment on kqjp4y41. Retaining “a” blocks all-term matching of “a vaccine” because the title uses “the”. Removing articles on both sides matches vaccin.

The first launch builds cache/positions.json. Later launches check the dataset and index digests before loading the file. Delete cache/ to force rebuilding if tokenization changes. Each launch verifies the phrase matches after reload, compresses the serialized data and checks both the decompressed bytes and parsed mapping. In the test environment, S = 2,560,996 bytes and C = 879,958 bytes. S/C = 2.91 and 100 × (1 − C/S) = 65.64% saved. Repeated keys and position patterns compress well. gzip size may vary across environments.

## Evaluation protocol

The five previously proposed topics cover origin, rapid tests, transmission, inflammation and cytokine storm. The exact BEIR query texts and information needs are in evaluation/queries.csv. Before scoring, we restricted the official [judgments](https://huggingface.co/datasets/BeIR/trec-covid-qrels/blob/main/test.tsv) to these topics and Phase 1 IDs. The resulting 69 rows in evaluation/judgments.csv include 44 positive query-document pairs. Grades 1 and 2 are positive. Grade 0 is nonrelevant. Unjudged results are marked separately and receive no credit. Recall is pool-based over known positives in the fixed sample, so scores do not measure all genuinely useful results in the full collection.

The controlled vocabulary in engine.py adds at most three alternatives to recognized phrases or words, skipping duplicate stems. Rules are applied before the unchanged fitted vectorizer. No relevance labels enter the ranker. Each run uses identical IDs, qrels and cutoff. P@5 = hits / 5 even for short lists. R@5 = hits / known relevant count. F1@5 is their harmonic mean, or zero if both vanish. Average each metric over topics independently.

## V3 · Pseudo-relevance feedback

Ranked search starts with expansion off. Select Expand query, then choose V3 (feedback) or V2 (dictionary). The featured search opens Q7. Open “How the terms were chosen” to see the supporting document IDs for each feedback term and follow the links to the original records. Top K affects display only. The initial feedback depth stays fixed.

1. Search the original text using Phase 1 TF-IDF cosine. Treat up to five top papers as possible matches. The method never reads judgments.
2. Keep the first eligible dictionary token from the V2 rules. Exclude its stem and the original stems from feedback. Discard short stems, nonalphabetic stems and the fixed generic-term list in feedback.py.
3. Consider every remaining stem present in at least two seed papers. Rank by mean TF-IDF over all seed papers including zeros. Resolve ties alphabetically. Use at most two feedback terms and choose the most frequent observed spelling of each.
4. Append the terms, scale the added coordinates by 0.25, and use the same fitted ranker and cosine score. Unsupported queries can remain unchanged. Only expansion is changed.

### Findings

Across the five coursework topics, V3 retrieved seven judged positives in 25 slots, matching the original total. V1 retrieved five. Q13 illustrates how ranks can change while the number of hits stays constant.

| Topic | Known positives | Original hits | V3 hits | P@5 for both | R@5 for both | F1@5 for both |
|---|---:|---:|---:|---:|---:|---:|
| Q1 | 8 | 0 | 0 | 0.000 | 0.000 | 0.000 |
| Q6 | 8 | 2 | 2 | 0.400 | 0.250 | 0.308 |
| Q13 | 11 | 2 | 2 | 0.400 | 0.182 | 0.250 |
| Q38 | 9 | 1 | 1 | 0.200 | 0.111 | 0.143 |
| Q39 | 8 | 2 | 2 | 0.400 | 0.250 | 0.308 |

#### Mean scores by experiment

| Evaluation set | Run | P@5 | R@5 | F1@5 |
|---|---|---:|---:|---:|
| Five coursework topics | Original | 0.280 | 0.159 | 0.202 |
| Five coursework topics | V1 | 0.200 | 0.115 | 0.146 |
| Five coursework topics | V2 | 0.280 | 0.159 | 0.202 |
| Five coursework topics | V3 | 0.280 | 0.159 | 0.202 |
| Other 41 topics | Original | 0.244 | 0.355 | 0.274 |
| Other 41 topics | V3 | 0.254 | 0.364 | 0.284 |

On Q1, published and care show possible topic drift. No positive appears. Q6 retains both hits. On Q13, 4zyfc0y4 slips from second to fourth. On Q38, 04esvfhp moves from third to fourth. On Q39, xrjh2zan moves from fourth to fifth. The three cutoff metrics are insensitive to position within the first five. V2 is a useful comparison when these losses matter.

The separate 41-topic check reuses topics previously examined in V2. It is exploratory. Q7 added cells and igg, bringing c2v4k164 into fourth place. Q26 added manifestations, digestive and icu, bringing z8w20js6 into third place. Total credited hits rose from 50 to 52 of 205 slots. No other topic changed its count. These small changes are insufficient evidence to recommend expansion for every query.

Run compare.py to regenerate evaluation/v3_results.csv and extra_v3_results.csv with ranked IDs, metrics, added words and their sources. It also regenerates the blank review_template.csv. Copy that template to a new filename before entering any manual grades.

### Optional blinded review

The template pools previously unjudged topic–paper pairs from the original, V1, V2 and V3 top five for the five coursework topics. Its 28 rows are shuffled and omit run names and ranks. Open each record locally at /paper/DOCUMENT_ID. Read the title and text against the stated information need. Use 2 for a direct answer with evidence, 1 for useful partial evidence, 0 for unrelated content or a passing mention, and leave unresolved items blank. Record a short rationale. A second reviewer can resolve disagreements. Any supplemental comparison should be labeled pool-based and kept separate from the official grades. No human grades are assumed or used in this release.

## V2 · Weighted expansion experiment

Expansion is optional. V2 multiplies only the added TF-IDF coordinates by 0.25 before computing cosine similarity. The weights are relative, so the terms do not necessarily contribute 25% of the final score. No new model is fitted. Multiword alternatives add their unseen tokens only. Terms outside the vocabulary and duplicates after stemming are disclosed separately. The new release alternative for Q39 comes from “cytokine release syndrome”. All other original topic queries use the same additions as V1. Query terms are lexical alternatives, with no claim of clinical equivalence.

| Topic | Known positives | Original → V1 → V2 hits | V2 interpretation |
|---|---:|---|---|
| 1 | 8 | 0 → 0 → 0 | The fifth result changes but neither run finds a known positive. |
| 6 | 8 | 2 → 1 → 2 | q1o3ocu6 keeps rank 4 at reduced weight. The fifth document changes. |
| 13 | 11 | 2 → 1 → 2 | 4zyfc0y4 stays at rank 2 while the lower positions change. |
| 38 | 9 | 1 → 1 → 1 | 04esvfhp stays at rank 3 with V2. V1 placed it fifth. |
| 39 | 8 | 2 → 2 → 2 | Hypercytokinemia is unavailable. Adding release switches ranks 2 and 3 without losing the known positives. |

| Run | Mean P@5 | Mean R@5 | Mean F1@5 |
|---|---:|---:|---:|
| Phase 1 baseline | 0.280 | 0.159 | 0.202 |
| V1 expansion | 0.200 | 0.115 | 0.146 |
| V2 expansion | 0.280 | 0.159 | 0.202 |

The five topics were used to explore weights. In evaluation/weights.csv, 0 reproduces the baseline, 1 uses full weights on V2 terms, and 0.10, 0.25 and 0.50 tie on these metrics. The selected 0.25 is a conservative middle setting. V1 is archived separately in v1_results.csv because Q39's alternative changed. No improvement over the original ranker is established. The five topic labels remain unchanged. Keep expansion off by default.

### Additional check

Run audit.py for all 41 other BEIR topics with at least one judged positive in this collection. Topics 19, 32, 46 and 50 have no known positive here. This check is separate from the five-topic coursework comparison. The fixed dictionary applied to 8 of the 41, changing the top-five sequence for 4. Both runs averaged 0.244 precision, 0.355 recall and 0.274 F1 at five. Limited relevance coverage and dictionary coverage restrict generalization. The additional inputs and results are the extra_*.csv files in evaluation/.

### Walkthrough

Search for coronavirus transmission with expansion on. Inspect the highlighted passage and the weight label. Search for covid vaccine immune response to see how repeated stems are handled. The reported time covers server search before excerpt formatting, network and rendering. In Text & Index, try immune response, then covid vaccine. Inspect a matching document and compare both stopword settings. The page compares every requested phrase with a fresh read of the JSON file. For a no-match query, identical empty sets also pass the check. Open Compression for a size comparison. The compression record under evidence/ is one reference run. Your local sizes may differ.

## Team demonstration and sources

The [project PDF](docs/Phase2_Project.pdf) lists the team, completed work and evaluation results. Open [the local team page](http://127.0.0.1:5050/demo) after startup. Select the current speaker and stay in that browser tab. Use an overlay in the recording when switching to code. The team video is a separate deliverable.

Sources include [BEIR TREC-COVID queries and corpus](https://huggingface.co/datasets/BeIR/trec-covid), the judgments linked above, Dr. Manar Mizher’s chapters 3–7 and Phase 2 guide, [Flask](https://flask.palletsprojects.com/), [scikit-learn](https://scikit-learn.org/), [NLTK](https://www.nltk.org/) and Python gzip. Observe the original collection and article terms before redistribution.
