# Report Reader

**Given a short report, can we work out which numbers matter and how to combine them?**

In this IIIT Delhi Kaggle challenge, we had 1,195 reports paired with numerical answers and 1,194 more to predict. Each report type followed one of 14 possible formulas. We had to discover the report types, match each one to a formula, identify its inputs in the text and learn its coefficients from noisy examples.

## One report, step by step

> The hospital earned Rs 12 crore from inpatient care this year, up from Rs 10 crore last year. It admitted 2,000 inpatients per month.

The [hospital reader](src/hosp.py) needs this year's revenue and **annual** admissions. It should ignore last year's figure, convert 12 crore to 120 million rupees and multiply 2,000 by 12. The fitted hospital formula then turns those two inputs into a prediction of **5.54**.

## Our approach

Our first model used word frequencies and statistics about all the numbers in a report. It struggled because a number's meaning depends on who it belongs to, when it was recorded and whether it was later corrected.

1. **Group similar reports.** In the [notebook](notebook/report_reader.ipynb), we removed numbers and used TF-IDF and K-means to group reports by vocabulary. Four groups emerged.
2. **Extract the inputs.** A shared [parser](src/parse.py) reads numbers and units. Each reader checks dates, revisions and ownership before selecting the figures below.
3. **Fit the formulas.** We compared candidate formulas against known answers and used trimmed least squares to estimate their coefficients, reducing the influence of large errors.

| Reader | Inputs |
| --- | --- |
| [Hospital](src/hosp.py) | Inpatient revenue and annual admissions |
| [Company](src/comp.py) | Operating profit for three consecutive years |
| [Farm cooperative](src/agri.py) | Yield per acre, price per quintal and cost per acre |
| [Real estate](src/real.py) | Total apartments, booked apartments and current price per unit |

## Results

Our public Kaggle score rose from **0.96666 to 1.00000** between versions 11 and 20. The public leaderboard covered 30% of the test set. A prediction counted as correct within 1% of the answer or a small absolute tolerance specific to the report type. Unfamiliar wording can still cause extraction errors.

## Run locally

Place the competition files in `data/`. With Python 3.12, run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python src/run.py data/train.csv data/test.csv out
```

The [command-line pipeline](src/run.py) uses keywords to select a reader and writes predictions to `out/submission.csv`. Open the notebook to explore the clustering, baseline and model comparisons.

I worked on this project with Saksham Verma, Shrey Kumar and Pratyush Kumar. — [Vaibhav Samrat Waghaye](https://github.com/vaibhavsw27)
