# Report Reader

Each report was **80–500 words long**, and our task was to predict a single number from it. The IIIT Delhi Kaggle challenge gave us 1,195 reports with numerical answers, 1,194 test reports and 14 possible formulas. We had to figure out how many types of reports there were, which formula each type used and which figures belonged in it.

## Why context matters

A report might quote last year's results, compare them with a rival's figures and then correct an estimate several paragraphs later. Even two figures for the same organisation and year can mean different things. “Revised from 11 crore to 12 crore” tells us to replace the first figure. “Up from 11 crore last year” tells us the figures belong to different periods.

Our first model used word frequencies and summary statistics for all the numbers in a report. It struggled because those statistics lost the connection between each number and the words around it. We needed to know **what the number measured, whose figure it was, which period it covered and whether it was still valid**.

## How we identified the four report types

We removed digits so that reports with similar topics would group together even when their figures differed. In the [notebook](notebook/report_reader.ipynb), we used TF-IDF to highlight distinctive words and K-means to group reports with similar vocabulary. With four clusters, the most common terms in each group pointed to a clear topic.

| Report type | Words that stood out | Figures we needed |
| --- | --- | --- |
| [Company](src/comp.py) | revenue, operating, expenses | Operating profit for three consecutive fiscal years |
| [Real estate](src/real.py) | apartments, project, units | Total apartments, booked apartments and current price per unit |
| [Farm cooperative](src/agri.py) | quintal, acre, yield | Yield per acre, price per quintal and cost per acre |
| [Hospital](src/hosp.py) | inpatient, admissions, hospital | Inpatient revenue and annual admissions |

We built a reader for each type. A shared [parser](src/parse.py) finds numbers and units. Each reader checks the surrounding text to select the right values. We then compared candidate formulas against the known answers and fitted their coefficients using trimmed least squares to limit the effect of large errors.

## A hospital report, step by step

> The hospital initially reported inpatient revenue of Rs 11 crore, later revised to Rs 12 crore. It admitted 2,000 inpatients per month.

1. **Keep the revision.** The [hospital reader](src/hosp.py) uses Rs 12 crore and discards the original estimate of Rs 11 crore.
2. **Convert the units.** Rs 12 crore becomes 120,000,000 rupees. Monthly admissions become 2,000 × 12 = 24,000 annual admissions.
3. **Calculate the target.** The fitted hospital formula combines those two values to predict **5.54**.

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
