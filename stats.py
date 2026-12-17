from math import comb, sqrt
from collections import Counter, defaultdict

def _r(x, n=4): return None if x is None else round(x, n)

def compute(rows):
    """rows: list of dict. Semua angka dihitung ulang dari data (reproduktibel)."""
    n = len(rows)
    out = {"n_responses": n}
    if n == 0:
        return out
    resp_ids = {r["respondent_id"] for r in rows}
    wrong = [1 - r["correct"] for r in rows]
    p_wrong = sum(wrong) / n
    out.update(n_respondents=len(resp_ids), p_wrong=p_wrong, accuracy=1 - p_wrong)
    ph = [r for r in rows if r["true_label"] == "Phishing"]
    lg = [r for r in rows if r["true_label"] == "Legitimate"]
    out["miss_phishing"] = {"k": sum(1 - r["correct"] for r in ph), "n": len(ph)}
    out["false_alarm"] = {"k": sum(1 - r["correct"] for r in lg), "n": len(lg)}
    # per skenario
    by = defaultdict(list)
    for r in rows: by[r["case_id"]].append(r)
    out["by_case"] = [{"case_id": k, "pattern": v[0]["pattern"], "true_label": v[0]["true_label"], "n": len(v),
                       "wrong": sum(1 - x["correct"] for x in v), "p_wrong": sum(1 - x["correct"] for x in v) / len(v)}
                      for k, v in sorted(by.items())]
    # waktu respons
    t = [r["response_time_seconds"] for r in rows]
    mt = sum(t) / n; vt = sum((x - mt) ** 2 for x in t) / n
    out["time"] = {"mean": mt, "var": vt, "sd": sqrt(vt), "min": min(t), "max": max(t)}
    lo = int(min(t) // 2 * 2); hi = int(max(t) // 2 * 2 + 2)
    edges = list(range(lo, hi + 2, 2))
    cnt = [0] * (len(edges) - 1)
    for x in t:
        i = min(int((x - lo) // 2), len(cnt) - 1); cnt[i] += 1
    out["time_hist"] = {"labels": [f"{edges[i]}–{edges[i+1]}" for i in range(len(cnt))], "counts": cnt}
    # keyakinan
    cf = defaultdict(list)
    for r in rows: cf[r["confidence"]].append(r["correct"])
    out["by_conf"] = [{"conf": k, "n": len(v), "p_correct": sum(v) / len(v)} for k, v in sorted(cf.items())]
    # X = jumlah kesalahan per peserta (hanya yang lengkap 5 soal)
    per = defaultdict(list)
    for r in rows: per[r["respondent_id"]].append(1 - r["correct"])
    xs = [sum(v) for v in per.values() if len(v) == 5]
    m = len(xs)
    out["n_complete"] = m
    if m:
        c = Counter(xs); pmf = [c.get(i, 0) / m for i in range(6)]
        cdf = [sum(pmf[:i + 1]) for i in range(6)]
        ex = sum(i * pmf[i] for i in range(6)); vx = sum((i - ex) ** 2 * pmf[i] for i in range(6))
        p = p_wrong
        bpmf = [comb(5, i) * p ** i * (1 - p) ** (5 - i) for i in range(6)]
        out["X"] = {"freq": [c.get(i, 0) for i in range(6)], "pmf": pmf, "cdf": cdf, "mean": ex, "var": vx, "sd": sqrt(vx),
                    "binom_p": p, "binom_pmf": bpmf, "binom_mean": 5 * p, "binom_var": 5 * p * (1 - p)}
    # kelompok & sumber
    for key in ("participant_group", "source"):
        g = defaultdict(list)
        for r in rows: g[r[key]].append(r)
        out["by_" + key] = [{"name": k, "n": len(v), "respondents": len({x["respondent_id"] for x in v}),
                              "p_wrong": sum(1 - x["correct"] for x in v) / len(v)} for k, v in sorted(g.items())]
    return out
