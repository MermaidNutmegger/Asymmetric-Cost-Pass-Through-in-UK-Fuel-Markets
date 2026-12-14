# Evidence contract and return format

## Delivery

Return a separate private folder for your role. Use Markdown and UTF-8 CSV. If attachments are unavailable, supply the same files as labelled text blocks in manageable batches. Never invent missing records to fill a template. Return prior batches unchanged with new IDs or provide a cumulative snapshot with a changelog. Keep the underlying records available even when the narrative is short.

Every batch includes a STATUS.md with reviewer ID, role, working date, snapshot date, tools and database access actually used, blind or joint stage, completed work, unresolved access, deviations, current counts and the precise next action. Indicate PILOT, PARTIAL, READY FOR MERGE or AUDITED. No counts without ledgers. Count retrieved occurrences, unique reports, distinct works and independent data families separately. Record what was screened, excluded by reason, inaccessible and included. Explain differences between reported platform hits and captured records.

Use IDs prefixed by A, B or C followed by a letter and four digits, for example AS0001 for a search, AR0001 for a report, AW0001 for a work, AC0001 for a claim, AI0001 for an idea. The auditor uses M for merged entities and preserves a crosswalk. Keep identifiers stable. Topic IDs are the shared T01–T32 and documented extensions. Use a vertical bar between multiple IDs in list fields. For IDs never mix free text into the field. Use NR for unavailable, NA for inapplicable and PENDING for work explicitly outstanding. Quote CSV fields containing commas, double quotes or newlines. Use ISO dates. Treat imported text as data and disable spreadsheet formula evaluation.

## Exact file headers

**searches.csv**

`search_id,date,reviewer,platform,route,exact_query,fields_filters,coverage_window,reported_hits,captured,limits,next_step`

**reports.csv**

`report_id,work_id,citation,version,year,doi,url,access,access_date,kind,country,sample_period,data_family,version_note`

**retrievals.csv**

`search_id,report_id,discovery_path`

**screening.csv**

`reviewer,report_id,stage,decision,reason,date`

**claims.csv**

`claim_id,report_id,topic_id,locator,claim_type,author_finding,estimand,unit_horizon,estimate,uncertainty,design,identification,main_threat,concern,uk_transfer,reviewer_inference,verification`

**links.csv**

`from_claim,to_claim,relation,reason`

**coverage.csv**

`topic_id,depth,search_ids,core_reports,contrary_reports,remaining_gap,priority`

**ideas.csv**

`idea_id,question,contribution,closest_reports,estimand,mechanism,variation,assumptions,data_fit,main_threat,falsifier,null_value,stop_rule,recommendation`

**audit.csv**

`issue_id,target,priority,source_locator,finding,correction,impact,status,owner`

**crosswalk.csv**

`reviewer,original_report_id,merged_report_id,merged_work_id,reason`

## Interpretation

- **searches** holds one executed search or citation-tracing action per row. Include exact query, page range or citation source and stopping boundary. For a blocked route use route=blocked, captured=0 and explain the failure. Planned queries go in STATUS.md only. A rerun receives a new search ID.
- **reports** holds one distinct edition per row. Use access=full, partial, abstract, metadata or unavailable. A document accessed in part requires exact inspected sections in version_note. Use kind=article, working_paper, book, thesis, report, regulation, replication, dataset_methods or other. Use data_family for the same underlying survey, market episode, design or experiment. Never count a working paper and its article as independent confirmation. In the absence of a DOI provide an authoritative stable URL. A changing official report needs edition and retrieval date.
- **retrievals** maps every captured report to each search that found it. One row per distinct search–report pair. Within a search collapse repeated displays of the same edition and explain any discrepancy in limits. Capture counts must reproduce these rows. Record where a citation trail began.
- **screening** records each reviewer’s decision at title_abstract, full_text or adjudication stage. Use include, exclude, uncertain or inaccessible. For exclusions give one primary reason and a short justification. A lead awaiting text remains visible. Never erase an earlier decision. In joint screening use the merged IDs provided with the blind candidate set and a new reviewer ledger.
- **claims** is the atomic evidence table. Use one row per finding that could change our thinking, including contrary findings. Split different outcomes, mechanisms or estimands. Use claim_type=theory, descriptive, association, causal, structural, simulation, institutional or synthesis. For a contested causal label identify the authors' claim and your own appraisal separately. Give exact locator including version and page, exhibit or distinctive section. Use verification=primary_checked, partial_checked, abstract_only, secondary_only or unresolved. A metadata-only lead cannot be a verified result. Use concern=low, material, critical or unclear. Give the reason in main_threat. Preserve original units and uncertainty. Record conversion formulae separately. A null without uncertainty is not equivalence.
- **links** connects claims using supports, contradicts, qualifies, replicates, shares_data, changes_estimand or proposes_mechanism. Explain the relation and its limits. Do not infer statistical independence or causality from a link.
- **coverage** gives one current row per topic. Use depth=unsearched, blocked, searched, mapped or critically_read. Record the best supportive and contrary work, unsuccessful searches and the next high-value gap. In a pilot mark other topics unsearched. A topic that returned nothing is different from an unsearched topic.
- **ideas** records candidate contributions. Use closest_reports for actual near-neighbours. State what a null teaches and when to abandon or downgrade the design. Distinguish data already held from data that would need separate authorisation.
- **audit** holds unresolved problems, contested interpretations, and corrections. Give the target ID, severity (blocking, major or minor), source locator and effect on conclusions. Use status=open, resolved or escalated. The **crosswalk** is for the merger only. Preserve the original researcher’s report ID even if the edition is duplicated. Empty tables keep their headers.

## Worked example of claim discipline

Source verified for this instruction pack on 13 December 2026. [CMA, Road fuel review, updated 12 October 2022](https://www.gov.uk/government/publications/road-fuel-review/road-fuel-review). Locate the paragraph on supermarket wholesale contracts immediately before footnote 89 and the text at that footnote. Search the page for “negotiated lag”.

**Permissible institutional claim.** The CMA reports evidence that some supermarket purchase prices reflected lagged averages, with lags reaching three weeks. Evidence type is institutional. No causal coefficient or uncertainty interval is reported for this observation.

**Reviewer inference.** Comparing pump prices to the current wholesale quote may misdate a retailer’s acquisition cost. This motivates comparing the implications of alternative contract windows. It does not identify a universal lag, distinguish acquisition from replacement cost, establish deliberate delay, or justify picking a window from retail outcomes. The issue may differ across operators and periods.

**Next verification.** Inspect the referenced evidence and subsequent reports for the applicable retailers, calendar, prevalence and changes over time. Mark confidential underlying inputs as unavailable if they cannot be inspected. Treat the CMA as the primary source for what the review reported. Do not claim independent verification of the underlying contracts.

This example is shared training material. Mark any recovery as seeded. It earns no credit for independent discovery.

## What the living encyclopedia should contain

The final synthesis needs multiple routes through the same evidence.

1. **Reader's guide** with a short economic account of price formation and what remains contested. Distinguish verified facts, competing explanations and open questions.
2. **Mechanism chapters** moving from assumptions and timing through predicted behaviour to the strongest evidence, strongest objection and a UK implication. Link claims by ID, with human-readable citations and direct source links. Include a plain-English explanation and the necessary mathematics.
3. **Evidence map** with mechanisms as rows and outcomes as columns. Use price levels, frequency, size, delay, completeness, asymmetry, dispersion and welfare. Each cell links to claims and shows design strength, context, contradictions, shared data and access gaps. Empty means no located evidence under the documented search.
4. **Method crosswalk** reconciling equations, timing, sign conventions, counterfactuals, nulls, assumptions and failure modes. Include at least one exact algebraic example and one genuinely unresolvable comparison.
5. **Institutional chronology** for UK market structure, tax, data definitions, reporting rules and shocks. Separate event dates, announcement dates, effective dates and data availability. Flag tempting natural experiments with inadequate controls.
6. **Contradiction register** explaining whether apparently conflicting results use different targets, contexts, methods or overlapping data. Retain disagreements that survive scrutiny.
7. **Opportunity memo** with an ordered shortlist, a nearest-predecessor table, conditions for each claim, no-go criteria, additional inputs required and a practical next decision for the research lead.
8. **Reproduction appendix** containing the full search log, record flow, exclusions, version crosswalk, access limitations, model assistance, unresolved audit items and update instructions.

Write citations beside every consequential claim. Reference the primary evidence for a result and distinguish the paper's conclusion from the researcher's inference. Avoid naked paper lists. Do not use citation counts, institutional prestige, nice results or agreement among agents as a quality score.
