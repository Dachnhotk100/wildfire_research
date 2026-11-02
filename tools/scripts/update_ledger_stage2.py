"""Append Stage-2 runs (comparison methods, BRRC grid, seeds) to reports/EXPERIMENT_LEDGER.csv from their
run_meta.json / epochs.csv / summary.json and the locked test results in reports/STATUS_REPORT_tests.csv."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEDGER = ROOT / "reports" / "EXPERIMENT_LEDGER.csv"
TESTS = list(csv.DictReader(open(ROOT / "reports" / "STATUS_REPORT_tests.csv", encoding="utf-8-sig")))
MANIFEST = "1e7a04238e4653aa93b0bcc618320a0c3f4c277d5315090d6773cd7f690e9708"
PIDNET_LOSS = "upstream FullModel (0.4 BCE + 20 BCE + 1 boundary(=0) + 1 BAS; pos_weight 2.5)"
DEV_5GB = "micro-batch 3 (BN over <=3 images) under 5 GB VRAM cap; ImageNet init as E0-IN"

RUNS = [  # experiment dir, id, model, loss, lr, batch, epochs, test lock, test model prefix, deviation, notes
    ("E0IN_m3_P_pidnet_s_seed42", "E0IN-m3 s42", "PIDNet-S", PIDNET_LOSS, "1e-4", "16 (micro 3)", 50,
     "S2_E0IN_m3", "E0IN_m3_", DEV_5GB, "baseline for comparisons under the 5 GB budget"),
    ("E0IN_m3_P_pidnet_s_seed7", "E0IN-m3 s7", "PIDNet-S", PIDNET_LOSS, "1e-4", "16 (micro 3)", 50,
     "FINAL_BRRC", "E0IN_m3_P_pidnet_s_seed7", DEV_5GB, "seed-noise run (pre-registered)"),
    ("E0IN_m3_P_pidnet_s_seed2026", "E0IN-m3 s2026", "PIDNet-S", PIDNET_LOSS, "1e-4", "16 (micro 3)", 50,
     "FINAL_BRRC", "E0IN_m3_P_pidnet_s_seed2026", DEV_5GB, "seed-noise run; one host shutdown, resumed"),
    ("SegFormerB2_P_seed42", "SegFormer-B2", "SegFormer-B2 (nvidia/mit-b2)", "BCE (MultiNatSmoke recipe)", "1e-4",
     "32 (micro 2)", 20, "S2_SegFormerB2", "SegFormerB2", "512x512 recipe; BN in decode head sees 2 images",
     "comparison method"),
    ("DSA_m3_P_pidnet_s_seed42", "DSA", "PIDNet-S + DSA (re-implemented)", PIDNET_LOSS + " + 0.4 DSA", "1e-4",
     "16 (micro 3)", 50, "S2_DSA_m3", "DSA_m3", DEV_5GB + "; DSA eps/embedding assumed (no official code)",
     "comparison method"),
    ("Mask2FormerSwinT_P_seed42", "Mask2Former", "Mask2Former Swin-T (ADE20K)", "BCE (MultiNatSmoke recipe)",
     "1e-4", "32 (micro 2; no BN -> exact)", 20, "S2_Mask2FormerSwinT", "Mask2Former",
     "512x512 recipe; micro-batch 1 -> 2 before training (speed)", "comparison method"),
    ("FoSp_P_seed2077", "FoSp", "FoSp MiT-B3 (official code)", "official multi-level BCE", "6e-5 poly",
     "6 (micro 2 x 3)", "40k updates", "S2_FoSp", "FoSp", "BN in decode head sees 2 images; mmcv/mmseg shims",
     "comparison method; aborted restart at iter ~150 (auto-resume flag), resumed from iter 36000"),
    ("BRRC_E1a_rho0.10_P_pidnet_s_seed42", "BRRC E1a", "PIDNet-S", PIDNET_LOSS + " + BR rho=0.10", "1e-4",
     "16 (micro 3)", 50, "FINAL_BRRC", "BRRC_E1a", DEV_5GB, "BRRC grid"),
    ("BRRC_E1b_rho0.25_P_pidnet_s_seed42", "BRRC E1b", "PIDNet-S", PIDNET_LOSS + " + BR rho=0.25", "1e-4",
     "16 (micro 3)", 50, "FINAL_BRRC", "BRRC_E1b", DEV_5GB, "BRRC grid"),
    ("BRRC_E2a_lam1_P_pidnet_s_seed42", "BRRC E2a", "PIDNet-S", PIDNET_LOSS + " + 1 Tversky(0.3,0.7)", "1e-4",
     "16 (micro 3)", 50, "FINAL_BRRC", "BRRC_E2a", DEV_5GB, "BRRC grid; restarted from epoch 0 (no checkpoint)"),
    ("BRRC_E2b_lam5_P_pidnet_s_seed42", "BRRC E2b", "PIDNet-S", PIDNET_LOSS + " + 5 Tversky(0.3,0.7)", "1e-4",
     "16 (micro 3)", 50, "FINAL_BRRC", "BRRC_E2b", DEV_5GB, "BRRC grid; selected as BRRC-best by validation"),
    ("BRRC_E3_best_P_pidnet_s_seed42", "BRRC E3", "PIDNet-S", PIDNET_LOSS + " + BR rho=0.25 + 5 Tversky", "1e-4",
     "16 (micro 3)", 50, "FINAL_BRRC", "BRRC_E3", DEV_5GB, "BRRC grid (rho*, lambda* chosen on validation)"),
    ("BRRC_best_P_pidnet_s_seed7", "BRRC-best s7", "PIDNet-S", PIDNET_LOSS + " + 5 Tversky (E2b)", "1e-4",
     "16 (micro 3)", 50, "FINAL_BRRC", "BRRC_best_P_pidnet_s_seed7", DEV_5GB, "seed run of BRRC-best (E2b)"),
    ("BRRC_best_P_pidnet_s_seed2026", "BRRC-best s2026", "PIDNet-S", PIDNET_LOSS + " + 5 Tversky (E2b)", "1e-4",
     "16 (micro 3)", 50, "FINAL_BRRC", "BRRC_best_P_pidnet_s_seed2026", DEV_5GB, "seed run of BRRC-best (E2b)"),
]


def test_text(lock, prefix):
    out = []
    for r in TESTS:
        if r["lock"] == lock and r["test_set"] == "P_all" and r["model"].startswith(prefix):
            out.append(f"{r['model'].split('__')[-1] if '__' in r['model'] else r['model']}: {float(r['mIoU']):.3f}")
    return f"yes (lock {lock}): P_all mIoU " + "; ".join(out) if out else "no"


def val_text(d):
    ep = d / "epochs.csv"
    if ep.exists():
        rows = list(csv.DictReader(open(ep, encoding="utf-8")))
        best = max(rows, key=lambda r: float(r["val_iou"]))
        peak = max((float(r.get("peak_vram_gib") or 0) for r in rows), default=0)
        return f"val IoU {float(best['val_iou']):.4f} (ep{int(best['epoch']) + 1})", (f"{peak:.2f} GiB" if peak else "")
    s = d / "summary.json"
    if s.exists():
        b = json.loads(s.read_text(encoding="utf-8")).get("best_val", {})
        return f"val mF-beta {b.get('mf_beta', float('nan')):.4f}", ""
    return "", ""


def main():
    ledger = list(csv.DictReader(open(LEDGER, encoding="utf-8-sig")))
    fields = list(ledger[0].keys())
    have = {r["experiment_id"] for r in ledger}
    added = 0
    for exp, eid, model, loss, lr, bs, epochs, lock, prefix, dev, notes in RUNS:
        if eid in have:
            continue
        d = ROOT / "experiments" / exp
        meta = json.loads((d / "run_meta.json").read_text(encoding="utf-8")) if (d / "run_meta.json").exists() else {}
        summ = json.loads((d / "summary.json").read_text(encoding="utf-8")) if (d / "summary.json").exists() else {}
        best, peak = val_text(d)
        hours = summ.get("train_hours")
        ledger.append({
            "experiment_id": eid, "git_commit": (meta.get("project_commit") or "see configs/fosp_P.py")[:7],
            "protocol_id": "P", "dataset_manifest_hash": MANIFEST,
            "config_hash": meta.get("config_sha256", "configs/fosp_P.py"), "seed": str(meta.get("argv", {}).get("seed",
                                                                                                         2077)),
            "model": model, "loss": loss, "learning_rate": lr, "batch_size": bs, "epochs": str(epochs),
            "best_validation_metric": best, "checkpoint_path": f"experiments/{exp}/",
            "train_duration": f"{hours} h (last segment)" if hours else "see logs", "VRAM_peak": peak or "<5 GiB cap",
            "test_evaluated": test_text(lock, prefix), "deviation_from_paper": dev, "notes": notes})
        added += 1
    with open(LEDGER, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(ledger)
    print("added", added, "rows; total", len(ledger))


if __name__ == "__main__":
    main()
