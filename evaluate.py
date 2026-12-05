"""Đo chất lượng trên bộ dữ liệu kiểm thử.

Chạy:
    python evaluate.py              # dùng AI_MODE trong .env
    python evaluate.py --mode rules # đường cơ sở (không dùng AI)
    python evaluate.py --mode gemini

Kết quả: data/eval_<mode>.csv (từng tin), data/eval_<mode>.json, data/eval_<mode>.md, data/eval_results.json (lần chạy mới nhất)
"""
import argparse
import csv
import itertools
import json
import os
import sys
import time
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from app import load_env  # noqa: E402

load_env()
import ai  # noqa: E402


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def pct(x):
    return f"{x * 100:.1f}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["rules", "gemini"])
    ap.add_argument("--file", default=os.path.join(BASE, "data", "test_messages.csv"))
    args = ap.parse_args()
    if args.mode:
        os.environ["AI_MODE"] = args.mode
    mode = os.environ.get("AI_MODE", "rules")

    rows = list(csv.DictReader(open(args.file, encoding="utf-8-sig")))
    texts = [r["text"] for r in rows]
    print(f"Chạy {len(rows)} tin ở chế độ {mode} ...")
    t0 = time.time()
    preds = ai.analyze_batch([{"text": t, "attachment": None} for t in texts])
    secs = round(time.time() - t0, 1)

    # ---- từng trường
    loc_ok = ppl_ok = 0
    need_tp = need_fp = need_fn = 0
    pri_ok = 0
    labels = ["P1", "P2", "P3"]
    conf = {g: {p: 0 for p in labels} for g in labels}
    p1_missed, over_p1 = [], []
    flagged_p1 = 0
    out_rows = []
    for r, p in zip(rows, preds):
        gl = r["gold_location"].strip()
        pl = (p.get("location") or "").strip()
        ok_l = (not pl) if not gl else (ai.norm(gl) in ai.norm(pl))
        loc_ok += ok_l
        gp = int(r["gold_people"]) if r["gold_people"].strip() else None
        ok_p = (p.get("people_count") == gp)
        ppl_ok += ok_p
        gn = set(x for x in r["gold_needs"].split("|") if x)
        pn = set(p.get("needs") or [])
        need_tp += len(gn & pn)
        need_fp += len(pn - gn)
        need_fn += len(gn - pn)
        g, pr = r["gold_priority"], p["priority"]
        conf[g][pr] += 1
        pri_ok += g == pr
        if g == "P1" and pr != "P1":
            p1_missed.append(r["id"])
        if g != "P1" and pr == "P1":
            over_p1.append(r["id"])
        if g == "P1" and pr == "P1" and p.get("needs_verification"):
            flagged_p1 += 1
        out_rows.append({
            "id": r["id"], "text": r["text"], "gold_location": gl, "pred_location": pl, "loc_ok": int(ok_l),
            "gold_people": gp if gp is not None else "", "pred_people": p.get("people_count") if p.get("people_count") is not None else "",
            "people_ok": int(ok_p), "gold_needs": "|".join(sorted(gn)), "pred_needs": "|".join(sorted(pn)),
            "gold_priority": g, "pred_priority": pr, "priority_ok": int(g == pr), "confidence": p.get("confidence"),
            "needs_verification": int(bool(p.get("needs_verification"))), "safety_override": int(bool(p.get("safety_override"))),
            "reason": p.get("reason"),
        })

    n = len(rows)
    n_p1 = sum(conf["P1"].values())
    p1_recall = (conf["P1"]["P1"] / n_p1) if n_p1 else 0.0
    n_pred_p1 = sum(conf[g]["P1"] for g in labels)
    p1_prec = conf["P1"]["P1"] / n_pred_p1 if n_pred_p1 else 0.0
    nP, nR, nF = prf(need_tp, need_fp, need_fn)

    # ---- phát hiện trùng (cặp tin)
    gold_pairs = set()
    groups = {}
    for r in rows:
        if r["gold_dup_group"]:
            groups.setdefault(r["gold_dup_group"], []).append(int(r["id"]))
    for ids in groups.values():
        for a, b in itertools.combinations(sorted(ids), 2):
            gold_pairs.add((a, b))
    pred_pairs = set()
    recs = [{"id": int(r["id"]), "raw_text": r["text"], "location": p.get("location"), "people_count": p.get("people_count")}
            for r, p in zip(rows, preds)]
    for a, b in itertools.combinations(recs, 2):
        if ai.similarity(a, b) >= ai.DUP_THRESHOLD:
            pred_pairs.add((min(a["id"], b["id"]), max(a["id"], b["id"])))
    tp = len(gold_pairs & pred_pairs)
    dP, dR, dF = prf(tp, len(pred_pairs - gold_pairs), len(gold_pairs - pred_pairs))
    wrong_merge = sorted(pred_pairs - gold_pairs)
    missed_dup = sorted(gold_pairs - pred_pairs)

    # ---- tách nhóm tin viết tay (khó) và tin sinh từ mẫu (dễ, nhiều từ khóa)
    hard = [i for i, r in enumerate(rows) if not r["note"].startswith(("sinh từ mẫu", "báo trùng, sinh từ mẫu"))]
    easy = [i for i in range(n) if i not in set(hard)]
    sub = lambda idx: (sum(out_rows[i]["priority_ok"] for i in idx), len(idx))  # noqa: E731
    hk, hn = sub(hard)
    ek, en = sub(easy)
    hp1 = [i for i in hard if rows[i]["gold_priority"] == "P1"]
    hp1_ok = sum(1 for i in hp1 if out_rows[i]["pred_priority"] == "P1")

    headline = {
        "Thời gian AI xử lý toàn bộ lô (giây)": secs,
        "Địa điểm đúng": f"{pct(loc_ok / n)} ({loc_ok}/{n})",
        "Số người đúng": f"{pct(ppl_ok / n)} ({ppl_ok}/{n})",
        "Nhu cầu (precision / recall / F1)": f"{pct(nP)} / {pct(nR)} / {pct(nF)}",
        "Mức ưu tiên đúng (P1/P2/P3)": f"{pct(pri_ok / n)} ({pri_ok}/{n})",
        "Mức ưu tiên đúng - 28 tin viết tay (khó)": f"{pct(hk / hn)} ({hk}/{hn}); recall P1: {hp1_ok}/{len(hp1)}",
        "Mức ưu tiên đúng - 72 tin sinh từ mẫu (dễ)": f"{pct(ek / en)} ({ek}/{en})",
        "Recall ca P1": f"{pct(p1_recall)} ({conf['P1']['P1']}/{n_p1}); bỏ sót: {p1_missed or 'không'}",
        "Precision P1 (ca không khẩn bị đẩy lên P1)": f"{pct(p1_prec)}; đẩy nhầm lên P1: {len(over_p1)} tin",
        "Phát hiện trùng (precision / recall / F1, theo cặp)": f"{pct(dP)} / {pct(dR)} / {pct(dF)}",
        "Cặp gộp nhầm": f"{len(wrong_merge)} cặp {wrong_merge[:6]}",
        "Cặp trùng bị bỏ sót": f"{len(missed_dup)}/{len(gold_pairs)} cặp",
    }
    res = {"run_at": datetime.now().strftime("%Y-%m-%d %H:%M"), "mode": mode, "model": os.environ.get("GEMINI_MODEL") if mode == "gemini" else None,
           "n": n, "seconds": secs, "headline": headline, "confusion": conf,
           "p1_missed_ids": p1_missed, "over_p1_ids": over_p1, "wrong_merge_pairs": wrong_merge, "missed_dup_pairs": missed_dup,
           "dup_threshold": ai.DUP_THRESHOLD}

    d = os.path.join(BASE, "data")
    with open(os.path.join(d, f"eval_{mode}.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        w.writerows(out_rows)
    for name in (f"eval_{mode}.json", "eval_results.json"):
        json.dump(res, open(os.path.join(d, name), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    md = [f"# Kết quả đo ({mode}) - {res['run_at']}", "", f"Số tin: {n} · Thời gian xử lý: {secs} giây", "",
          "| Chỉ số | Kết quả |", "|---|---|"] + [f"| {k} | {v} |" for k, v in headline.items()]
    md += ["", "## Ma trận nhầm lẫn mức ưu tiên (hàng = nhãn chuẩn, cột = dự đoán)", "", "| chuẩn \\ dự đoán | P1 | P2 | P3 |", "|---|---|---|---|"]
    md += [f"| {g} | {conf[g]['P1']} | {conf[g]['P2']} | {conf[g]['P3']} |" for g in labels]
    open(os.path.join(d, f"eval_{mode}.md"), "w", encoding="utf-8").write("\n".join(md))

    print("\n".join(md))
    print("\nĐã lưu trong thư mục data/. Mở eval_%s.csv để xem từng tin AI sai ở đâu." % mode)


if __name__ == "__main__":
    main()
