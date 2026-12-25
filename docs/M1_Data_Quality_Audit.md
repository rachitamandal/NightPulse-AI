\# NightPulse AI – M1 Data Quality Audit Report



\## 1. Executive Summary



The raw Zippto dataset contains 340,249 order transaction rows covering a 16-week analysis period.



A conservative data-cleaning pipeline was implemented to improve data consistency while preserving legitimate financial records.



The cleaning process includes:

\- Exact duplicate removal.

\- Test-order exclusion.

\- City-name standardization.

\- UTC-to-IST timestamp conversion.

\- Refund preservation and validation.

\- Repeated order-ID investigation.

\- Missing-value analysis.



The original raw dataset files were not modified.



\## 2. Dataset Overview



| Dataset | Records |

|---|---:|

| Orders (raw) | 340,249 |

| Customers | 42,000 |

| Stores | 28 |

| Riders | 240 |

| Experiment assignments | 42,000 |

| Hourly rider cost records | 24 |



\## 3. Data Quality Issues and Resolutions



\### 3.1 Exact Duplicate Rows



\*\*Issue:\*\* The raw orders dataset contained identical duplicate records.



| Metric | Count |

|---|---:|

| Raw rows | 340,249 |

| Exact duplicate rows removed | 1,133 |

| Rows after deduplication | 339,116 |



\*\*Resolution:\*\* Used pandas `drop\_duplicates(keep="first")` to remove exact duplicate rows only.



No business-field-based assumptions were used during this initial operation.



\### 3.2 Test Orders



\*\*Issue:\*\* Test transactions could distort operational and financial metrics.



| Metric | Count |

|---|---:|

| Raw test-flagged rows | 917 |

| Test rows removed after deduplication | 911 |

| Test rows already removed as exact duplicates | 6 |

| Final cleaned transaction rows | 338,205 |



\*\*Resolution:\*\* Excluded records whose `is\_test` values represented true, 1, yes or y.



\### 3.3 Inconsistent City Names



\*\*Issue:\*\* The dataset contained 13 different spellings and aliases for four cities.



| Standard city | Raw variants and counts | Standardized total |

|---|---|---:|

| Bengaluru | Bengaluru (80,300), bengaluru (11,624), Bangalore (11,578), BLR (11,501) | 115,003 |

| Mumbai | Mumbai (72,839), mumbai (15,577), Bombay (15,687) | 104,103 |

| Gurugram | Gurugram (42,640), gurugram (9,088), Gurgaon (9,228) | 60,956 |

| Hyderabad | Hyderabad (42,111), hyderabad (9,041), Hyd (9,035) | 60,187 |

| \*\*Total\*\* | \*\*13 variants\*\* | \*\*340,249\*\* |



\*\*Resolution:\*\* Standardized all known aliases into four canonical city names:

\- Bengaluru

\- Mumbai

\- Gurugram

\- Hyderabad



Leading/trailing spaces and capitalization differences were normalized.



\### 3.4 Mixed UTC and IST Timestamps



\*\*Issue:\*\* The raw dataset contained both explicitly timezone-stamped UTC timestamps and timestamps without timezone information.



| Metric | Rows |

|---|---:|

| Total raw rows | 340,249 |

| Explicit UTC (`Z`) timestamps | 102,224 |

| Timestamps without timezone information | 238,025 |

| UTC-stamped rows converted after deduplication and test exclusion | 101,790 |

| Invalid timestamps after parsing | 0 |



\*\*Resolution:\*\*

\- Explicit UTC timestamps were parsed as timezone-aware timestamps.

\- These timestamps were converted to `Asia/Kolkata` (IST).

\- Timestamps without timezone information were assumed to be already in IST.

\- Naive timestamps were not incorrectly interpreted as UTC.



\#### Midnight-Window Impact



The business defines night orders as orders created between 00:00 and 04:00 IST.



A comparison of the 102,224 UTC-stamped raw rows produced the following results:



| Classification | Rows |

|---|---:|

| Night according to UTC clock | 7,504 |

| Night according to IST clock | 10,206 |

| Day in UTC but night in IST | 10,206 |

| Night in UTC but day in IST | 7,504 |

| Total rows changing classification | 17,710 |



\*\*Business impact:\*\* 17,710 out of 102,224 UTC-stamped rows (17.32%) changed their night/day classification after conversion to IST.



This demonstrates that using UTC directly would materially distort the analysis of midnight-to-4 AM delivery operations.



These figures represent raw timestamp classifications, not final delivered-order counts.



\### 3.5 Refund Records and Negative GMV



\*\*Issue:\*\* Refund transactions were represented as separate negative-GMV records and needed to be preserved for financial calculations.



| Validation | Count |

|---|---:|

| Raw rows with REFUNDED status | 10,128 |

| Refund records retained after cleaning | 10,086 |

| Refund records with negative GMV | 10,086 |

| Refund records with zero or positive GMV | 0 |

| Refund records matched to original delivered orders | 10,086 |

| Unmatched refund records | 0 |



\*\*Resolution:\*\*

\- Preserved refund transactions in `refund\_records.csv`.

\- Retained their negative GMV values.

\- Linked refund IDs to original delivered order IDs by removing the `-R` suffix for validation.

\- Did not automatically delete refund records as duplicates.



All 10,086 cleaned refund records successfully matched an original delivered order.



\### 3.6 Repeated Order IDs



\*\*Issue:\*\* Some order IDs appeared multiple times across transaction records and source systems.



| Metric | Count |

|---|---:|

| Repeated order-ID rows retained for review in cleaned transactions | 2,558 |

| Repeated delivered order IDs identified during analytics | 2,413 |

| Conflicting delivered business records found | 0 |



\*\*Resolution:\*\* Repeated order IDs were retained during initial cleaning.



The analytics engine subsequently validates business-field consistency before canonicalizing delivered orders. The `source\_system` field is excluded from business-data comparison, and source-system provenance is preserved.



Exact duplicate rows and repeated order IDs are treated as separate data-quality issues.



\### 3.7 Missing Values



\*\*Issue:\*\* Missing values were identified in `promo\_code` and `delivered\_minutes`.



The following breakdown was calculated using 338,205 cleaned transaction rows.



| Status | Missing promo\_code | Missing delivered\_minutes |

|---|---:|---:|

| DELIVERED | 261,990 | 0 |

| CANCELLED | 7,127 | 8,725 |

| REFUNDED | 10,086 | 10,086 |

| \*\*Total\*\* | \*\*279,203\*\* | \*\*18,811\*\* |



\*\*Resolution and interpretation:\*\*

\- Promo codes are optional; missing values were preserved.

\- Cancelled and refunded transactions may not have delivery-duration values.

\- All 319,394 delivered transaction rows had a populated `delivered\_minutes` field.

\- No rows were deleted simply because optional or status-dependent fields were missing.



Therefore, missing delivery-time values did not affect the delivered-order on-time calculation.



\## 4. Before-and-After Row Reconciliation



| Processing stage | Rows |

|---|---:|

| Raw orders | 340,249 |

| After exact deduplication | 339,116 |

| After test-order exclusion | 338,205 |

| Cleaned transaction rows | 338,205 |

| Delivered transaction rows | 319,394 |

| Refund transaction rows | 10,086 |

| Cancelled transaction rows | 8,725 |



Final reconciliation:



319,394 + 10,086 + 8,725 = 338,205 cleaned transaction rows.



\## 5. Cleaning Pipeline and Output Files



The cleaning pipeline generates:



1\. `datasets/processed/cleaned\_orders\_all.csv`

2\. `datasets/processed/delivered\_orders.csv`

3\. `datasets/processed/refund\_records.csv`

4\. `backend/python-engine/reports/cleaning\_report.json`



The original files in `datasets/raw/` remain unchanged.



The cleaning pipeline is implemented in:



`backend/python-engine/src/data\_cleaning/clean\_dataset.py`



\## 6. Validation Summary



| Validation | Result |

|---|---|

| Exact duplicate removal | 1,133 rows |

| Test-order exclusion | 911 additional rows |

| Standardized city names | 4 |

| Invalid timestamps | 0 |

| UTC-to-IST conversion | Applied |

| Refund linkage | 10,086 / 10,086 matched |

| Delivered-time completeness | 100% |

| Raw source files modified | No |



\## 7. Limitations and Assumptions



1\. Timestamps without explicit timezone information are assumed to represent IST, based on the dataset's operating context.

2\. UTC-versus-IST classification comparisons use raw timestamp rows and do not represent final delivered-order counts.

3\. Missing promo codes are not assumed to mean missing discounts. Financial discount values are stored separately.

4\. Repeated order IDs are not automatically equivalent to exact duplicate rows.

5\. Refund records are treated as separate negative financial transactions and linked to their original delivered orders.

6\. The raw REFUNDED status count and cleaned refund-record count differ because deduplication and test-order exclusion occur before final cleaning outputs are generated.



\## 8. Conclusion



The cleaning pipeline established a consistent foundation for NightPulse AI's business analysis.



It removed exact duplicate rows and test transactions, standardized city names, converted explicit UTC timestamps into IST, preserved refund records and validated missing values.



The most material data-quality issue was timezone inconsistency: 17,710 UTC-stamped raw rows changed night/day classification after conversion to IST.



These cleaning and validation steps improve the reliability of subsequent unit economics, experiment analysis, business-question answers and dashboard reporting.

