# Author: Saksham Verma
"""Command-line pipeline: report type, extracted quantities and the formula per type, with theta fitted on train."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np, pandas as pd
import hosp, agri, comp, real

TRAIN, TEST, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)


def domain(t):
    tl = t.lower()
    if "quintal" in tl:
        return "agri"
    if "apartment" in tl:
        return "real"
    if "inpatient" in tl:
        return "hosp"
    return "comp"


def hit(pred, y, tau):
    return np.abs(pred - y) <= np.maximum(0.01 * np.abs(y), tau)


def trimmed_lstsq(X, y, start, thr_seq):
    """Iteratively re-fit on points whose residual is below a shrinking threshold (robust to bad extractions)."""
    th = np.asarray(start, float)
    for thr in thr_seq:
        r = y - X @ th
        keep = np.abs(r) < thr
        th, *_ = np.linalg.lstsq(X[keep], y[keep], rcond=None)
    return th, keep


def rel_trimmed_lstsq(X, y, start, thr_seq):
    """Trimmed least squares on relative errors, since the training targets have multiplicative noise."""
    th = np.asarray(start, float)
    w = 1.0 / np.maximum(np.abs(y), 1e-9)
    for thr in thr_seq:
        r = (y - X @ th) * w
        keep = np.abs(r) < thr
        th, *_ = np.linalg.lstsq(X[keep] * w[keep, None], y[keep] * w[keep], rcond=None)
    return th, keep


def snap_theta(theta, loss, n, decimals=2, alpha=0.05):
    """Round the fitted constants to 2 decimals when that does not hurt the fit on train."""
    from scipy import stats
    th_r = np.round(np.asarray(theta, float), decimals)
    lr = n * np.log(loss(th_r) / loss(theta))
    return (th_r, lr) if lr < stats.chi2.ppf(1 - alpha, len(theta)) else (np.asarray(theta, float), lr)


tr = pd.read_csv(TRAIN, dtype={"id": str}); te = pd.read_csv(TEST, dtype={"id": str})
tr["dom"], te["dom"] = tr.text.map(domain), te.text.map(domain)
tr["pred"], te["pred"] = np.nan, np.nan
tr["src"], te["src"] = "fallback", "fallback"
report = {}

def hosp_feats(df):
    rows = [hosp.extract(t) for t in df.text]
    return pd.DataFrame(rows, index=df.index)

H_tr, H_te = hosp_feats(tr[tr.dom == "hosp"]), hosp_feats(te[te.dom == "hosp"])
ok_tr = H_tr.IPR.gt(0) & H_tr.adm.gt(0)
X = np.c_[np.ones(ok_tr.sum()), np.log(H_tr.IPR[ok_tr]), -np.log(H_tr.adm[ok_tr])]
yl = np.log(1e3 * tr.loc[H_tr.index[ok_tr], "target"].values)
c, keep = trimmed_lstsq(X, yl, [np.log(2.8), 0.97, 1.04], [0.2, 0.1, 0.06, 0.05, 0.05, 0.05])
th_h = np.array([np.exp(c[0]), c[1], c[2]])
def _loss_h(th):
    r = yl[keep] - (np.log(th[0]) + X[keep, 1] * th[1] + X[keep, 2] * th[2])
    return float(np.sum(r ** 2))
th_h2, lr_h = snap_theta(th_h, _loss_h, int(keep.sum()))
c = np.array([np.log(th_h2[0]), th_h2[1], th_h2[2]])
report["hosp_theta"] = dict(th0=float(np.exp(c[0])), th1=float(c[1]), th2=float(c[2]), n_fit=int(keep.sum()),
                            fitted=[float(v) for v in th_h], snap_lr=float(lr_h))
def hosp_pred(F):
    ok = F.IPR.gt(0) & F.adm.gt(0)
    p = pd.Series(np.nan, index=F.index)
    p[ok] = np.exp(c[0]) * F.IPR[ok] ** c[1] / (1e3 * F.adm[ok] ** c[2])
    return p
tr.loc[H_tr.index, "pred"] = hosp_pred(H_tr); te.loc[H_te.index, "pred"] = hosp_pred(H_te)
tr.loc[H_tr.index[ok_tr], "src"] = "formula"
te.loc[H_te.index[H_te.IPR.gt(0) & H_te.adm.gt(0)], "src"] = "formula"

def agri_feats(df):
    rows = [agri.extract(t) for t in df.text]
    return pd.DataFrame(rows, index=df.index)

A_tr, A_te = agri_feats(tr[tr.dom == "agri"]), agri_feats(te[te.dom == "agri"])
def agri_X(F):
    ok = F.YLD.notna() & F.price.notna() & F.COST.notna()
    return ok, np.c_[F.YLD[ok] * F.price[ok], -F.COST[ok]] / 1e3
ok_a, Xa = agri_X(A_tr)
ya = tr.loc[A_tr.index[ok_a], "target"].values
th, keep = rel_trimmed_lstsq(Xa, ya, [0.87, 1.13], [0.5, 0.2, 0.1, 0.06, 0.05, 0.05, 0.05])
th_fit_a = th.copy()
th, lr_a = snap_theta(th, lambda t: float(np.sum(((ya[keep] - Xa[keep] @ t) / ya[keep]) ** 2)), int(keep.sum()))
report["agri_theta"] = dict(th1=float(th[0]), th2=float(th[1]), n_fit=int(keep.sum()), fitted=[float(v) for v in th_fit_a], snap_lr=float(lr_a))
for F, df in ((A_tr, tr), (A_te, te)):
    ok, Xf = agri_X(F)
    df.loc[F.index[ok], "pred"] = Xf @ th
    df.loc[F.index[ok], "src"] = "formula"

def comp_feats(df):
    rows = []
    for t in df.text:
        o = comp.extract(t); o.pop("table", None); o.pop("repair_cands", None); rows.append(o)
    return pd.DataFrame(rows, index=df.index)

C_tr, C_te = comp_feats(tr[tr.dom == "comp"]), comp_feats(te[te.dom == "comp"])
def comp_X(F):
    if "OP1" not in F:
        return pd.Series(False, index=F.index), np.zeros((0, 3))
    ok = F.OP1.notna() & F.OP2.notna() & F.OP3.notna()
    return ok, np.c_[F.OP1[ok], F.OP2[ok], F.OP3[ok]] / 1e7
ok_c, Xc = comp_X(C_tr)
yc = tr.loc[C_tr.index[ok_c], "target"].values
thc, keep = rel_trimmed_lstsq(Xc, yc, [0.26, 0.315, 0.446], [0.3, 0.15, 0.08, 0.05, 0.05, 0.05])
th_fit_c = thc.copy()
thc, lr_c = snap_theta(thc, lambda t: float(np.sum(((yc[keep] - Xc[keep] @ t) / yc[keep]) ** 2)), int(keep.sum()))
report["comp_theta"] = dict(th1=float(thc[0]), th2=float(thc[1]), th3=float(thc[2]), n_fit=int(keep.sum()), fitted=[float(v) for v in th_fit_c], snap_lr=float(lr_c))
for F, df in ((C_tr, tr), (C_te, te)):
    ok, Xf = comp_X(F)
    df.loc[F.index[ok], "pred"] = Xf @ thc
    df.loc[F.index[ok], "src"] = "formula"

def real_feats(df):
    return pd.DataFrame([real.extract(t) for t in df.text], index=df.index)

R_tr, R_te = real_feats(tr[tr.dom == "real"]), real_feats(te[te.dom == "real"])
def real_X(F):
    ok = F.N.notna() & F.B.notna() & F.P.notna() & (F.N > 0)
    return ok, np.c_[F.N[ok] * F.P[ok], -F.B[ok] * F.P[ok]] / 1e7
ok_r, Xr = real_X(R_tr)
yr = tr.loc[R_tr.index[ok_r], "target"].values
thr_, keep = rel_trimmed_lstsq(Xr, yr, [1.06, 0.93], [0.3, 0.15, 0.08, 0.05, 0.05, 0.05])
th_fit_r = thr_.copy()
thr_, lr_r = snap_theta(thr_, lambda t: float(np.sum(((yr[keep] - Xr[keep] @ t) / yr[keep]) ** 2)), int(keep.sum()))
report["real_theta"] = dict(th1=float(thr_[0]), th2=float(thr_[1]), n_fit=int(keep.sum()), fitted=[float(v) for v in th_fit_r], snap_lr=float(lr_r))
for F, df in ((R_tr, tr), (R_te, te)):
    ok, Xf = real_X(F)
    df.loc[F.index[ok], "pred"] = Xf @ thr_
    df.loc[F.index[ok], "src"] = "formula"

med = tr.groupby("dom").target.median()
for df in (tr, te):
    miss = df.pred.isna()
    if miss.any():
        df.loc[miss, "pred"] = df.loc[miss, "dom"].map(med)

for d in ["hosp", "agri", "comp", "real"]:
    m = tr.dom == d
    tau = 0.5 if d == "agri" else 0.2
    rel = (tr.pred[m] - tr.target[m]).abs() / tr.target[m].abs().clip(lower=1e-9)
    fm = m & (tr.src == "formula")
    report[d] = dict(n_train=int(m.sum()), n_test=int((te.dom == d).sum()),
                     coverage_train=float((tr.src[m] == "formula").mean()),
                     coverage_test=float((te.src[te.dom == d] == "formula").mean()),
                     train_hit=float(hit(tr.pred[m], tr.target[m], tau).mean()),
                     gross_err_rate_among_formula=float(((tr.pred[fm] - tr.target[fm]).abs() > np.maximum(0.06 * tr.target[fm].abs(), 1.0)).mean()) if fm.any() else None)
report["overall_train_hit(tau=0.2/0.5)"] = float(np.mean([hit(p, y, 0.5 if d == "agri" else 0.2)
                                                       for p, y, d in zip(tr.pred, tr.target, tr.dom)]))
sub = te[["id", "pred"]].rename(columns={"pred": "target"})
assert len(sub) == 1194 and sub.id.is_unique and np.isfinite(sub.target).all()
sub.to_csv(os.path.join(OUT, "submission.csv"), index=False)
tr[["id", "dom", "target", "pred", "src"]].to_csv(os.path.join(OUT, "train_oof_like.csv"), index=False)
te[["id", "dom", "pred", "src"]].to_csv(os.path.join(OUT, "test_detail.csv"), index=False)
json.dump(report, open(os.path.join(OUT, "report.json"), "w"), indent=1)
print(json.dumps(report, indent=1))
