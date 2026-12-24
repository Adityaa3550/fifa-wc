# Model report

Made by `wc train` at 2026-12-24T13:47:28+00:00. The 2026 World Cup is not used anywhere in this report.

- Settings were tuned on 2014 to 2019. The table compares models on 5,902 later matches, from 2020-01-01 to 2026-06-10.
- Every forecast comes from a model trained only on earlier matches.
- Chosen: **Logistic regression**. Rule: lowest log loss, and among models within 0.001 of it, the best calibration.
- The choice was made on this same period, so the winner's score is slightly flattering. The 2026 World Cup is the clean test.

## Comparison

Lower is better except for accuracy and macro F1.

| Model | Log loss | Brier | RPS | Accuracy | Macro F1 | Calibration error |
|---|---|---|---|---|---|---|
| Poisson / Dixon-Coles | 0.8613 | 0.5077 | 0.1652 | 60.1% | 0.446 | 0.0180 |
| Logistic regression | 0.8613 | 0.5079 | 0.1653 | 60.0% | 0.468 | 0.0147 |
| Gradient boosting | 0.8661 | 0.5100 | 0.1662 | 60.1% | 0.451 | 0.0140 |
| Random Forest | 0.8693 | 0.5122 | 0.1673 | 59.9% | 0.461 | 0.0123 |
| Elo only | 0.8694 | 0.5126 | 0.1673 | 59.7% | 0.441 | 0.0175 |
| Class frequencies | 1.0545 | 0.6359 | 0.2259 | 46.9% | 0.213 | 0.0126 |

## Does it beat Elo?

Difference in log loss from the Elo-only baseline, with a 95% interval (match days resampled 2,000 times).

| Model | Difference | 95% interval | Verdict |
|---|---|---|---|
| Poisson / Dixon-Coles | -0.0081 | -0.0123 to -0.0040 | better than Elo |
| Logistic regression | -0.0081 | -0.0119 to -0.0043 | better than Elo |
| Gradient boosting | -0.0033 | -0.0072 to +0.0005 | no clear difference from Elo |
| Random Forest | -0.0001 | -0.0041 to +0.0039 | no clear difference from Elo |
| Class frequencies | +0.1851 | +0.1706 to +0.1990 | worse than Elo |

## Log loss by kind of match

| Matches | Count | Poisson / Dixon-Coles | Logistic regression | Gradient boosting | Random Forest | Elo only | Class frequencies |
|---|---|---|---|---|---|---|---|
| World Cup and continental finals | 539 | 0.9501 | 0.9429 | 0.9369 | 0.9359 | 0.9437 | 1.0875 |
| Qualifiers and Nations League | 3266 | 0.8345 | 0.8374 | 0.8403 | 0.8413 | 0.8415 | 1.0563 |
| Friendlies | 1487 | 0.8831 | 0.8797 | 0.8905 | 0.8973 | 0.8913 | 1.0392 |
| Neutral venue | 1890 | 0.8813 | 0.8785 | 0.8837 | 0.8894 | 0.8940 | 1.0847 |
| Between confederations | 774 | 0.8824 | 0.8810 | 0.8931 | 0.9037 | 0.9100 | 1.0529 |

## Calibration of Logistic regression

When it said X%, how often did it happen?

| Outcome | Forecasts | Average forecast | Happened |
|---|---|---|---|
| Home win | 450 | 5.5% | 5.6% |
| Home win | 591 | 15.3% | 13.2% |
| Home win | 641 | 25.2% | 23.2% |
| Home win | 704 | 35.0% | 34.4% |
| Home win | 737 | 45.0% | 42.1% |
| Home win | 663 | 55.0% | 53.4% |
| Home win | 685 | 65.0% | 62.9% |
| Home win | 659 | 74.9% | 77.7% |
| Home win | 547 | 84.7% | 83.4% |
| Home win | 225 | 93.6% | 92.9% |
| Draw | 461 | 6.6% | 4.8% |
| Draw | 1380 | 15.5% | 16.7% |
| Draw | 2448 | 25.5% | 26.9% |
| Draw | 1611 | 32.9% | 32.5% |
| Away win | 1538 | 5.0% | 4.3% |
| Away win | 1179 | 14.6% | 15.8% |
| Away win | 992 | 24.7% | 24.4% |
| Away win | 635 | 34.7% | 39.5% |
| Away win | 451 | 44.8% | 44.1% |
| Away win | 377 | 54.7% | 56.0% |
| Away win | 275 | 64.8% | 62.2% |
| Away win | 239 | 75.0% | 72.8% |
| Away win | 137 | 85.0% | 89.8% |
| Away win | 79 | 93.6% | 98.7% |

## Settings

| Model | Best settings | Tuning log loss | Settings tried |
|---|---|---|---|
| Class frequencies | none | 1.0509 | 1 |
| Elo only | C=1.0, half_life=8 | 0.8933 | 3 |
| Logistic regression | C=0.3, half_life=8 | 0.8833 | 9 |
| Random Forest | min_samples_leaf=25, max_features=0.4, half_life=None | 0.8874 | 6 |
| Gradient boosting | learning_rate=0.05, max_iter=150, max_leaf_nodes=4, min_samples_leaf=100, l2_regularization=10.0, half_life=None | 0.8829 | 12 |
| Poisson / Dixon-Coles | alpha=0.01, half_life=8 | 0.8835 | 9 |
