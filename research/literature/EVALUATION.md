# Evaluating the proposed workflow

The purpose is to find out when the workflow loses information a researcher needs. No performance measurements have been collected. The examples below are instructions for a future evaluation.

## Operating the private log

From the repository root, the following commands use the Python standard library. They do not search, read publications or call an AI service.

```sh
python research/literature/workflow_log.py init
python research/literature/workflow_log.py summary
```

The first command creates missing blank files in `data/processed/literature-workflow/`, an ignored local directory. Repeating it preserves existing files. The second reads the four named CSVs and prints aggregate counts without source text. Keep a dated copy before updating a snapshot. The public [evidence templates](templates/) describe the review itself. The private log records how well the process worked.

| File | What to record |
|---|---|
| sessions.csv | One row per work session, including human review. Use a stable session ID, ISO date, role, stage, actual model and reasoning setting if visible, brief version, prior exposure, input and output references, active human minutes, attributable GBP cost and limits. |
| checks.csv | One human judgement per session, report edition, unit and dimension. Link to the session that produced the item. Use the merged report ID across agents and the original claim ID or a numbered field ID. Record reviewer and exact locator. |
| pairs.csv | One row per merged report and stage, with the two original screening decisions before discussion. Preserve inaccessible and uncertain decisions. |
| changes.csv | One issue per row. Record the initial wording or error, evidence, action, owner, dependent checks, current status and lesson. Keep the full chronology in NOTES.md. |
| NOTES.md | Private retrospective, prompt version history and handover. Keep source text and identifiable details out of public examples. |

Use UTF-8 CSV with the supplied headers and no blank fields. Use NR for unknown and NA for inapplicable descriptive fields. Enter unknown costs and times as NR. Use 0 only for a measured zero. Avoid double-counting overlapping work, subscriptions and time spent across several tasks. The tool checks structure and consistency. Human verification and reconciliation with the complete search and screening ledgers are separate tasks.

## Freeze the audit sample before checking accuracy

1. Save the first returns and original instructions, including any model or tool change. Record whether the agent had access to the full document, tables, appendices or only an abstract. Preserve each original error after correction.
2. Mark findings that could influence the study, material numbers, contested exclusions and originality claims as `critical`. For the remaining records, group by researcher, topic and inclusion status. Choose a reproducible sample within each group before inspecting the records and label it `sampled`. Save the rule, selected IDs and missing documents. Report additional targeted checks separately. Never substitute easier documents for inaccessible ones.
3. For human evaluation, identify the passage and reconstruct the answer before consulting the agent's interpretation where feasible. Record which items a human actually checked. An agent audit on its own does not enter this log as human verification. Resolve disagreements in the notes. Use one adjudicated first-pass verdict per unit.
4. In advance, define the unit for each dimension. For omissions, identify the relevant caveats directly from the source, including any missing from the agent's answer. Checking extracted claims alone cannot detect what was left out.

| Dimension | Unit | Pass condition |
|---|---|---|
| bibliography | One report edition | Author, title, year, version and identifier agree with the inspected record. |
| support | One substantive claim | The cited passage supports the claim at the asserted level of certainty and causal strength. |
| number | One reported quantity | Value, sign, transformation, units, population, horizon and attached uncertainty match the source or a documented recalculation. |
| qualification | One independently identified material caveat | The original extraction preserves the limitation and its consequence for interpretation. |

## Reading the output

- Use verdicts `pass`, `fail` or `unresolved`. The pass fraction is passes divided by passes plus failures within each dimension and sample. Report unresolved counts beside it. An entirely unresolved group is unmeasured. A missing caveat is a failure once verified. An unavailable appendix can leave a check unresolved.
- Mark `corrected` as yes or no. Only failures can be corrected. Link every failed or unresolved check to an issue with status `open`, `escalated` or `resolved`. For a pass without an issue use NA. Corrections divided by failures measure follow-up. They do not improve the original score. An issue may require several corrections.
- For screening use `title_abstract` or `full_text` and the decisions `include`, `exclude`, `uncertain` or `inaccessible`. Raw agreement counts exact matches divided by recorded pairs within each stage. Report how many pairs contain uncertainty or missing access. Verify both reviewers returned every expected ID before interpreting agreement.
- Resource totals cover all logged sessions. Average minutes and GBP per distinct checked edition or first-pass supported claim are shown only when the corresponding resource is recorded for every session and the denominator is positive. These are workload ratios. Multiple versions of a paper count separately and repeated agent attempts can produce multiple support checks. Include unsuccessful work and correction time.
- Compare methods on a common set of papers with equivalent source access, tasks and acceptance criteria. Record manual effort, total elapsed time and model costs separately. Report savings only against a measured comparable baseline. Treat differences between purposive critical checks and sampled checks cautiously. Claims from the same paper or the same model can share errors.

A material error triggers examination of similar records and all conclusions that depend on it. If the prompt changes, store the new version and assess it on fresh material. Keep the initial and revised results separate. Publish only reviewed aggregate evidence with coverage limits and the actual assistance disclosed in [DISCLOSURE.md](../../DISCLOSURE.md).
