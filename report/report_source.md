# EED466 Term Project – Technical Report

## 1. Introduction and Objectives

This report documents a small, coherent data-mining workflow for the UCI Online Retail dataset: a UK-based online retailer selling mostly gift-ware, with many wholesale customers. The business narrative that connects all methods is: understand sales patterns, identify customer segments, predict near-term repeat purchasing, and discover products that are commonly bought together.

Objectives (from the EED466 term-project specification): (i) describe and clean the data with only the preprocessing the later analyses need; (ii) build a star schema and an OLAP cube with Time × Country × Product dimensions; (iii) represent customers by RFM, compute distances and run K-means; (iv) define one meaningful classification target and build a C4.5-style tree and a CN2 rule list, extract, evaluate and simplify rules; (v) check class imbalance; (vi) mine association rules from invoices; and (vii) add one optional extension, PCA, connected to the customer clustering.

Everything is reproducible with one command (python run_project.py) using a single configuration file and random_state = 42. All numbers in this report are read from files saved by that run. Libraries and their roles are listed in Section 2.4.

## 2. Dataset Description and Data Quality

### 2.1 Source and structure

The original file Online Retail.xlsx (UCI dataset 352, DOI 10.24432/C5BW33) was downloaded from the official UCI static URL and stored unchanged under data/raw/. SHA-256: 43465a06f2ccf7c8…; size 23.7 MB. It contains 541,909 rows × 8 columns (the advertised 541,909 rows were confirmed: True). The actual invoice dates run from 2010-12-01 08:26 to 2011-12-09 12:50. Important: each row is an invoice line, not a complete order; there are 25,900 distinct invoices (median 10 lines each), 4,070 stock codes, 4,372 identified customers and 38 countries. Identifiers are read as strings (CustomerID as a nullable integer without '.0' suffixes) and are never used as numeric predictors.

**Table 1. Data dictionary (attribute types).**

| attribute | type | description |
|---|---|---|
| InvoiceNo | Nominal / identifier | 6-digit invoice number; prefix 'C' marks a cancellation. One invoice has many lines. |
| StockCode | Nominal / identifier | Product (item) code; a few codes are non-merchandise (postage, fees, adjustments). |
| Description | Text / nominal | Product name as typed on the invoice line; can be missing or vary for one StockCode. |
| Quantity | Numeric (integer) | Units on the line; negative for cancellations/adjustments. |
| InvoiceDate | Datetime | Invoice date and time (minute resolution). |
| UnitPrice | Numeric (GBP) | Price per unit in pounds sterling. |
| CustomerID | Nominal / identifier (nullable) | 5-digit customer id; missing for many lines (guest/unidentified). |
| Country | Nominal | Customer country; observed. No state/city is available. |

### 2.2 Quality audit

Missing values: Description 1,454 (0.27%; all of them have UnitPrice = 0), CustomerID 135,080 (24.9%); no other column has missing values. There are 5,268 exact duplicate rows. 9,288 lines (3,836 invoices) are cancellations (InvoiceNo starting with C, case-insensitive); all have negative Quantity, and a further 1,336 non-cancellation lines also have negative Quantity (adjustments/write-offs). Quantity is negative/zero/positive for 10,624/0/531,285 lines; UnitPrice is negative/zero/positive for 2/2,515/539,392 lines. 647 stock codes carry more than one description text (643 after case/space normalisation), and three invoices start with the letter A (bad-debt adjustments).

**Table 2. Missing values per column.**

| column | missing | missing_pct |
|---|---|---|
| InvoiceNo | 0 | 0.0 |
| StockCode | 0 | 0.0 |
| Description | 1,454 | 0.268 |
| Quantity | 0 | 0.0 |
| InvoiceDate | 0 | 0.0 |
| UnitPrice | 0 | 0.0 |
| CustomerID | 135,080 | 24.927 |
| Country | 0 | 0.0 |

Non-merchandise entries were identified from observed descriptions rather than by 'alphanumeric code' alone. Codes such as POST, DOT, M, C2, D, S, BANK CHARGES, AMAZONFEE, CRUK, B and gift vouchers (gift_*) are postage, fees, discounts, manual entries or vouchers; they are flagged (IsNonMerch, 2,946 raw lines) and excluded only from product-level analyses and baskets. Alphanumeric codes such as 85123A or DCGS0003 are real merchandise and are retained.

**Table 3. Most frequent non-standard stock codes and the exclusion decision.**

| StockCode | lines | signed_amount_gbp | description | excluded_as_nonmerch |
|---|---|---|---|---|
| POST | 1,256 | 66,231 | POSTAGE | True |
| DOT | 710 | 206,245 | DOTCOM POSTAGE | True |
| M | 571 | -68,674 | Manual | True |
| C2 | 144 | 6,986 | CARRIAGE | True |
| D | 77 | -5,696 | Discount | True |
| S | 63 | -3,049 | SAMPLES | True |
| BANK CHARGES | 37 | -7,176 | Bank Charges | True |
| AMAZONFEE | 34 | -221,520 | AMAZON FEE | True |
| CRUK | 16 | -7,933 | CRUK Commission | True |
| DCGSSGIRL | 13 | 144.43 | GIRLS PARTY BAG | False |
| DCGSSBOY | 11 | 150.55 | BOYS PARTY BAG | False |
| gift_0001_20 | 10 | 167.05 | Dotcomgiftshop Gift Voucher £20.00 | True |

Outliers: the positive-purchase LineAmount has median £9.92 but a maximum of £168,470. The largest lines are two giant single-customer orders (80,995 paper-craft units and 74,215 ceramic jars) and several fee/adjustment lines. 5 of the top lines with a known customer are reversed by a same-customer cancellation of the same quantity, so they are real events that were later cancelled rather than data-entry mistakes, and they distort any monetary mean. Legitimate wholesale orders were NOT deleted; robust (log) transformations are used where distances are involved.

**Table 4. Largest invoice lines in the positive purchase view (GBP).**

| InvoiceNo | StockCode | Quantity | UnitPrice | LineAmount | Country |
|---|---|---|---|---|---|
| 581483 | 23843 | 80,995 | 2.08 | 168,470 | United Kingdom |
| 541431 | 23166 | 74,215 | 1.04 | 77,184 | United Kingdom |
| 556444 | 22502 | 60 | 649.50 | 38,970 | United Kingdom |
| 537632 | AMAZONFEE | 1 | 13,541 | 13,541 | United Kingdom |
| A563185 | B | 1 | 11,062 | 11,062 | United Kingdom |
| 551697 | POST | 1 | 8,143 | 8,143 | United Kingdom |
| 567423 | 23243 | 1,412 | 5.06 | 7,145 | United Kingdom |
| 540815 | 21108 | 3,114 | 2.10 | 6,539 | United Kingdom |

### 2.3 Analysis views, cleaning audit and revenue measures

Instead of one destructive cleaning rule, three views are used. A: audited ledger (raw minus exact duplicates; signed lines and cancellations retained and flagged). B: positive purchase view (not cancelled, Quantity > 0, UnitPrice > 0) for purchase-based OLAP, baskets and repeat-purchase labels. C: identified-customer purchase view (B with a known CustomerID) for all customer-level analyses. Exclusions are sequential and each removed row has exactly one first-hit reason (Table 5).

**Table 5. Sequential cleaning audit (row counts reconcile from raw to views A, B, C).**

| step | rows_remaining_or_view_size | rows_removed_at_step | reason |
|---|---|---|---|
| Raw file (invoice lines) | 541,909 | 0 |  |
| Remove exact duplicate rows | 536,641 | 5,268 | all 8 columns identical to an earlier row |
| A. Audited ledger | 536,641 | 0 | signed lines, cancellations kept |
| Remove cancellation invoices (prefix C) | 527,390 | 9,251 | InvoiceNo starts with C (case-insensitive) |
| Remove Quantity <= 0 (non-C) | 526,054 | 1,336 | stock write-offs / adjustments without a C invoice |
| Remove UnitPrice <= 0 | 524,878 | 1,176 | free items, bad-debt adjustments |
| B. Positive purchase view | 524,878 | 0 | Quantity>0, UnitPrice>0, not cancelled |
| Remove missing CustomerID | 392,692 | 132,186 | needed only for customer-level analyses |
| C. Identified-customer purchase view | 392,692 | 0 | B with known CustomerID |

Exact duplicates (5,268 rows) are removed in all views under the stated assumption that identical rows (same invoice, product, minute, quantity, price, customer) are accidental repeats. This is not provable, so the effect is quantified: the duplicates carry £24,574 of positive sales, i.e. 0.23% of the £10,666,685 positive sales. Separately, 5,199 InvoiceNo/StockCode pairs still occur more than once after de-duplication (different quantity, price or time); these are kept, because a product can legitimately be entered on two lines. Baskets collapse them to one item.

LineAmount = Quantity × UnitPrice in GBP. Positive purchase sales (view B) total £10,642,111. The signed ledger total (view A) is £9,726,007; cancellation lines alone sum to £-893,980. These are different measures: neither is profit (no cost data exist) and the signed total is not a reconciled accounting revenue, because cancellations may refer to invoices outside the observation window and adjustments (bad debt, Amazon fees, manual lines) are mixed in. View B still contains £394,891 of non-merchandise charges (postage, fees); product-level findings use merchandise only.

### 2.4 Software and parameters

Python 3.11.15; pandas 3.1.2 (data handling), NumPy 2.4.6, SciPy 1.17.1, scikit-learn 1.9.1 (K-means, StandardScaler, PCA, silhouette, stratified splits), Orange3 3.41.0 (CN2), mlxtend 0.25.0 (FP-Growth, association rules), Matplotlib 3.11.2 (figures), openpyxl 3.1.5 (Excel reading), python-docx/python-pptx (documents). The C4.5-style tree is our own implementation (Section 6). Seed 42 is used for sampling, splitting, K-means and PCA.

## 3. Preprocessing

Only preprocessing needed by later analyses is performed. Simple random sampling without replacement (seed 42) draws 10,000 of the 524,878 view-B lines; every row has the same inclusion probability. Table 6 compares sample and population: location statistics agree closely (UK share and missing-customer share within a few percent) whereas the mean UnitPrice differs because a few extreme prices dominate it. The main analyses use the full eligible data; the sample is only a demonstration.

**Table 6. Simple random sample versus population (view B).**

| statistic | population | sample | relative_diff_pct |
|---|---|---|---|
| mean Quantity | 10.617 | 10.384 | -2.187 |
| median Quantity | 4.000 | 3.000 | -25.000 |
| mean UnitPrice | 3.923 | 4.933 | 25.752 |
| median UnitPrice | 2.080 | 2.080 | 0.000 |
| mean LineAmount | 20.275 | 21.518 | 6.127 |
| median LineAmount | 9.920 | 9.900 | -0.202 |
| share United Kingdom (%) | 91.447 | 91.520 | 0.080 |
| share missing CustomerID (%) | 25.184 | 25.980 | 3.160 |

Discretisation. Customer Monetary (sum of positive LineAmount per identified customer) is cut into equal-frequency bins: edges are quantiles of the observed values (np.quantile with the inverted-CDF method, so edges are observed values), duplicate edges would be collapsed (here the 4 requested bins were obtained because Monetary has few ties), and bins are right-closed (lower, upper]. Equal-width binning splits the range into equal intervals; with the extremely right-skewed Monetary almost every customer falls into the first bin (Table 7, Figure 1), which is why equal-frequency is preferred for sales data.

**Table 7. Equal-frequency versus equal-width bins for customer Monetary (edges and counts).**

| method | bin | lower | upper | count | share_pct |
|---|---|---|---|---|---|
| equal-frequency | 0 | 3.750 | 306.460 | 1,085 | 25.012 |
| equal-frequency | 1 | 306.460 | 668.560 | 1,084 | 24.988 |
| equal-frequency | 2 | 668.560 | 1,661 | 1,085 | 25.012 |
| equal-frequency | 3 | 1,661 | 280,206 | 1,084 | 24.988 |
| equal-width | 0 | 3.750 | 70,054 | 4,328 | 99.769 |
| equal-width | 1 | 70,054 | 140,105 | 5 | 0.115 |
| equal-width | 2 | 140,105 | 210,155 | 3 | 0.069 |
| equal-width | 3 | 210,155 | 280,206 | 2 | 0.046 |

![Figure 1. Customers per bin under equal-frequency and equal-width discretisation.](../outputs/figures/discretisation_comparison.png)

*Figure 1. Customers per bin under equal-frequency and equal-width discretisation.*

Normalisation. Min-Max: x' = (x − min)/(max − min), result in [0,1], suited to bounded-scale methods but very sensitive to outliers. Z-score: z = (x − μ)/σ (population σ), mean 0 and unit variance, suited to distance-based methods. Table 8 shows five customers; the single extreme customer compresses the Min-Max values of the others close to 0 and has a z-score above 30 on Monetary, which motivates the log transformation used before K-means. The mapping of transformed data to analyses is in Table 9; only the features that need it are transformed.

**Table 8. Min-Max and Z-score illustration for five customers (R, F, M in original units, then scaled values; customers are labelled A–E, not by identifier).**

| customer | R | F | M | R min-max | R z | F min-max | F z | M min-max | M z |
|---|---|---|---|---|---|---|---|---|---|
| A | 298 | 1 | 3.750 | 0.796 | 2.049 | 0.000 | -0.425 | 0.000 | -0.228 |
| B | 24 | 3 | 306.460 | 0.062 | -0.691 | 0.010 | -0.165 | 0.001 | -0.194 |
| C | 22 | 4 | 668.560 | 0.056 | -0.711 | 0.014 | -0.035 | 0.002 | -0.154 |
| D | 110 | 4 | 1,660 | 0.292 | 0.169 | 0.014 | -0.035 | 0.006 | -0.043 |
| E | 2 | 73 | 280,206 | 0.003 | -0.911 | 0.346 | 8.929 | 1.000 | 30.961 |

**Table 9. Which transformed representation feeds which analysis.**

| analysis | representation used | reason |
|---|---|---|
| OLAP cube | Raw GBP amounts and counts (no transform) | Sums and averages must stay interpretable |
| K-means / distances | log1p(R,F,M) then z-score (StandardScaler) | RFM is right-skewed; distance-based method needs comparable scales |
| PCA | Same log1p + z-score matrix as K-means | PCA is scale sensitive; reuses the clustering representation |
| C4.5 / CN2 classification | Raw historical features; thresholds, medians and bins learned on TRAIN only | Trees/rules are invariant to monotone scaling; fitting on train prevents leakage |
| Association rules | Binary invoice x product presence matrix | Support/confidence/lift need item presence, not quantities |
| Min-Max / Z-score demonstration | Applied to raw R, F, M of identified customers (illustration only) | Shows formulas; the K-means pipeline uses log1p + z-score |

## 4. OLAP Cube and Multidimensional Findings

Star schema (Figure 2): FactSales (524,878 rows, one per view-B invoice line) holds InvoiceNo as a degenerate dimension, DateKey, ProductKey, CustomerKey, CountryKey, Quantity, UnitPrice and LineAmount. DimDate has the hierarchy Year → Quarter → Month → Day; DimProduct uses StockCode with the observed description and an IsMerchandise flag; DimCustomer has a key 0 'Unknown' member for lines without a CustomerID; DimCountry holds the observed country. No product categories, states or cities, and no cost data, are invented; the geographic hierarchy is therefore just Country.

![Figure 2. Star schema of the positive purchase view.](../outputs/figures/star_schema.png)

*Figure 2. Star schema of the positive purchase view.*

The cube Time(Month) × Country × Product has 66,779 non-empty cells, computed with pandas group-bys, instead of a dense Cartesian grid of 1,937,468 cells (3.4% occupancy). Measures: total positive purchase sales (GBP), total quantity, distinct invoice count and average order value AOV = sales / distinct invoices at the same grain. Distinct invoice counts are computed per cell and are not summed across products (an invoice with five products appears in five product cells); average line amount is reported separately and is not AOV.

Slice — fix Country = Germany and view by Quarter (Table 10). Dice — a sub-cube with Country ∈ {Germany, France, EIRE, Spain} and Quarter ∈ {2011Q2, 2011Q3} (Table 11). Roll-up — Month → Quarter → Year (Table 12, Table 13 and Figure 3). Drill-down — from 2011Q4 to its months and then to the days of November 2011 (Table 14, Table 15).

**Table 10. Slice: Country = Germany by Quarter.**

| Quarter | sales_gbp | quantity | invoices | lines | aov_gbp | avg_line_amount_gbp |
|---|---|---|---|---|---|---|
| 2010Q4 | 15,206 | 6,865 | 30 | 511 | 506.858 | 29.757 |
| 2011Q1 | 40,855 | 21,037 | 82 | 1,650 | 498.227 | 24.760 |
| 2011Q2 | 51,297 | 26,189 | 89 | 1,853 | 576.366 | 27.683 |
| 2011Q3 | 53,741 | 29,890 | 113 | 2,321 | 475.586 | 23.154 |
| 2011Q4 | 67,580 | 35,173 | 143 | 2,690 | 472.589 | 25.123 |

**Table 11. Dice: four countries × two quarters.**

| Country | Quarter | sales_gbp | quantity | invoices | lines | aov_gbp | avg_line_amount_gbp |
|---|---|---|---|---|---|---|---|
| EIRE | 2011Q2 | 50,438 | 25,056 | 61 | 1,538 | 826.850 | 32.794 |
| EIRE | 2011Q3 | 104,007 | 55,162 | 84 | 2,535 | 1,238 | 41.028 |
| France | 2011Q2 | 39,484 | 21,776 | 84 | 1,538 | 470.054 | 25.673 |
| France | 2011Q3 | 47,239 | 26,624 | 95 | 2,055 | 497.255 | 22.987 |
| Germany | 2011Q2 | 51,297 | 26,189 | 89 | 1,853 | 576.366 | 27.683 |
| Germany | 2011Q3 | 53,741 | 29,890 | 113 | 2,321 | 475.586 | 23.154 |
| Spain | 2011Q2 | 8,376 | 3,959 | 15 | 382 | 558.431 | 21.928 |
| Spain | 2011Q3 | 16,152 | 7,716 | 27 | 669 | 598.238 | 24.144 |

**Table 12. Roll-up from month to quarter (all countries).**

| Quarter | sales_gbp | quantity | invoices | lines | aov_gbp | avg_line_amount_gbp |
|---|---|---|---|---|---|---|
| 2010Q4 | 821,453 | 358,019 | 1,559 | 40,991 | 526.910 | 20.040 |
| 2011Q1 | 1,928,572 | 1,046,632 | 3,640 | 96,439 | 529.828 | 19.998 |
| 2011Q2 | 2,066,812 | 1,091,465 | 4,460 | 100,515 | 463.411 | 20.562 |
| 2011Q3 | 2,532,353 | 1,390,286 | 4,673 | 121,559 | 541.912 | 20.832 |
| 2011Q4 | 3,292,921 | 1,686,018 | 5,628 | 165,374 | 585.096 | 19.912 |

**Table 13. Roll-up from quarter to year (2010 contains December only).**

| Year | sales_gbp | quantity | invoices | lines | aov_gbp | avg_line_amount_gbp |
|---|---|---|---|---|---|---|
| 2010 | 821,453 | 358,019 | 1,559 | 40,991 | 526.910 | 20.040 |
| 2011 | 9,820,658 | 5,214,401 | 18,401 | 483,887 | 533.702 | 20.295 |

**Table 14. Drill-down: months of 2011Q4 (December 2011 is partial).**

| Month | sales_gbp | quantity | invoices | lines | aov_gbp | avg_line_amount_gbp |
|---|---|---|---|---|---|---|
| 2011-10 | 1,151,264 | 621,029 | 2,040 | 58,537 | 564.345 | 19.667 |
| 2011-11 | 1,503,867 | 751,377 | 2,769 | 82,004 | 543.108 | 18.339 |
| 2011-12 | 637,790 | 313,612 | 819 | 24,833 | 778.743 | 25.683 |

**Table 15. Drill-down: the seven highest-selling days of November 2011.**

| Day | sales_gbp | quantity | invoices | lines | aov_gbp | avg_line_amount_gbp |
|---|---|---|---|---|---|---|
| 2011-11-14 | 114,237 | 47,236 | 107 | 3,472 | 1,068 | 32.902 |
| 2011-11-07 | 85,705 | 31,299 | 93 | 2,022 | 921.562 | 42.386 |
| 2011-11-23 | 79,847 | 39,295 | 131 | 3,498 | 609.519 | 22.826 |
| 2011-11-29 | 72,385 | 30,809 | 135 | 4,217 | 536.184 | 17.165 |
| 2011-11-10 | 70,868 | 38,079 | 129 | 3,164 | 549.364 | 22.398 |
| 2011-11-09 | 65,880 | 38,139 | 119 | 2,650 | 553.613 | 24.860 |
| 2011-11-16 | 65,673 | 32,955 | 130 | 4,078 | 505.173 | 16.104 |

![Figure 3. Monthly positive purchase sales. The hatched December 2011 bar covers only 9 of 31 days and must not be compared with complete months.](../outputs/figures/olap_monthly_sales.png)

*Figure 3. Monthly positive purchase sales. The hatched December 2011 bar covers only 9 of 31 days and must not be compared with complete months.*

### 4.1 Findings

- Finding 1 — Strong UK concentration. The United Kingdom provides 84.6% of positive purchase sales and 90.3% of invoices. Country-level conclusions for other markets rest on far fewer invoices.
- Finding 2 — Pronounced autumn seasonality. Among complete months, 2011-11 is the peak (£1,503,867, 1.98× the complete-month median of £759,194); September–November 2011 contribute 37.1% of complete-month sales. Boundary-month warning: December 2011 contains only 9 of 31 calendar days (£637,790 sales) and its lower total, but higher AOV, must not be read as a decline; December 2010 starts on 1 December and is complete.
- Finding 3 — Wholesale-like export orders. Non-UK invoices have a pooled AOV of £845 versus £500 in the UK; among countries with at least 30 invoices the Netherlands leads (£3,037 per invoice) followed by Australia. Large AOV with few invoices suggests bulk buyers rather than typical consumers.
- Finding 4 — Product concentration. Among 3,908 merchandise products, the top 10% account for 61.9% of merchandise sales; the leading product is 22423 REGENCY CAKESTAND 3 TIER (£174,157). A single 80,995-unit order inflates the ranking of one product (PAPER CRAFT, LITTLE BIRDIE), so rankings by sales should be read together with invoice counts.

![Figure 4. Sales by country (left) and highest average order values among non-UK countries with at least 30 invoices (right).](../outputs/figures/olap_country.png)

*Figure 4. Sales by country (left) and highest average order values among non-UK countries with at least 30 invoices (right).*

![Figure 5. Top ten merchandise products by positive purchase sales.](../outputs/figures/olap_top_products.png)

*Figure 5. Top ten merchandise products by positive purchase sales.*

## 5. Similarity and Clustering

Customer representation. RFM is built from view C for 4,338 customers (scope: identified positive purchases, 2010-12-01 to 2011-12-09 (December 2011 is partial)). Recency = days from the customer's last purchase date to the reference date 2011-12-10 (one day after the last included purchase date 2011-12-09); Frequency = number of distinct invoices (not invoice lines); Monetary = sum of positive LineAmount. RFM is right-skewed (Table 16, Figure 6); log1p followed by StandardScaler is used for distances and K-means, while original RFM is kept for interpretation.

**Table 16. Skewness of RFM variables before and after log1p.**

| variable | skew_raw | skew_log1p | median | mean | max |
|---|---|---|---|---|---|
| Recency | 1.246 | -0.327 | 51.000 | 93.059 | 374.000 |
| Frequency | 12.067 | 1.209 | 2.000 | 4.272 | 209.000 |
| Monetary | 19.339 | 0.397 | 668.570 | 2,049 | 280,206 |

![Figure 6. RFM distributions before (top) and after (bottom) the log1p transformation.](../outputs/figures/rfm_distributions.png)

*Figure 6. RFM distributions before (top) and after (bottom) the log1p transformation.*

Distances. For four customers (chosen at monetary quantiles 0, 1/3, 2/3, 1) Euclidean distance d = √Σ(xᵢ − yᵢ)² and Manhattan distance d = Σ|xᵢ − yᵢ| were computed for only 6 pairs, never a full distance matrix. In raw units the distance is almost entirely Monetary (last column of Table 17), because pounds dwarf days and invoice counts; after log1p and z-scoring all three attributes contribute comparably and the distances become meaningful for segmentation. Manhattan distance is always at least the Euclidean distance and is less dominated by a single large coordinate difference.

**Table 17. Distances between four customers (labelled A–D) in raw and transformed spaces.**

| customer_a | customer_b | euclid_raw | manhattan_raw | euclid_transformed | manhattan_transformed | monetary_share_of_raw_euclid_pct |
|---|---|---|---|---|---|---|
| A | B | 482.97 | 678.93 | 4.71 | 7.51 | 63.19 |
| A | C | 1,223 | 1,486 | 5.72 | 9.30 | 94.19 |
| A | D | 280,202 | 280,570 | 10.80 | 17.54 | 100.00 |
| B | C | 803.45 | 807.45 | 1.11 | 1.79 | 100.00 |
| B | D | 279,818 | 279,891 | 6.77 | 10.03 | 100.00 |
| C | D | 279,015 | 279,084 | 5.69 | 8.24 | 100.00 |

K-means (k = 2…8, n_init = 20, random_state = 42, silhouette on all customers). Selection rule fixed before profiling: among k ≥ 3 (a binary split is too coarse for segmentation) with every cluster at least 3% of customers, choose the highest silhouette. Result: k = 3. Honest note: k = 2 has the highest silhouette overall (0.433 versus 0.337); it separates frequent from infrequent customers and is a reasonable alternative. The practical reason for k = 3 is visible in the profiles: with k = 2 one group of 1,668 frequent customers holds 85% of sales, while k = 3 isolates 762 top-value customers (median 10 invoices, 68% of sales) from a mid-value group, so retention actions can differ between them. The lower silhouette is the cost of that extra split. The elbow curve has no sharp elbow (Figure 7); inertia falls smoothly, so the silhouette and interpretability decide.

**Table 18. K-means diagnostics for k = 2…8.**

| k | inertia | silhouette | min_cluster_size | min_cluster_share | max_cluster_share |
|---|---|---|---|---|---|
| 2 | 6,477 | 0.433 | 1,668 | 0.385 | 0.615 |
| 3 | 4,858 | 0.337 | 762 | 0.176 | 0.432 |
| 4 | 3,925 | 0.334 | 731 | 0.169 | 0.355 |
| 5 | 3,269 | 0.318 | 344 | 0.079 | 0.269 |
| 6 | 2,841 | 0.315 | 295 | 0.068 | 0.229 |
| 7 | 2,533 | 0.310 | 230 | 0.053 | 0.206 |
| 8 | 2,325 | 0.302 | 217 | 0.050 | 0.195 |

![Figure 7. Elbow (inertia) and silhouette curves; the dashed line marks the selected k.](../outputs/figures/kmeans_k_selection.png)

*Figure 7. Elbow (inertia) and silhouette curves; the dashed line marks the selected k.*

Segment labels were assigned after inspecting the profiles (Table 19). They are descriptive names for unsupervised groups, not ground-truth classes.

**Table 19. Cluster profiles in original RFM units (medians) with customer and sales shares.**

| id | segment_label | customers | customers % | recency med. | freq. med. | monetary med. | monetary mean | sales % |
|---|---|---|---|---|---|---|---|---|
| 0 | Recent mid-value customers | 1,700 | 39.189 | 30.000 | 3.000 | 974.530 | 1,257 | 24.047 |
| 1 | Lapsed / low-engagement customers | 1,876 | 43.246 | 159.500 | 1.000 | 297.350 | 363.453 | 7.672 |
| 2 | Top-value loyal customers | 762 | 17.566 | 10.000 | 10.000 | 3,718 | 7,964 | 68.281 |

Interpretation: the segment 'Top-value loyal customers' is 17.6% of customers but 68.3% of positive sales; the largest group by count is the lapsed/low-engagement segment, which contributes only 7.7% of sales. Practical use: protect and reward the top-value group, re-activate recent mid-value customers, and treat lapsed customers with low-cost campaigns. Limitations: the result is sensitive to extreme customers (removing the 44 customers above the 99th monetary percentile and refitting gives an adjusted Rand index of 0.82 with the original assignment of the remaining customers), and clustering on raw units would be meaningless (smallest cluster 5 customers; ARI 0.01 versus the final solution).

![Figure 8. Customer share and sales share of each K-means segment.](../outputs/figures/cluster_shares.png)

*Figure 8. Customer share and sales share of each K-means segment.*

## 6. C4.5 Classification

### 6.1 Target definition and leakage control

There is no supplied class label, so one is defined: 'Will an existing customer make at least one positive purchase during the next 60 days?' Cutoff: end of 2011-08-31 (observation window = all view-C purchases with InvoiceDate < 2011-09-01 00:00). Outcome window: 2011-09-01 to 2011-10-30 inclusive, implemented as the half-open interval [2011-09-01, 2011-10-31) = 60 days. The data end on 2011-12-09 12:50, so the window is fully covered (last observed outcome-window purchase 2011-10-30 16:17). Eligible cohort: identified customers with at least one purchase in the observation window — 3,317 customers, one row per customer; 648 customers first appear in the outcome window and are not eligible (they have no history).

Features use observation-window rows only: recency_days at the cutoff, frequency_invoices (distinct invoices), monetary_gbp, avg_order_value_gbp, tenure_days (days since first purchase), n_distinct_products, invoices_last_90d and is_uk. Never used: CustomerID, any future count or spending, full-period features, or full-period cluster labels. Monetary is a predictor but the label is not a threshold of Monetary. Automated tests confirm that adding future transactions does not change any feature and that purchases at 2011-08-31 23:59, 2011-09-01 00:00, 2011-10-30 23:59 and 2011-10-31 00:00 fall on the correct side of the boundaries.

### 6.2 Evaluation strategy

Eligible customers are split with a stratified 60/20/20 train/validation/test split (seed 42, zero customer overlap verified). Imputation medians and CN2 bin edges are learned on training data only; trees do not need scaling and no clipping was applied. Validation data are used for hyper-parameter tuning, tree pruning and rule simplification; test labels are used only once the models are locked. A majority-class baseline is reported. Scope: this is held-out-customer evaluation at one fixed historical cutoff; it does not demonstrate performance in other calendar periods or in deployment.

**Table 20. Target class distribution per split (class 1 = purchase in the next 60 days).**

| split | customers | class0_no_purchase | class1_purchase | class0_pct | class1_pct |
|---|---|---|---|---|---|
| train | 1,990 | 1,109 | 881 | 55.729 | 44.271 |
| validation | 663 | 369 | 294 | 55.656 | 44.344 |
| test | 664 | 370 | 294 | 55.723 | 44.277 |

### 6.3 The C4.5-style classifier

sklearn's DecisionTreeClassifier implements CART; criterion='entropy' only changes the impurity measure and does not make it C4.5, so it is not used. We implemented a compact C4.5-style learner (src/c45.py): entropy H = −Σ pᵢ log₂ pᵢ; information gain = H(parent) − Σ (|Dⱼ|/|D|) H(Dⱼ); split information = −Σ (|Dⱼ|/|D|) log₂(|Dⱼ|/|D|); gain ratio = gain / split information; binary numeric thresholds at boundaries between distinct sorted values; Quinlan's heuristic that only candidate attributes with gain at least the average compete on gain ratio (avoids tiny split-information denominators); the release-8 numeric penalty gain − log₂(#thresholds)/N; minimum leaf size; maximum depth 8; deterministic ties. Thresholds are midpoints shortened to the shortest decimal that preserves the training partition.

Differences from original C4.5 (stated explicitly): numeric attributes only (no multiway nominal splits); no fractional-instance missing-value handling (no missing values occur; train medians impute); pruning is validation-based reduced-error pruning, not Quinlan's pessimistic pruning with a confidence factor; no C4.5rules MDL rule-set selection; thresholds use shortened midpoints instead of the largest training value. It is therefore a C4.5-style implementation, not the original program. Unit tests reproduce Quinlan's play-tennis numbers (entropy 0.940, gain(Outlook) 0.247, split information 1.577, gain ratio 0.156).

Tuning: minimum leaf size in {5, 10, 20, 40} chosen by validation macro-F1 after pruning (selected 5). The pruned tree has 14 leaves and depth 7 (Figure 13, Appendix B). The root split is frequency_invoices (gain 0.099, gain ratio 0.141) on training counts [1109, 881].

Extracted root-to-leaf IF–THEN rules are mutually exclusive and exhaustive. Table 31 (Appendix B) lists the rules with coverage (customers satisfying the conditions) and precision (share of those customers of the predicted class) on the original, non-resampled training customers. Rule precision is the accuracy within one rule's coverage and is not the overall classifier accuracy. Tests verify that rule-based prediction equals tree traversal.

## 7. CN2 Classification and Rule Optimisation

CN2 is the real implementation from Orange3 (Orange.classification.rules.CN2Learner), not a substitute. Settings: ordered rule list (exclusive covering: after each rule all covered training examples are removed); beam search with beam width 5; quality measure Laplace accuracy (k+1)/(n+2) for two classes (Orange's default would be entropy); significance via the likelihood-ratio statistic with alpha 0.05; minimum covered examples 20 and maximum rule length 2 chosen on validation macro-F1 from the grid min_cover ∈ {5,10,20} × max_length ∈ {2,3,4}; prediction by the first matching rule; an explicit default rule predicts the majority class of the examples left at the end. Numeric features are discretised into 4 equal-frequency bins with edges learned on the original training split (Table 21), because CN2 selectors are attribute = value tests; Orange's optional '!=' selectors are disabled so every condition is one interval. Deviations from classic CN2: Laplace instead of entropy, discretised numerics, no '!=' selectors; the search itself is Orange's.

**Table 21. Equal-frequency bin edges learned on training data (used by CN2).**

| feature | bin_edges_train_equal_frequency |
|---|---|
| recency_days | 1, 27, 76, 146, 274 |
| frequency_invoices | 1, 2, 4, 69 |
| monetary_gbp | 5.9, 256.44, 534.31, 1339.45, 176356 |
| avg_order_value_gbp | 5.9, 170.75, 285, 409.83, 77183.6 |
| tenure_days | 1, 115, 185, 255, 274 |
| n_distinct_products | 1, 13, 29, 62, 707 |
| invoices_last_90d | 0, 1, 2, 20 |
| is_uk | 0, 1 |

Table 32 (Appendix B) reports raw coverage (rows satisfying the rule alone) and effective coverage (rows for which the rule is the first match, i.e. after earlier rules removed their rows), with the corresponding precisions; the last row is the default rule. Checks: the exported rules reproduce Orange's own predictions, and the class distribution Orange recorded when learning each rule equals our effective coverage, confirming exclusive sequential covering.

### 7.1 Fair evaluation on the same test customers

Both classifiers are scored on the same 664 held-out test customers with identical settings. Test results of the variants locked from validation are in Table 22 (positive class = purchase; class order 0, 1). The majority baseline (always class 0) reaches accuracy 0.557 and macro-F1 0.358.

**Table 22. Test-set performance (selected variants, simplified rules and baseline).**

| model | variant | accuracy | macro_f1 | balanced_accuracy | precision_pos | recall_pos | f1_pos | n_rules | total_conditions |
|---|---|---|---|---|---|---|---|---|---|
| Majority baseline | train majority class | 0.557 | 0.358 | 0.500 | 0.000 | 0.000 | 0.000 |  |  |
| C4.5-style | original  [selected] | 0.669 | 0.660 | 0.659 | 0.640 | 0.575 | 0.606 | 14 | 51 |
| CN2 (Orange) | original  [selected] | 0.688 | 0.677 | 0.676 | 0.676 | 0.568 | 0.617 | 13 | 22 |
| C4.5-style | selected + simplified rules | 0.670 | 0.662 | 0.661 | 0.640 | 0.582 | 0.610 | 14 | 40 |
| CN2 (Orange) | selected + simplified rules | 0.688 | 0.678 | 0.677 | 0.673 | 0.575 | 0.620 | 13 | 20 |

**Table 23. Test confusion matrices as counts (TN, FP, FN, TP; class order 0 then 1; each sums to the test size).**

| model | tn | fp | fn | tp |
|---|---|---|---|---|
| C4.5-style | 275 | 95 | 125 | 169 |
| CN2 (Orange) | 290 | 80 | 127 | 167 |

![Figure 9. Test confusion matrices (rows = true class, columns = predicted class).](../outputs/figures/confusion_matrices_test.png)

*Figure 9. Test confusion matrices (rows = true class, columns = predicted class).*

Caveats: the validation set was reused for tuning and pruning, so validation scores are optimistic; some C4.5-style leaves contain fewer than ten customers.

### 7.2 Rule simplification

Acceptance criterion (fixed in config.yaml before any test evaluation): remove one condition from one rule if, for the WHOLE edited decision list, validation macro-F1 drops by at most 0.005 and the rule's training Laplace precision does not fall by more than 0.03. Up to six of the largest-coverage rules with at least two conditions per model were examined; rule order is never changed, so CN2 first-match semantics are preserved, and every accepted edit is tested within the complete list. For C4.5 two levels are distinguished: tree pruning (validation reduced-error pruning of subtrees, Section 6) and simplification of the extracted rules (this section). After simplification the C4.5 rules may overlap; priority is by training Laplace precision (ties by coverage), with the training majority class as fallback.

**Table 24. Accepted simplification steps: removed condition, conditions, coverage, precision and whole-list validation macro-F1.**

| algorithm | rule # | removed_condition | cond. before | cond. after | cov. before | cov. after | prec. before | prec. after | val F1 before | val F1 after |
|---|---|---|---|---|---|---|---|---|---|---|
| C4.5-style | 4 | monetary_gbp > 797.7 | 3 | 2 | 241 | 251 | 0.842 | 0.825 | 0.715 | 0.716 |
| C4.5-style | 5 | frequency_invoices <= 4 | 3 | 2 | 91 | 97 | 0.802 | 0.784 | 0.716 | 0.716 |
| C4.5-style | 5 | monetary_gbp > 536 | 2 | 1 | 97 | 498 | 0.784 | 0.781 | 0.716 | 0.716 |
| C4.5-style | 6 | frequency_invoices <= 4 | 2 | 1 | 992 | 999 | 0.725 | 0.726 | 0.716 | 0.716 |
| C4.5-style | 11 | monetary_gbp > 536 | 3 | 2 | 107 | 115 | 0.607 | 0.583 | 0.716 | 0.716 |
| C4.5-style | 11 | recency_days <= 145 | 2 | 1 | 115 | 121 | 0.583 | 0.554 | 0.716 | 0.716 |
| C4.5-style | 12 | monetary_gbp > 536 | 3 | 2 | 68 | 446 | 0.603 | 0.688 | 0.716 | 0.716 |
| C4.5-style | 12 | recency_days <= 145 | 2 | 1 | 446 | 845 | 0.688 | 0.733 | 0.716 | 0.716 |
| C4.5-style | 14 | frequency_invoices in (1, 3] | 5 | 4 | 321 | 627 | 0.533 | 0.587 | 0.716 | 0.716 |
| C4.5-style | 14 | invoices_last_90d <= 2 | 4 | 3 | 627 | 868 | 0.587 | 0.666 | 0.716 | 0.716 |
| C4.5-style | 14 | n_distinct_products > 7 | 3 | 2 | 868 | 894 | 0.666 | 0.655 | 0.716 | 0.716 |
| CN2 | 3 | tenure_days in (115, 185] | 2 | 1 | 149 | 498 | 0.799 | 0.769 | 0.709 | 0.709 |
| CN2 | 11 | frequency_invoices <= 2 | 2 | 1 | 244 | 486 | 0.328 | 0.455 | 0.709 | 0.718 |

Result: the C4.5 rule set keeps 14 rules but total conditions fall to 40; the CN2 list keeps 13 rules with 20 conditions (Table 22 rows 'selected + simplified rules'). The simplified models remain useful: validation and test performance are essentially unchanged while the rules become shorter and easier to read. Because simplification generally enlarges coverage, individual simplified rules have slightly lower precision on the rows they newly cover (Table 24); this is the expected trade-off.

## 8. Class-Imbalance Analysis

Class encoding: class 1 (positive) = at least one positive purchase in the next 60 days; class 0 = none. Class distribution (Table 20, Figure 10): class 1 has 1,469 customers (44.3%) and class 0 has 1,848 (55.7%) of the 3,317 eligible customers, almost identical in every split because of stratification. The majority class is therefore class 0, and the majority baseline predicts 'no purchase' for everyone. Criterion stated beforehand (config.yaml): imbalance is 'meaningful' when the minority class is below 35% of customers (practical rule of thumb, not a universal law). The minority class (class 1) is 44.3% (majority:minority ratio 1.26:1), so imbalance is NOT meaningful and no treatment is required; the majority baseline scores accuracy 0.56 but macro-F1 only 0.36.

![Figure 10. Target class distribution in the train, validation and test splits.](../outputs/figures/class_distribution.png)

*Figure 10. Target class distribution in the train, validation and test splits.*

## 9. Association Analysis

Transaction definition: one eligible invoice = one basket. Eligible = view-B invoices after removing non-merchandise stock codes; products are StockCode values and descriptions are display labels only. No country restriction was needed. The eligible basket universe is 19,773 invoices (187 of the 19,960 view-B invoices contained only non-merchandise lines and are excluded) with 3,908 distinct products. Repeated product lines within an invoice (5,248 lines) collapse to a single item (binary presence). Single-item invoices (1,500) stay in the support denominator because they still count toward product support although they cannot support a two-item rule. Basket size: mean 26.2, median 15, maximum 1108 products (Table 25).

**Table 25. Distribution of basket sizes (distinct merchandise products per invoice).**

| basket_size | baskets | share_pct |
|---|---|---|
| 1 | 1,500 | 7.586 |
| 2 | 813 | 4.112 |
| 3-5 | 2,041 | 10.322 |
| 6-10 | 3,002 | 15.182 |
| 11-20 | 4,994 | 25.257 |
| 21-50 | 5,327 | 26.941 |
| >50 | 2,096 | 10.600 |

Formulas, with N baskets: support(A⇒C) = n(A∪C)/N; confidence = n(A∪C)/n(A); lift = confidence / (n(C)/N). Lift above 1 means the consequent appears more often with A than on average; it is not causation. FP-Growth (mlxtend, sparse input) was run with minimum support 0.01 (198 baskets), minimum confidence 0.5 and maximum itemset length 3. Candidate thresholds 0.02/0.015/0.01 gave 61, 205, 801 rules; 0.01 was kept because it is still computationally trivial and surfaces the product families (Table 26). Result: 1,981 frequent itemsets (of length 1, 2 and 3: 829, 894, 258) and 801 rules.

**Table 26. Number of itemsets and rules for candidate minimum supports.**

| min_support | frequent_itemsets | rules_conf_ge_0.5 |
|---|---|---|
| 0.020 | 389 | 61 |
| 0.015 | 756 | 205 |
| 0.010 | 1,981 | 801 |

Ranking: rules with lift ≥ 1.5 are ranked by the mean of the ranks of support, confidence and lift (to avoid showcasing very rare high-lift rules), and the reverse direction of a symmetric pair is dropped. Table 27 lists the top ten rules; metrics were re-computed directly from basket counts for the first three rules and match exactly (outputs/tables/association_manual_verification.csv; also unit-tested).

**Table 27. Top association rules (support, confidence, lift and number of supporting baskets).**

| rule | support | confidence | lift | supporting_baskets |
|---|---|---|---|---|
| 22698 (PINK REGENCY TEACUP AND SAUCER) + 22699 (ROSES REGENCY TEACUP AND SAUCER)  ⇒  22697 (GREEN REGENCY TEACUP AND SAUCER) | 0.027 | 0.905 | 17.659 | 541 |
| 21086 (SET/6 RED SPOTTY PAPER CUPS)  ⇒  21094 (SET/6 RED SPOTTY PAPER PLATES) | 0.018 | 0.818 | 30.682 | 350 |
| 23171 (REGENCY TEA PLATE GREEN)  ⇒  23170 (REGENCY TEA PLATE ROSES) | 0.016 | 0.837 | 37.203 | 319 |
| 22698 (PINK REGENCY TEACUP AND SAUCER)  ⇒  22697 (GREEN REGENCY TEACUP AND SAUCER) | 0.032 | 0.826 | 16.126 | 632 |
| 84596F (SMALL MARSHMALLOWS PINK BOWL)  ⇒  84596B (SMALL DOLLY MIX DESIGN ORANGE BOWL) | 0.018 | 0.802 | 30.391 | 349 |
| 23172 (REGENCY TEA PLATE PINK)  ⇒  23171 (REGENCY TEA PLATE GREEN) | 0.014 | 0.911 | 47.303 | 278 |
| 22423 (REGENCY CAKESTAND 3 TIER) + 22698 (PINK REGENCY TEACUP AND SAUCER)  ⇒  22697 (GREEN REGENCY TEACUP AND SAUCER) | 0.017 | 0.875 | 17.079 | 343 |
| 22578 (WOODEN STAR CHRISTMAS SCANDINAVIAN)  ⇒  22577 (WOODEN HEART CHRISTMAS SCANDINAVIAN) | 0.020 | 0.758 | 27.852 | 388 |
| 23172 (REGENCY TEA PLATE PINK)  ⇒  23170 (REGENCY TEA PLATE ROSES) | 0.014 | 0.882 | 39.189 | 269 |
| 23170 (REGENCY TEA PLATE ROSES) + 23172 (REGENCY TEA PLATE PINK)  ⇒  23171 (REGENCY TEA PLATE GREEN) | 0.013 | 0.948 | 49.197 | 255 |

Interpretation: the strongest patterns are product families sold in colour or design variants — Regency teacup-and-saucer colours (pink + roses ⇒ green: confidence about 0.9, lift above 17), Regency tea-plate colours, spotty paper cups with paper plates, and Christmas wooden hearts/stars. This is useful for bundling, co-placement on the website and stock planning. Caution: the patterns reflect a retailer with many wholesale customers who buy complete sets, so they may not transfer to consumer retailers; association does not establish causation.

![Figure 11. Support, confidence and lift for all mined rules.](../outputs/figures/association_scatter.png)

*Figure 11. Support, confidence and lift for all mined rules.*

## 10. Optional Extension: PCA

PCA is applied to the same standardised log1p RFM matrix used by K-means. The first component explains 75.1% of the variance and the first two 93.9% (three components trivially 100% since there are three features; Table 28). The 2-D projection coloured by K-means cluster (Figure 12) shows that the clusters are arranged along the first component, which mostly contrasts loyal high-value customers with lapsed ones. PCA is used for visualisation only: it does not independently validate the clusters, and apparent overlap in two dimensions does not prove or disprove the grouping.

**Table 28. PCA explained variance.**

| component | explained_variance_ratio | cumulative |
|---|---|---|
| PC1 | 0.751 | 0.751 |
| PC2 | 0.187 | 0.939 |
| PC3 | 0.061 | 1.000 |

**Table 29. PCA loadings of the three log-RFM features.**

| feature | PC1 | PC2 | PC3 |
|---|---|---|---|
| log1p_Recency | -0.512 | 0.850 | 0.126 |
| log1p_Frequency | 0.618 | 0.262 | 0.741 |
| log1p_Monetary | 0.597 | 0.458 | -0.659 |

![Figure 12. PCA projection of customers coloured by K-means cluster.](../outputs/figures/pca_clusters.png)

*Figure 12. PCA projection of customers coloured by K-means cluster.*

## 11. Integrated Findings, Limitations and Conclusion

Integrated view. OLAP shows a UK-centred, seasonal business with wholesale-like export orders; RFM clustering shows that a small loyal segment (17.6% of customers) delivers 68.3% of sales; the classification rules indicate that frequent, recently active customers are likely to buy again within 60 days while one-time or long-dormant customers are not — consistent with the RFM segments; and association rules show that product variants are bought together, supporting bundle and display decisions. These links are descriptive consistency checks, not causal claims or evidence of deployment performance.

Main limitations:

- Single retailer, December 2010 – December 2011: findings are historical and retailer-specific; one year cannot establish seasonality beyond a single cycle.
- Missing customer identities: 24.9% of lines have no CustomerID and are excluded from customer analyses; those customers may behave differently.
- Purchase-only versus signed-ledger interpretation: view B ignores cancellations/returns, so sales are gross of returns; signed totals are not reconciled revenue and nothing here is profit.
- Wholesale outliers and non-merchandise charges inflate monetary means and individual product rankings; robust transformations and medians mitigate this but do not remove it.
- Incomplete boundary month: December 2011 covers 9 days; it must not be compared with complete months.
- Fixed-cutoff classification: one cutoff and one held-out customer sample; test size of a few hundred customers gives wide uncertainty and no evidence about other periods; the validation set was reused for tuning.
- C4.5 and CN2 differ from the originals (validation reduced-error pruning, no C4.5rules, Laplace instead of entropy, discretised numerics, no '!=' selectors); k = 2 has a higher silhouette than the chosen k = 3.
- Rule sets learned on small leaves are unstable, and no retraining-based or repeated-cutoff validation was computed.

Conclusion. The project delivers a reproducible, tested pipeline in which each method is matched to an appropriate data representation, results are reconciled to explicit data views, leakage is controlled by construction and tests, and weaknesses are reported rather than hidden. Natural next steps would be repeated rolling cutoffs, pessimistic-error pruning or the original C4.5 release, and incorporating returns into a customer-level net value.

## Acknowledgments

This report was prepared by the EED466 project group: Faris Kishtah, Nour El-Din, Abdelrahman Fawzy, Abdelrahman Kamel, Abraam Albert, Mohamed Ashraf. The analysis uses the UCI Online Retail dataset donated by Daqing Chen (see References).

## References

- Chen, D. (2015). Online Retail [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5BW33
- Chen, D., Sain, S. L., & Guo, K. (2012). Data mining for the online retail industry: A case study of RFM model-based customer segmentation using data mining. Journal of Database Marketing & Customer Strategy Management, 19(3), 197–208.
- Quinlan, J. R. (1993). C4.5: Programs for Machine Learning. Morgan Kaufmann.
- Quinlan, J. R. (1996). Improved use of continuous attributes in C4.5. Journal of Artificial Intelligence Research, 4, 77–90.
- Clark, P., & Niblett, T. (1989). The CN2 induction algorithm. Machine Learning, 3(4), 261–283.
- Clark, P., & Boswell, R. (1991). Rule induction with CN2: Some recent improvements. In Machine Learning – EWSL-91 (LNAI 482, pp. 151–163). Springer.
- Demšar, J., et al. (2013). Orange: Data mining toolbox in Python. Journal of Machine Learning Research, 14, 2349–2353.
- Agrawal, R., Imieliński, T., & Swami, A. (1993). Mining association rules between sets of items in large databases. Proc. ACM SIGMOD, 207–216.
- Han, J., Pei, J., & Yin, Y. (2000). Mining frequent patterns without candidate generation. Proc. ACM SIGMOD, 1–12.
- Han, J., Kamber, M., & Pei, J. (2012). Data Mining: Concepts and Techniques (3rd ed.). Morgan Kaufmann.
- Kimball, R., & Ross, M. (2013). The Data Warehouse Toolkit (3rd ed.). Wiley.
- Lloyd, S. P. (1982). Least squares quantization in PCM. IEEE Transactions on Information Theory, 28(2), 129–137.
- Rousseeuw, P. J. (1987). Silhouettes: A graphical aid to the interpretation and validation of cluster analysis. Journal of Computational and Applied Mathematics, 20, 53–65.
- Jolliffe, I. T. (2002). Principal Component Analysis (2nd ed.). Springer.
- Pedregosa, F., et al. (2011). Scikit-learn: Machine learning in Python. Journal of Machine Learning Research, 12, 2825–2830.
- Raschka, S. (2018). MLxtend: Providing machine learning and data science utilities and extensions to Python's scientific computing stack. Journal of Open Source Software, 3(24), 638.
- McKinney, W. (2010). Data structures for statistical computing in Python. Proc. 9th Python in Science Conference, 56–61.
- Harris, C. R., et al. (2020). Array programming with NumPy. Nature, 585, 357–362.
- Hunter, J. D. (2007). Matplotlib: A 2D graphics environment. Computing in Science & Engineering, 9(3), 90–95.

## Appendix A. Reproducibility and Verification

Run: python run_project.py --tests (creates all outputs, runs 17 programmatic checks and the pytest suite). Table 30 lists the programmatic checks recorded in outputs/run_manifest.json.

**Table 30. Programmatic verification checks recorded in the run manifest.**

| check | passed |
|---|---|
| views_reconcile_raw_to_B | yes |
| views_reconcile_B_to_C | yes |
| olap_fact_total_equals_view_B | yes |
| olap_country_cube_total_equals_view_B | yes |
| olap_month_cube_total_equals_view_B | yes |
| aov_is_sales_over_distinct_invoices | yes |
| product_level_invoice_counts_not_additive | yes |
| features_use_only_pre_outcome_rows | yes |
| outcome_rows_inside_window | yes |
| outcome_window_covered_by_data | yes |
| no_customer_overlap_between_splits | yes |
| splits_cover_all_eligible_customers | yes |
| preprocessing_fitted_on_train_only | yes |
| both_classifiers_scored_on_identical_test_customers | yes |
| confusion_totals_equal_test_size | yes |
| association_metrics_match_direct_counts | yes |
| all_registered_outputs_exist | yes |

## Appendix B. Decision Tree and Rule Sets (training customers)

**Table 31. C4.5-style rules before simplification (training customers): coverage and precision.**

| order | rule | raw_coverage | raw_precision |
|---|---|---|---|
| 1 | IF frequency_invoices > 13 AND monetary_gbp > 797.7 THEN class=1 | 62 | 1.000 |
| 2 | IF frequency_invoices in (1, 3] AND monetary_gbp > 536 AND recency_days <= 145 AND invoices_last_90d <= 2 AND n_distinct_products <= 7 THEN class=0 | 7 | 1.000 |
| 3 | IF frequency_invoices in (4, 13] AND monetary_gbp > 797.7 AND invoices_last_90d <= 1 AND tenure_days <= 269 AND recency_days > 40 THEN class=1 | 39 | 0.897 |
| 4 | IF frequency_invoices in (4, 13] AND monetary_gbp > 797.7 AND invoices_last_90d > 1 THEN class=1 | 241 | 0.842 |
| 5 | IF frequency_invoices <= 4 AND monetary_gbp > 536 AND recency_days > 145 THEN class=0 | 91 | 0.802 |
| 6 | IF frequency_invoices <= 4 AND monetary_gbp <= 536 THEN class=0 | 992 | 0.725 |
| 7 | IF frequency_invoices in (1, 3] AND monetary_gbp > 536 AND recency_days <= 145 AND invoices_last_90d > 2 THEN class=1 | 12 | 0.750 |
| 8 | IF frequency_invoices in (4, 5] AND monetary_gbp > 797.7 AND invoices_last_90d <= 1 AND tenure_days <= 269 AND recency_days <= 40 THEN class=0 | 8 | 0.750 |
| 9 | IF frequency_invoices in (4, 13] AND monetary_gbp > 797.7 AND invoices_last_90d <= 1 AND tenure_days > 269 THEN class=0 | 15 | 0.667 |
| 10 | IF frequency_invoices > 4 AND monetary_gbp <= 797.7 THEN class=0 | 22 | 0.636 |
| 11 | IF frequency_invoices in (3, 4] AND monetary_gbp > 536 AND recency_days <= 145 THEN class=1 | 107 | 0.607 |
| 12 | IF frequency_invoices <= 1 AND monetary_gbp > 536 AND recency_days <= 145 THEN class=0 | 68 | 0.603 |
| 13 | IF frequency_invoices in (5, 13] AND monetary_gbp > 797.7 AND invoices_last_90d <= 1 AND tenure_days <= 269 AND recency_days <= 40 THEN class=1 | 5 | 0.600 |
| 14 | IF frequency_invoices in (1, 3] AND monetary_gbp > 536 AND recency_days <= 145 AND invoices_last_90d <= 2 AND n_distinct_products > 7 THEN class=1 | 321 | 0.533 |
| 15 | DEFAULT -> class=0 | 0 |  |

**Table 32. CN2 ordered rules before simplification (training customers): raw/effective coverage and precision; last row = default rule.**

| order | rule | raw_coverage | effective_coverage | raw_precision | effective_precision |
|---|---|---|---|---|---|
| 1 | IF invoices_last_90d > 2 AND tenure_days > 255 THEN class=1 | 131 | 131 | 0.916 | 0.916 |
| 2 | IF recency_days > 146 THEN class=0 | 491 | 491 | 0.778 | 0.778 |
| 3 | IF monetary_gbp <= 256.44 AND tenure_days in (115, 185] THEN class=0 | 149 | 63 | 0.799 | 0.873 |
| 4 | IF monetary_gbp > 1339.45 AND avg_order_value_gbp in (170.75, 285] THEN class=1 | 71 | 39 | 0.859 | 0.872 |
| 5 | IF monetary_gbp > 1339.45 AND invoices_last_90d > 2 THEN class=1 | 212 | 71 | 0.882 | 0.803 |
| 6 | IF avg_order_value_gbp <= 170.75 AND recency_days in (76, 146] THEN class=0 | 133 | 91 | 0.789 | 0.758 |
| 7 | IF frequency_invoices > 4 THEN class=1 | 392 | 150 | 0.811 | 0.753 |
| 8 | IF tenure_days <= 115 AND avg_order_value_gbp in (170.75, 285] THEN class=0 | 98 | 95 | 0.724 | 0.747 |
| 9 | IF monetary_gbp <= 256.44 THEN class=0 | 498 | 93 | 0.769 | 0.677 |
| 10 | IF tenure_days <= 115 AND n_distinct_products <= 13 THEN class=0 | 184 | 44 | 0.717 | 0.727 |
| 11 | IF frequency_invoices <= 2 AND tenure_days in (185, 255] THEN class=1 | 244 | 69 | 0.328 | 0.609 |
| 12 | IF n_distinct_products in (13, 29] AND tenure_days in (185, 255] THEN class=0 | 111 | 20 | 0.649 | 0.800 |
| 13 | IF frequency_invoices in (2, 4] THEN class=1 | 367 | 275 | 0.499 | 0.560 |
| 14 | DEFAULT -> class=0 | 358 | 358 | 0.575 | 0.575 |

**Table 33. C4.5-style simplified rules (training customers).**

| order | rule | raw_coverage | effective_coverage | raw_precision |
|---|---|---|---|---|
| 1 | IF frequency_invoices > 13 AND monetary_gbp > 797.7 THEN class=1 | 62 | 62 | 1.000 |
| 2 | IF frequency_invoices in (1, 3] AND monetary_gbp > 536 AND recency_days <= 145 AND invoices_last_90d <= 2 AND n_distinct_products <= 7 THEN class=0 | 7 | 7 | 1.000 |
| 3 | IF frequency_invoices in (4, 13] AND monetary_gbp > 797.7 AND invoices_last_90d <= 1 AND tenure_days <= 269 AND recency_days > 40 THEN class=1 | 39 | 39 | 0.897 |
| 4 | IF frequency_invoices in (4, 13] AND invoices_last_90d > 1 THEN class=1 | 251 | 251 | 0.825 |
| 5 | IF recency_days > 145 THEN class=0 | 498 | 494 | 0.781 |
| 6 | IF monetary_gbp <= 536 THEN class=0 | 999 | 595 | 0.726 |
| 7 | IF frequency_invoices in (1, 3] AND monetary_gbp > 536 AND recency_days <= 145 AND invoices_last_90d > 2 THEN class=1 | 12 | 12 | 0.750 |
| 8 | IF frequency_invoices in (4, 5] AND monetary_gbp > 797.7 AND invoices_last_90d <= 1 AND tenure_days <= 269 AND recency_days <= 40 THEN class=0 | 8 | 8 | 0.750 |
| 9 | IF frequency_invoices in (4, 13] AND monetary_gbp > 797.7 AND invoices_last_90d <= 1 AND tenure_days > 269 THEN class=0 | 15 | 14 | 0.667 |
| 10 | IF frequency_invoices > 4 AND monetary_gbp <= 797.7 THEN class=0 | 22 | 7 | 0.636 |
| 11 | IF frequency_invoices in (3, 4] THEN class=1 | 121 | 107 | 0.554 |
| 12 | IF frequency_invoices <= 1 THEN class=0 | 845 | 68 | 0.733 |
| 13 | IF frequency_invoices in (5, 13] AND monetary_gbp > 797.7 AND invoices_last_90d <= 1 AND tenure_days <= 269 AND recency_days <= 40 THEN class=1 | 5 | 5 | 0.600 |
| 14 | IF monetary_gbp > 536 AND recency_days <= 145 THEN class=1 | 894 | 321 | 0.655 |
| 15 | DEFAULT -> class=0 | 0 | 0 |  |

**Table 34. CN2 simplified rules (training customers).**

| order | rule | raw_coverage | effective_coverage | raw_precision |
|---|---|---|---|---|
| 1 | IF invoices_last_90d > 2 AND tenure_days > 255 THEN class=1 | 131 | 131 | 0.916 |
| 2 | IF recency_days > 146 THEN class=0 | 491 | 491 | 0.778 |
| 3 | IF monetary_gbp <= 256.44 THEN class=0 | 498 | 265 | 0.769 |
| 4 | IF monetary_gbp > 1339.45 AND avg_order_value_gbp in (170.75, 285] THEN class=1 | 71 | 39 | 0.859 |
| 5 | IF monetary_gbp > 1339.45 AND invoices_last_90d > 2 THEN class=1 | 212 | 71 | 0.882 |
| 6 | IF avg_order_value_gbp <= 170.75 AND recency_days in (76, 146] THEN class=0 | 133 | 41 | 0.789 |
| 7 | IF frequency_invoices > 4 THEN class=1 | 392 | 150 | 0.811 |
| 8 | IF tenure_days <= 115 AND avg_order_value_gbp in (170.75, 285] THEN class=0 | 98 | 36 | 0.724 |
| 9 | IF monetary_gbp <= 256.44 THEN class=0 | 498 | 0 | 0.769 |
| 10 | IF tenure_days <= 115 AND n_distinct_products <= 13 THEN class=0 | 184 | 44 | 0.717 |
| 11 | IF tenure_days in (185, 255] THEN class=1 | 486 | 192 | 0.455 |
| 12 | IF n_distinct_products in (13, 29] AND tenure_days in (185, 255] THEN class=0 | 111 | 0 | 0.649 |
| 13 | IF frequency_invoices in (2, 4] THEN class=1 | 367 | 172 | 0.499 |
| 14 | DEFAULT -> class=0 | 358 | 358 | 0.575 |

![Figure 13. Pruned C4.5-style tree; leaf boxes show training counts [class 0, class 1].](../outputs/figures/c45_tree.png)

*Figure 13. Pruned C4.5-style tree; leaf boxes show training counts [class 0, class 1].*
