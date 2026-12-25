# M7 ? AI Judgment and Human Validation
## NightPulse AI | Zippto Midnight Delivery Analysis

### 1. Where AI Helped

AI was used as a development and analytical assistant during the project.

- Helped structure the data-cleaning and analytics workflow.
- Assisted in writing and debugging Python code for business metrics.
- Helped design the experiment comparison, confidence intervals and weekly trend analysis.
- Assisted in interpreting business results and preparing the CFO decision memo.
- Helped identify methodological limitations that needed to be disclosed.

AI assistance supported the development process. The reported business metrics are calculated by the project's Python analytics pipeline, not generated or guessed by a language model.

### 2. How AI Output Was Verified

AI-generated code and interpretations were not accepted blindly.

- Python syntax was checked using `py_compile`.
- The analytics engine was executed against the cleaned project datasets.
- The generated JSON report was inspected to verify all 12 business answers.
- Data-quality counts and canonical delivered-order totals were checked against the cleaning outputs.
- Experiment group sizes, order counts, conversion, AOV and contribution metrics were inspected directly from the generated report.
- API filters were tested with live HTTP responses.
- Dashboard metrics were checked against backend results.

### 3. One Place Where AI Could Be Wrong

A balanced experiment group size does not prove that random assignment was implemented correctly or that customer characteristics were balanced.

The allocation split was approximately 50.23% versus 49.77%, and its group-size balance test was not statistically significant. This supports numerical balance under a 50:50 assumption, but it does not independently verify the randomization process or covariate balance.

Therefore, the project reports this as an allocation-balance check, not proof of randomization. Treatment exposure and redemption logs were also unavailable, so the observed post-assignment difference is not presented as definitive causal impact.

During development, an AI-assisted code patch also introduced an indentation error. The Python compiler detected it before the analytics run, and the duplicate code block was corrected before regenerating the report. This reinforced the need for executable validation.

### 4. Human Judgment and Final Responsibility

Human review was necessary to:
- Decide which data-quality issues required correction.
- Define the IST-based midnight delivery window.
- Exclude the assignment date when exact assignment times were unavailable.
- Interpret negative night contribution after allocating fixed store-night costs.
- Avoid treating observed experiment differences as proven causal effects.
- Decide against recommending an immediate blanket free-delivery rollout.

### 5. Final Principle

AI accelerated coding, debugging and interpretation, but it was not treated as the source of truth. Reproducible Python calculations, dataset checks, API tests and human judgment were used to validate the final business conclusions.

**NightPulse AI follows an AI-assisted, evidence-verified approach to business decision support.**
