# Author: Saksham Verma
"""Version 0 baseline: TF-IDF and number features with gradient boosting."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np, pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import KFold
from parse import parse

TRAIN, TEST, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
tr = pd.read_csv(TRAIN, dtype={"id": str}); te = pd.read_csv(TEST, dtype={"id": str})


def tol_acc(pred, y, tau=0.2):
    return float(np.mean(np.abs(pred - y) <= np.maximum(0.01 * np.abs(y), tau)))


def num_feats(text):
    d = parse(text)
    money = np.array([m.value for m in d.mentions if m.money and m.value > 0])
    pct = np.array([m.value for m in d.mentions if m.pct])
    plain = np.array([m.value for m in d.mentions if not m.money and not m.pct and m.value > 0])
    f = {"n_money": len(money), "n_pct": len(pct), "n_plain": len(plain)}
    for name, arr in (("money", money), ("plain", plain)):
        la = np.log10(arr) if len(arr) else np.array([np.nan])
        f.update({f"{name}_lmin": np.nanmin(la), f"{name}_lmax": np.nanmax(la), f"{name}_lmed": np.nanmedian(la)})
    f.update({"pct_mean": pct.mean() if len(pct) else np.nan, "pct_max": pct.max() if len(pct) else np.nan})
    return f


all_text = pd.concat([tr.text, te.text], ignore_index=True)
tfidf = TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=50000, sublinear_tf=True)
Xt = tfidf.fit_transform(all_text)
svd = TruncatedSVD(n_components=64, random_state=0)
Xs = svd.fit_transform(Xt)
N = pd.DataFrame([num_feats(t) for t in all_text])
X = np.hstack([Xs, N.values])
Xtr, Xte = X[:len(tr)], X[len(tr):]
y = tr.target.values
ys = np.sign(y) * np.log1p(np.abs(y))


def fit_predict(Xa, ya, Xb):
    m = HistGradientBoostingRegressor(max_iter=600, learning_rate=0.05, max_leaf_nodes=31, l2_regularization=1.0,
                                      random_state=0)
    m.fit(Xa, ya)
    p = m.predict(Xb)
    return np.sign(p) * np.expm1(np.abs(p))


oof = np.zeros(len(tr))
for tr_i, va_i in KFold(5, shuffle=True, random_state=42).split(Xtr):
    oof[va_i] = fit_predict(Xtr[tr_i], ys[tr_i], Xtr[va_i])
report = {"cv_tol_acc_tau0.2": tol_acc(oof, y, 0.2), "cv_tol_acc_tau0.5": tol_acc(oof, y, 0.5),
          "cv_median_abs_rel_err": float(np.median(np.abs(oof - y) / np.abs(y)))}
pred = fit_predict(Xtr, ys, Xte)
sub = pd.DataFrame({"id": te.id, "target": pred})
assert len(sub) == 1194 and sub.id.is_unique and np.isfinite(sub.target).all()
sub.to_csv(os.path.join(OUT, "submission.csv"), index=False)
json.dump(report, open(os.path.join(OUT, "report.json"), "w"), indent=1)
print(json.dumps(report, indent=1))
