# AI-assisted research and evidence synthesis

*UK fuel markets · Workflow design, 13 December 2026*

**The review has not started.** I have prepared the research briefs, evidence tables and evaluation tools. The workflow below describes how I plan to use them. There are no measured accuracy, cost or productivity results yet.

My aim is to connect each economic claim to the evidence that supports it. For example, a paper showing that isolated petrol stations charge higher prices may say nothing about whether they cut prices more slowly. A summary that loses that distinction could steer the entire study towards the wrong question.

## Who does what

```text
Research lead
│
├── 01  Commission the work
│   ├── Define the economic question and eligibility rules
│   └── Set data boundaries and record prior knowledge
│
├── 02  Run three separate pilots
│   ├── A   Economics       → Mechanisms and market institutions
│   ├── B   Identification  → Measurement and causal assumptions
│   └── C   Blind challenge → Checks saved before seeing A or B
│
├── 03  Review the pilots
│   ├── C       Reopen sources and investigate missed studies
│   └── Lead    Revise the brief, expand the search or stop
│
├── 04  Build the evidence base
│   ├── A + B   Search separately and preserve original records
│   ├── C       Link editions and issue a neutral candidate list
│   └── A + B   Screen again independently and extract claims
│
├── 05  Verify each material claim
│   ├── Code    Check identifiers, counts and missing records
│   ├── C       Check original text, tables and qualifications
│   └── Lead    Resolve disagreements against the evidence
│       ├── Supported    → Retain the claim and exact locator
│       ├── Overstated   → Narrow it and recheck affected claims
│       └── Unresolved   → Flag the gap and withhold reliance
│
└── 06  Decide what to investigate
    ├── Evidence map     → Findings, contradictions and gaps
    ├── Design shortlist → Feasible tests and failure conditions
    └── Research lead    → Record the decision and its rationale
```

### Why separate the assignments?

I want different routes into the same question. A starts with institutions and economic incentives. B starts with measurement and identification. A common [topic map](TOPICS.md) makes their omissions comparable. Giving C both bibliographies at the outset could anchor the audit to the same set of papers. I therefore ask C to save its own discovery checks first.

The agents may share a model, training material or search index. They can agree and still miss the same mistake.

## How I write the instructions

A broad request such as “find evidence that local competition reduces feathering” embeds a preferred sign and leaves the outcome ambiguous. I would replace it with a question that can fail.

> Which studies distinguish local price levels from the response to a cost fall? For each one, identify who sets the price, how the cost is measured, the comparison group, horizon and uncertainty. Locate the strongest contrary result. Give the page or exhibit supporting your interpretation and explain what the study cannot establish.

The [evidence contract](EVIDENCE.md) specifies what each researcher returns. I would record the instructions sent, any changes and which earlier outputs each agent saw.

## Following one claim

Consider a **fictional** paper comparing average pump prices across areas with different numbers of rivals. An agent reports that rivalry speeds up price cuts. Here is how I would investigate the discrepancy.

```text
Report edition  →  Table 2  →  Price in pence per litre
                               │
                               ├── Observed     Local price differences
                               ├── Missing      Timing after a cost fall
                               └── Decision     Remove the claim about speed
```

I would keep the original extraction, the correction and a link to the relevant table. I would then check every argument that relied on faster adjustment. Even the narrower finding would need a credible comparison before I could give it a causal interpretation.

The [ten evidence tables](templates/) distinguish a publication from its underlying study, and a reported finding from my interpretation. A working paper and a journal article may contain two versions of one estimate. A single article can support several distinct claims. I want the links between those records preserved when the review is updated.

## What I delegate and what I check

| Task | Allocation | Reason |
|---|---|---|
| Packaging and record checks | Local Python | Identifiers, headers and totals can be checked deterministically. |
| Discovery and extraction | Separate sessions with access to original sources | Record tool limits and distinguish an abstract from a full reading. |
| Mathematical or causal disagreement | A fresh reading with stronger reasoning where useful | Reconstruct the comparison, inspect the appendix and test the rival explanation. |
| Research design | My decision, with an explicit record of the alternatives | A persuasive summary cannot supply missing cost data or independent variation. |

I plan to prioritise original text for every accessible eligible study. If access is missing, I will record the edition, try permitted alternatives and keep an acquisition list. A source can remain in the map while its unsupported claims stay out of the decision. Institutional access alone is insufficient grounds to send restricted material to another service.

## How I would evaluate the workflow

The [evaluation guide](EVALUATION.md) defines the checks, denominators and limitations. I will separate high-impact claims from the wider audit sample and preserve first-pass mistakes after correction. Two agents can agree on an erroneous classification, so I will report agreement separately from checks against the source. I will only claim time savings if there is a credible comparison with equivalent human work.

The [offline log](workflow_log.py) summarises human judgements and resource use. It cannot decide whether a source supports a claim. Private notes and returns stay out of the repository. The [retrospective template](NOTE_TEMPLATE.md) preserves prompt changes, errors and decisions for future projects.

The [library tools](../../src/rf/library/) keep a local catalogue and read selected bibliographic records from Zotero. I track access to each document separately from permission to analyse it.

## A lesson from the design stage

My first plan gave the auditor a combined bibliography. That would have made it hard to tell which omissions the auditor could have spotted without seeing the other agents’ choices. I moved the challenge search ahead of the handover. The auditor now has to save a baseline with reasons for each inclusion before opening either return.

The pilot will let me ask which studies the other searches missed and whether those omissions changed the research shortlist. Recovery of a small baseline cannot establish that the search was exhaustive. The value of this change remains an open question.

[Back to the economics project](../../README.md) · [Assistance disclosure](../../DISCLOSURE.md) · [Research decisions](../../docs/DECISIONS.md)
