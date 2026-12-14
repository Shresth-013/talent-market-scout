# Talent Market Scout: Write-up

Shresth Raj · [Repository](https://github.com/Shresth-013/talent-market-scout) · [Live demo](https://talent-market-scout013.streamlit.app/)

## Architecture
One explicit LangGraph `StateGraph`: intake → clarity check ⇄ clarify → plan → approve plan → fetch → filter and dedupe (⇄ broaden) → parallel skill extraction (`Send`) → statistics → brief → validator. I chose one graph over multiple agents because the flow is known in advance, so every routing decision can be tested and explained. The typed state is grouped into request, human-in-the-loop record, search, outputs and audit trail; history fields use append reducers, the rest overwrite.

The guiding rule: **the LLM handles language, Python handles every number.** Confidence tags, the outlook label, the salary band and the evidence links are computed in code, and a validator checks the written text against the data. Thresholds are judgement calls, not statistics (full table in the README): fewer than 10 pay figures let one posting move the quartiles, and a broadened search can never score High because it no longer matches the exact request.

## Human-in-the-loop
The graph pauses twice: **clarify** (only for ambiguous requests, 1-3 questions) and **approve plan**. `interrupt()` saves a checkpoint in `MemorySaver`, and `Command(resume=...)` on the same `thread_id` continues the run. A paused node re-runs from its start, so no model call sits before `interrupt()`. A vague answer gets one re-ask, then the agent states its assumption and continues.

## Bugs found by reviewing real output, and the fixes
- **Wrong job title.** Briefs suggested "Customer Success Manager": my prompt named the reader and the model took it as the role. Fixed the prompt and added a code check on the title.
- **Reposted ads.** One employer held 39 of 109 Texas postings, the same ad in many cities. Repost-aware deduplication cut it to 5; company spellings ("ATTAINX", "Attainx Inc.") are merged.
- **Flat salary range.** P25, median and P75 were identical because outlier trimming had no spread to work with. Trimming now skips zero spread, and one employer repeating a figure counts once.
- **Noisy skills.** "Analytics" and "back-end" are job areas, not skills. They are filtered, and skills confidence was tightened.
- **Fragile outlook.** It flipped on the fetched count, so it now uses estimated openings.
- **Skipped titles.** The model sometimes searched one of three approved titles. Code now searches all of them and sets a minimum page count so the target is honoured.
- **Leaked account id.** Tracking parameters are stripped from evidence links.
- **Rate limits.** A run lost its planner and one skill batch to `429` errors. Gemini calls are now paced, and the same run completed cleanly.

## Major tests
- **Clarification paths:** a clear request skips the pause; "Engineer, Texas" pauses, resumes and infers the country; answering "not sure" stops after two rounds with a stated assumption.
- **Niche role:** "Rust Compiler Engineer, Shimla" runs three attempts, logs each widening and ends with a directional warning.
- **Volume:** "Software Engineer, Bangalore" with a target of 300 fetched 203 raw postings, kept 126 unique and 108 relevant, and extracted skills in batches of 25.
- **Failures:** an invalid Gemini key gives one clear error; an invalid Adzuna key gives HTTP 401 errors and no brief, because "we could not look" is not "no jobs exist".
- **Offline unit tests** cover salary, skills, demand and deduplication; the app is deployed and tested on the live link.

## Failure modes
- Descriptions are cut to about 500 characters, so skill shares are low and often tagged Low.
- Few postings disclose pay, so salary rests on small samples.
- The relevance filter can keep near-miss roles or drop valid ones.
- "Estimated openings" is a rough extrapolation, and the outlook measures demand only, not candidate supply.
- The current validator checks numerical evidence and link consistency, but deeper semantic verification of generated claims remains an area for improvement.
- Search retries currently prioritise query broadening, and distinguishing provider outages from genuinely insufficient results is a planned improvement.

## What's next
A second jobs source with fuller descriptions; a labelled test set to measure relevance and skill accuracy and tune the thresholds; a persistent checkpointer so paused runs survive restarts; a LangGraph Store for preferences such as currency.