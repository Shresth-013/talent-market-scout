# Talent Market Scout: Write-up

## Architecture
One explicit LangGraph `StateGraph`:
intake → clarity check ⇄ clarify → plan → approve plan → fetch → filter and dedupe
(⇄ broaden) → skill extraction (parallel `Send`) → statistics → brief → validator.

I chose one graph over multiple agents because the steps are known in advance, which makes routing
easy to test and explain. The typed state holds the parsed request, the human-in-the-loop record,
the search (plan, postings, retry count, history), the outputs and an audit trail. History fields
use append reducers; the rest are overwritten. The LLM handles language; Python handles every
number, confidence tag, outlook label, salary band and evidence link.

## Human-in-the-loop
The graph pauses at **clarify** (only for ambiguous requests) and at **approve plan**.
`interrupt()` saves a checkpoint with `MemorySaver`; `Command(resume=...)` on the same `thread_id`
continues the run. The paused node re-runs from its start on resume, so no model call comes before
`interrupt()`. A vague answer gets one re-ask, then the agent states its assumption and continues.

## Confidence thresholds and why
These are judgement calls, not statistical guarantees.

| Insight | High | Medium (else Low) | Reasoning |
|---|---|---|---|
| Demand | 50+ postings | 15+ | 50 is a full results page; 15 is also the point below which the search is broadened |
| Salary | 30+ figures and 30%+ disclosing | 10+ figures | Quartiles from under 10 figures move with one posting; low disclosure may not represent the market |
| Skills | 50+ postings with skills and top skill in 30%+ | 15+ and 20%+ | A large sample is not enough if no skill recurs |

A broadened search can never be High, because the results no longer match the exact request.

**Outlook:** under 15 relevant postings (niche) or 40%+ older than 30 days (roles staying open)
means *Hard to fill*. Otherwise 100+ estimated openings, with many employers or mostly recent
postings, means *Competitive*. Everything else is *Favourable*.

## What I found while testing
- Early briefs suggested "Customer Success Manager" as the job title, because my prompt named the
  reader. I fixed the prompt and added a code check.
- A Texas run showed the same figure for P25, median and P75: repeated ads plus outlier trimming.
- One employer's reposted ad dominated the results, so I added repost-aware deduplication.
- The model sometimes searched only some planned titles, so code now searches every one.
- Free-tier rate limits broke a run, so model calls are now paced.

## Failure modes
- Descriptions are cut to about 500 characters, so skill shares are low and often `Low` confidence.
- Few postings disclose pay, so salary ranges can be wide and rest on few figures.
- The relevance filter can keep near-miss roles or drop valid ones.
- "Estimated openings" is a rough extrapolation, and the outlook ignores candidate supply.
- The validator confirms a number exists in the data, not that the sentence uses it correctly.

## What's next
- A second jobs source and fuller descriptions, where the terms allow it.
- A labelled test set to measure relevance and skill extraction accuracy, then tune the thresholds.
- A persistent checkpointer so paused runs survive restarts.
- A LangGraph Store for user preferences such as currency.