# Talent Market Scout: Write-up

## Architecture
One explicit LangGraph `StateGraph`:
intake → clarity check ⇄ clarify → plan → approve plan → fetch → filter and dedupe
(⇄ broaden) → skill extraction (parallel `Send`) → statistics → brief → validator.

I chose a single graph over multiple agents because the steps are known in advance, which makes
routing easy to test and explain. The typed state has five groups: the parsed request, the
human-in-the-loop record, the search (plan, postings, retry count, history), the outputs
(statistics, brief) and an audit trail. History fields use append reducers; the rest are overwritten.

The LLM handles language (parsing, relevance, skills, wording). Python handles every number,
the confidence tags, the outlook label, the salary band and the evidence links.

## Human-in-the-loop
The graph pauses in two places: **clarify** (only when the request is ambiguous) and **approve plan**.
`interrupt()` saves a checkpoint with `MemorySaver` and returns the questions to the CLI or UI.
`Command(resume=...)` on the same `thread_id` continues the run. The paused node re-runs from its
start on resume, so no model call comes before `interrupt()`. A vague answer gets one re-ask; after
that the agent states its assumption and continues.

## What I found while testing
- The first briefs suggested "Customer Success Manager" as the job title, because my prompt named
  the reader. I fixed the prompt and added a code check on the title.
- One Texas run showed the same figure for P25, median and P75: repeated ads plus outlier trimming.
- One employer's reposted ad dominated the postings, so I added repost-aware deduplication.
- The model sometimes searched only some planned titles, so code now searches every one.
- Free-tier rate limits broke a run, so calls are now paced.

## Failure modes
- Job descriptions are cut to about 500 characters, so skill shares are low and often `Low` confidence.
- Few postings disclose pay, so salary ranges can be wide and rest on very few figures.
- The relevance filter can keep near-miss roles or drop valid ones.
- "Estimated openings" is a rough extrapolation, and the outlook ignores candidate supply.
- The validator confirms a number exists in the data, not that the sentence uses it correctly.
- Recruiters and task platforms can count as employers.

## What's next
- A second jobs source and full descriptions, where the terms allow it.
- A labelled test set to measure relevance and skill extraction accuracy.
- A persistent checkpointer so paused runs survive restarts.
- A LangGraph Store for user preferences such as currency.
- A validator that checks each number against its specific field.