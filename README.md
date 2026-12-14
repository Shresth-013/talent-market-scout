# Talent Market Scout Agent

A human-in-the-loop LangGraph agent that turns a hiring request such as `Data Analyst, Bangalore`
into an evidence-backed market brief: demand, pay, skills and how hard the role is to hire.

**Live demo:** https://talent-market-scout013.streamlit.app/ · **Write-up:** [WRITEUP.md](WRITEUP.md)

## Try it
Type a request, or click one of the example buttons. If the agent asks a question, copy an answer
from this table. Question wording can vary between runs.

| Request | If asked | Then | What it shows |
|---|---|---|---|
| `Data Analyst, Bangalore` | Usually nothing | Approve the plan | A clear request goes straight to planning |
| `Engineer, Texas` | Type of engineer: `Software engineer` · City or state: `All of Texas` | Approve the plan | The clarifying pause and resume |
| `Manager, Pune` | Type of manager: `Marketing manager` | Approve the plan | A vague role |
| `Engineer, Texas` | Answer `not sure` every time | Approve the plan | At most two rounds, then a stated assumption |
| `Rust Compiler Engineer, Shimla` | Usually nothing | Approve the plan | Broadened searches and a thin-data warning |

At the plan step, **Approve and search** works without changes. A run can take a few minutes on the
free model tier. If the app is asleep, wake it and wait for it to load.

**Design rule:** Python computes every number. The LLM parses, filters, extracts and writes, and a
validator checks its numbers and links against the data.

## How it works
```mermaid
flowchart TD
  S([Start]) --> intake --> clarity_check
  clarity_check -- unclear --> clarify["clarify (pause)"] --> clarity_check
  clarity_check -- cannot continue --> E([End])
  clarity_check -- clear --> plan_search --> approve_plan["approve_plan (pause)"]
  approve_plan --> fetch --> filter_dedupe
  filter_dedupe -- too few, retries left --> broaden --> fetch
  filter_dedupe -- Send one task per batch --> extract_skills --> compute_stats
  filter_dedupe -- no postings --> compute_stats
  filter_dedupe -- jobs API failed --> E
  compute_stats --> write_brief --> validate
  validate -- unverified values --> write_brief
  validate -- ok --> E
```

- **Clarify:** 1-3 questions via `interrupt()`, at most two rounds, then a stated assumption.
- **Plan approval:** a second pause to edit titles, location, date range or target.
- **Fetch:** the model calls the Adzuna `@tool`; code guarantees every approved title is searched.
- **Dedupe and relevance:** duplicates, reposts across cities and company-name variants are merged,
  then the model removes off-target postings.
- **Broaden:** fewer than 15 relevant postings triggers at most two retries
  (first longer date range and more titles, then whole country and no seniority words).
- **Skills:** extracted in parallel batches with `Send`, counted once per posting, variants merged.
- **Brief:** the model writes the wording only; Python supplies counts, tags, salary band and links.

## Web UI
- Live progress as each graph node finishes, including broaden loops.
- Forms for both pauses: clarifying questions and plan approval.
- Outlook, key metrics, recommendations and confidence-tagged insights with posting links.
- Tabs for market charts, search history and run notes; JSON and Markdown downloads.

## Setup
Requires Python 3.11 and free keys for
[Gemini](https://aistudio.google.com) and [Adzuna](https://developer.adzuna.com).

```powershell
git clone https://github.com/Shresth-013/talent-market-scout.git
cd talent-market-scout
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # then add your keys
python check_setup.py
```
On macOS or Linux use `python3.11 -m venv .venv`, `source .venv/bin/activate` and `cp`.

Set `GEMINI_RPM` in `.env` to stay under your Gemini requests-per-minute limit (default 8).
Large searches are therefore slower on the free tier.

## Run
```powershell
streamlit run app.py                                   # web UI
python run_cli.py "Engineer, Texas"                    # terminal
python run_cli.py "Data Analyst, Bangalore" --auto     # skip plan approval
python run_cli.py "Engineer, Texas" --save=samples/x   # save JSON, Markdown, questions
python -m unittest discover -s tests                   # offline tests
```
Sample outputs are in [`samples/`](samples/): a clear request and an ambiguous one.

## Confidence and outlook rules
These thresholds are judgement calls, not statistical guarantees, and are easy to tune in
`scout/logic/`.

| Insight | High | Medium | Otherwise | Why |
|---|---|---|---|---|
| Demand | 50+ postings, not broadened | 15+ postings | Low | 50 is a full results page; 15 is also the broadening trigger |
| Salary | 30+ figures, 30%+ disclose, not broadened | 10+ figures | Low | Under 10 figures, one posting moves the quartiles |
| Skills | 50+ postings with skills, top skill 30%+, not broadened | 15+ with skills, top skill 20%+ | Low | A large sample means little if no skill recurs |

A broadened search is never High.

**Outlook** (first match wins): *Hard to fill* if fewer than 15 relevant postings, or 40%+ are older
than 30 days. *Competitive* if estimated openings are 100+ and either the top 5 employers hold under
40% or 50%+ were posted in the last 14 days. Otherwise *Favourable*.

## Testing
- Offline unit tests: salary normalisation, skill merging, demand and outlook rules, deduplication.
- End-to-end checks: clear, ambiguous and vague requests; a niche role; a 300-posting search;
  an invalid Gemini key; an invalid Adzuna key.

## Robustness
- Adzuna: retries with backoff on timeouts, 429 and 5xx; responses cached for 24 hours.
- A failed jobs search is reported as an error, not as an empty market.
- Gemini: paced requests, retries, then a lighter fallback model.
- If the models are unavailable, later steps use simple code fallbacks, or the run stops with a
  clear message.
- Salary uses employer-disclosed figures only (Adzuna's predictions are ignored), annualised, with
  a repeated figure from one employer counted once.

## Known limitations
- Few employers disclose pay, so salary figures often rest on a small sample.
- The outlook measures demand only. There is no data on candidate supply.
- Evidence links are examples, not every posting behind a finding.
- Skill and company name variants outside the built-in rules are counted separately.
- Hourly and monthly pay are inferred from the size of the figure; daily rates would be misread.
- Currency conversion uses static rates (USD, INR, GBP, EUR only).
- Remote roles are searched country-wide, without a remote filter.
