# Speaker notes and timing (target 9 minutes)

Estimated total: 9.5 minutes for 12 slides (8–10 min target). Split speaking time evenly across group members.

## Slide 1: Online Retail: sales patterns, segments, repeat purchase, baskets  (~0.5 min)

Introduce the four-part narrative: understand sales patterns, identify customer segments, predict near-term repeat purchasing, find products bought together. Dataset is UCI Online Retail (ID 352), a UK online gift retailer, Dec 2010 to Dec 2011.

## Slide 2: Data quality and analysis views  (~0.8 min)

Missing CustomerID is about a quarter of lines; those rows stay in sales analyses and baskets but are excluded from customer analyses. 5,268 exact duplicates removed, effect quantified at about 0.23% of sales. Three views instead of one destructive cleaning rule. Revenue is LineAmount in GBP, never profit.

## Slide 3: Preprocessing demonstrations  (~0.6 min)

Simple random sample without replacement, equal-frequency discretisation versus equal-width, and Min-Max versus z-score. Equal-width puts almost every customer in bin 0 because Monetary is extremely skewed. Transformed data are used only where needed: log1p plus z-score for K-means and PCA, train-fitted preprocessing for classification, binary baskets for associations.

## Slide 4: Star schema and OLAP operations  (~0.9 min)

FactSales with degenerate InvoiceNo and four dimensions. No invented categories or cities; geography is just Country. The cube has 66,779 non-empty Month x Country x Product cells instead of a dense grid of 1,937,468. Slice: Country=Germany. Dice: four countries x Q2-Q3 2011. Roll-up: month to quarter to year. Drill-down: Q4 2011 to months to days. AOV is sales over distinct invoices.

## Slide 5: Key cube findings  (~0.8 min)

UK dominates. Among complete months November 2011 is the peak. December 2011 has only 9 of 31 days, so it must not be compared with complete months. Non-UK orders are much larger on average, led by the Netherlands.

## Slide 6: RFM and K-means segments (+ PCA extension)  (~0.9 min)

RFM from identified positive purchases; reference date 2011-12-10; Frequency counts distinct invoices. log1p then StandardScaler. k chosen by a rule fixed beforehand: highest silhouette among k>=3 with every cluster at least 3 percent. k=2 has a higher silhouette overall and is mentioned honestly. PCA first two components explain 94% of variance and is for visualisation only; it does not validate the clusters.

## Slide 7: Classification target and leakage control  (~0.8 min)

Target: will an existing customer buy at least once in the next 60 days. Cutoff end of 2011-08-31. Outcome window 2011-09-01 to 2011-10-30 inclusive, half-open interval ending 2011-10-31. The data run to 2011-12-09 so the window is fully covered. 3,317 eligible customers, one row each. Stratified 60/20/20 split, zero overlap. Preprocessing fitted on train only. The test set is used once after variants were locked. This is held-out-customer evaluation at one cutoff, not a rolling-time evaluation.

## Slide 8: C4.5-style tree (not sklearn CART)  (~0.8 min)

sklearn DecisionTreeClassifier is CART; criterion entropy does not make it C4.5. Our compact implementation uses entropy, information gain, split information, gain ratio, the average-gain filter, numeric thresholds, minimum leaf size and validation reduced-error pruning. Differences from original C4.5 are documented: no pessimistic pruning, no nominal multiway splits, no C4.5rules.

## Slide 9: CN2 (Orange) ordered rules  (~0.9 min)

Real CN2 from Orange3: beam search, Laplace quality, significance test, minimum coverage, maximum rule length, exclusive covering, first-match prediction and an explicit default rule. Raw coverage counts the rows the rule matches alone; effective coverage counts only rows not already taken by earlier rules. Deviations: Laplace instead of entropy, discretised numerics, no not-equal selectors.

## Slide 10: Model comparison, simplification and class imbalance  (~1.1 min)

Both models are scored on the same 664 test customers. Majority baseline (always class 0) is 55.7 percent accuracy; both models beat it clearly (paired-bootstrap intervals exclude zero) ; No statistically significant difference was detected between C4.5-style and CN2 on this held-out test set. Simplification removed conditions while checking the whole ordered list on validation. Class 1 (purchase) is 44.3 percent and class 0 is 55.7 percent, so imbalance is not meaningful under the pre-set criterion (minority below 35 percent); no treatment applied. Oversampling was run as a training-only sensitivity check and was not selected on validation.

## Slide 11: Association rules: products bought together  (~0.8 min)

Basket = one invoice of positive merchandise lines, repeated lines collapsed, single-item invoices kept in the denominator. 19,773 baskets, 3,908 products, FP-Growth min support 0.01, confidence 0.5, max length 3, 801 rules. Support is n(A and C)/N, confidence is n(A and C)/n(A), lift is confidence divided by the consequent's support. Metrics verified directly from counts. Association is not causation.

## Slide 12: Integrated findings and limitations  (~0.6 min)

Connect the pieces without causal claims. State the main limitations honestly: single retailer and year, missing customer IDs, purchase-only view versus signed ledger, wholesale outliers, partial December 2011, fixed-cutoff evaluation, C4.5 and CN2 differ from the originals, k=2 has the higher silhouette.
