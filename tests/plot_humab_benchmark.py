"""
Generate all HumAb benchmark evaluation figures.

Usage:
    python tests/plot_humab_benchmark.py <agent_results_dir>

Expects:
    - results_case_*.csv files in agent_results_dir (from the agent run)
    - eval_all_modes.json in agent_results_dir (from evaluate_humab_benchmark.py)
    - HumAb_experimental_ground_truth.csv in data/

All figures are saved as PNG files in agent_results_dir.
"Original" / precursor rows are excluded from all analyses.
"""

import argparse
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
GT_CSV = Path(PROJECT_ROOT) / "data" / "HumAb_experimental_ground_truth.csv"


def count_green_tap(tap_str):
    """Parse TAP_flags string and return number of green flags (out of 5)."""
    tap_str = str(tap_str).strip()
    if not tap_str or tap_str == 'nan' or tap_str == 'not_assessed':
        return None
    if 'all_green' in tap_str.lower():
        return 5
    non_green = set()
    for part in tap_str.split(','):
        if ':' in part:
            k, v = part.strip().split(':', 1)
            if v.strip().lower() != 'green':
                non_green.add(k.strip())
    return 5 - len(non_green)


def load_data(results_dir):
    """Load eval JSON, results CSVs, and ground truth."""
    results_dir = Path(results_dir)

    # Eval JSON (from evaluate_humab_benchmark.py)
    eval_path = results_dir / "eval_all_modes.json"
    if not eval_path.exists():
        print(f"ERROR: {eval_path} not found. Run evaluate_humab_benchmark.py first.")
        sys.exit(1)
    with open(eval_path) as f:
        eval_data = json.load(f)

    # Results CSVs
    csvs = sorted(results_dir.glob("results_case_*.csv"))
    if not csvs:
        print(f"ERROR: No results_case_*.csv files found in {results_dir}")
        sys.exit(1)
    all_df = pd.concat([pd.read_csv(f) for f in csvs], ignore_index=True)
    # Exclude Original
    all_df = all_df[all_df['name'].str.lower() != 'original']

    # Ground truth
    if not GT_CSV.exists():
        print(f"ERROR: {GT_CSV} not found.")
        sys.exit(1)
    gt = pd.read_csv(GT_CSV)

    # Case order from eval JSON
    case_order = [r["case_id"] for r in eval_data]

    return eval_data, all_df, gt, case_order


def collect_metrics(eval_data, all_df, gt, case_order):
    """Collect all per-case metrics into a dict of lists."""
    m = {
        'cases': [],
        # Identity (3 modes)
        'id_first': [], 'id_best': [], 'id_avg': [],
        # Identity mean/std across candidates
        'id_mean': [], 'id_std': [],
        # Germline
        'gl_h_mean': [], 'gl_h_std': [], 'gl_l_mean': [], 'gl_l_std': [],
        'exp_gl_h': [], 'exp_gl_l': [],
        # CNN_P
        'cnnp_mean': [], 'cnnp_std': [], 'exp_cnnp': [],
        # TAP
        'tap_mean': [], 'tap_std': [], 'exp_tap': [],
        # Liabilities
        'liab_h_mean': [], 'liab_h_std': [], 'liab_l_mean': [], 'liab_l_std': [],
        'exp_liab_h': [], 'exp_liab_l': [],
    }

    for r in eval_data:
        case = r["case_id"]
        filtered = [c for c in r['candidates'] if c['name'].lower() != 'original']
        if not filtered:
            continue
        m['cases'].append(case)

        # Identity — 3 modes
        ids = [c['identity_avg'] for c in filtered]
        m['id_first'].append(filtered[0]['identity_avg'])
        m['id_best'].append(max(ids))
        m['id_avg'].append(np.mean(ids))
        m['id_mean'].append(np.mean(ids))
        m['id_std'].append(np.std(ids))

        # Germline (from eval JSON)
        gh = [c['germline_heavy']['imgt_identity'] for c in filtered
              if c.get('germline_heavy') and c['germline_heavy'].get('imgt_identity') is not None]
        gl = [c['germline_light']['imgt_identity'] for c in filtered
              if c.get('germline_light') and c['germline_light'].get('imgt_identity') is not None]
        m['gl_h_mean'].append(np.mean(gh) if gh else 0)
        m['gl_h_std'].append(np.std(gh) if gh else 0)
        m['gl_l_mean'].append(np.mean(gl) if gl else 0)
        m['gl_l_std'].append(np.std(gl) if gl else 0)
        e = r.get('experimental', {})
        m['exp_gl_h'].append((e.get('germline_heavy') or {}).get('imgt_identity', 0) or 0)
        m['exp_gl_l'].append((e.get('germline_light') or {}).get('imgt_identity', 0) or 0)

        # CNN_P, TAP, Liabilities (from CSVs)
        case_df = all_df[all_df['case_id'] == case]
        gt_row = gt[gt['case_id'] == case]

        cp = case_df['CNN_P'].dropna().values
        m['cnnp_mean'].append(np.mean(cp) if len(cp) else 0)
        m['cnnp_std'].append(np.std(cp) if len(cp) else 0)
        m['exp_cnnp'].append(
            float(gt_row['exp_CNN_P'].values[0])
            if not gt_row.empty and pd.notna(gt_row['exp_CNN_P'].values[0]) else 0)

        greens = [count_green_tap(t) for t in case_df['TAP_flags'] if count_green_tap(t) is not None]
        m['tap_mean'].append(np.mean(greens) if greens else 0)
        m['tap_std'].append(np.std(greens) if greens else 0)
        m['exp_tap'].append(
            count_green_tap(gt_row['exp_TAP_flags'].values[0])
            if not gt_row.empty and 'exp_TAP_flags' in gt_row.columns else 0)

        lh = pd.to_numeric(case_df['liabilities_H'], errors='coerce').dropna().values
        ll = pd.to_numeric(case_df['liabilities_L'], errors='coerce').dropna().values
        m['liab_h_mean'].append(np.mean(lh) if len(lh) else 0)
        m['liab_h_std'].append(np.std(lh) if len(lh) else 0)
        m['liab_l_mean'].append(np.mean(ll) if len(ll) else 0)
        m['liab_l_std'].append(np.std(ll) if len(ll) else 0)
        m['exp_liab_h'].append(
            float(gt_row['exp_liabilities_H'].values[0])
            if not gt_row.empty and pd.notna(gt_row['exp_liabilities_H'].values[0]) else 0)
        m['exp_liab_l'].append(
            float(gt_row['exp_liabilities_L'].values[0])
            if not gt_row.empty and pd.notna(gt_row['exp_liabilities_L'].values[0]) else 0)

    return m


def plot_identity_all_modes(m, out_dir):
    """Fig 1: Per-case identity to experimental — First / Most Similar / Average."""
    cases = m['cases']
    fig, ax = plt.subplots(figsize=(16, 7))
    x = np.arange(len(cases))
    w = 0.25

    ax.bar(x - w, m['id_first'], w,
           label=f'First (mean={np.mean(m["id_first"]):.1f}%)', color='#FF9800', alpha=0.85)
    ax.bar(x, m['id_best'], w,
           label=f'Most Similar (mean={np.mean(m["id_best"]):.1f}%)', color='#2196F3', alpha=0.85)
    ax.bar(x + w, m['id_avg'], w,
           label=f'Average (mean={np.mean(m["id_avg"]):.1f}%)', color='#4CAF50', alpha=0.85)

    ax.set_xlabel('Case', fontsize=12)
    ax.set_ylabel('Sequence Identity to Experimental (%)', fontsize=12)
    ax.set_title('Sequence Identity to Experimental Ground Truth — All Selection Modes\n'
                 '(Original/precursor excluded)', fontsize=14)
    ax.set_xticks(x)
    ax.set_xticklabels(cases, rotation=45, ha='right', fontsize=9)
    ax.legend(fontsize=11, loc='lower left')
    ax.set_ylim(0, 100)
    ax.axhline(y=80, color='gray', linestyle='--', alpha=0.5)
    ax.grid(axis='y', alpha=0.3)
    plt.tight_layout()
    plt.savefig(out_dir / 'fig1_identity_all_modes.png', dpi=150, bbox_inches='tight')
    plt.close()
    print('Saved fig1_identity_all_modes.png')


def plot_identity_mean_std(m, out_dir):
    """Fig 1b: Per-case mean +/- SD identity to experimental."""
    cases = m['cases']
    fig, ax = plt.subplots(figsize=(16, 7))
    x = np.arange(len(cases))

    ax.bar(x, m['id_mean'], yerr=m['id_std'], capsize=4,
           color='#2196F3', alpha=0.85, edgecolor='black', linewidth=0.5)
    ax.set_xlabel('Case', fontsize=12)
    ax.set_ylabel('Sequence Identity to Experimental (%)', fontsize=12)
    ax.set_title(f'Mean ± SD Sequence Identity to Experimental Ground Truth\n'
                 f'(Original excluded, overall mean={np.mean(m["id_mean"]):.1f}%)', fontsize=14)
    ax.set_xticks(x)
    ax.set_xticklabels(cases, rotation=45, ha='right', fontsize=9)
    ax.set_ylim(0, 100)
    ax.axhline(y=80, color='gray', linestyle='--', alpha=0.5)
    ax.grid(axis='y', alpha=0.3)
    plt.tight_layout()
    plt.savefig(out_dir / 'fig1b_identity_mean_std.png', dpi=150, bbox_inches='tight')
    plt.close()
    print('Saved fig1b_identity_mean_std.png')


def plot_germline_identity(m, out_dir):
    """Fig 2: Germline identity (IMGT) — Heavy and Light, agent vs experimental."""
    cases = m['cases']
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 10), sharex=True)
    x = np.arange(len(cases))
    w = 0.35

    ax1.bar(x - w / 2, m['gl_h_mean'], w, yerr=m['gl_h_std'], capsize=3,
            label=f'Agent (mean={np.mean(m["gl_h_mean"]):.1f}%)', color='#2196F3', alpha=0.85)
    ax1.bar(x + w / 2, m['exp_gl_h'], w,
            label=f'Experimental (mean={np.mean(m["exp_gl_h"]):.1f}%)', color='#E91E63', alpha=0.85)
    ax1.set_ylabel('Germline Identity (%)', fontsize=12)
    ax1.set_title('Heavy Chain — Germline Identity (IMGT)\n(Original excluded)', fontsize=13)
    ax1.legend(fontsize=11)
    ax1.set_ylim(50, 100)
    ax1.grid(axis='y', alpha=0.3)

    ax2.bar(x - w / 2, m['gl_l_mean'], w, yerr=m['gl_l_std'], capsize=3,
            label=f'Agent (mean={np.mean(m["gl_l_mean"]):.1f}%)', color='#2196F3', alpha=0.85)
    ax2.bar(x + w / 2, m['exp_gl_l'], w,
            label=f'Experimental (mean={np.mean(m["exp_gl_l"]):.1f}%)', color='#E91E63', alpha=0.85)
    ax2.set_xlabel('Case', fontsize=12)
    ax2.set_ylabel('Germline Identity (%)', fontsize=12)
    ax2.set_title('Light Chain — Germline Identity (IMGT)\n(Original excluded)', fontsize=13)
    ax2.set_xticks(x)
    ax2.set_xticklabels(cases, rotation=45, ha='right', fontsize=9)
    ax2.legend(fontsize=11)
    ax2.set_ylim(50, 100)
    ax2.grid(axis='y', alpha=0.3)

    plt.tight_layout()
    plt.savefig(out_dir / 'fig2_germline_identity.png', dpi=150, bbox_inches='tight')
    plt.close()
    print('Saved fig2_germline_identity.png')


def plot_cnnp(m, out_dir):
    """Fig 6: CNN_P humanness score — agent vs experimental."""
    cases = m['cases']
    fig, ax = plt.subplots(figsize=(16, 7))
    x = np.arange(len(cases))
    w = 0.35

    ax.bar(x - w / 2, m['cnnp_mean'], w, yerr=m['cnnp_std'], capsize=3,
           label=f'Agent (mean={np.mean(m["cnnp_mean"]):.3f})', color='#2196F3', alpha=0.85)
    ax.bar(x + w / 2, m['exp_cnnp'], w,
           label=f'Experimental (mean={np.mean(m["exp_cnnp"]):.3f})', color='#E91E63', alpha=0.85)
    ax.set_xlabel('Case', fontsize=12)
    ax.set_ylabel('CNN_P Humanness Score', fontsize=12)
    ax.set_title('CNN_P Humanness Score — Agent vs Experimental\n(Original excluded)', fontsize=14)
    ax.set_xticks(x)
    ax.set_xticklabels(cases, rotation=45, ha='right', fontsize=9)
    ax.legend(fontsize=11)
    ax.set_ylim(0, 1.1)
    ax.grid(axis='y', alpha=0.3)
    plt.tight_layout()
    plt.savefig(out_dir / 'fig6_humanness_cnnp.png', dpi=150, bbox_inches='tight')
    plt.close()
    print('Saved fig6_humanness_cnnp.png')


def plot_tap(m, out_dir):
    """Fig 7: TAP green flags — agent vs experimental."""
    cases = m['cases']
    fig, ax = plt.subplots(figsize=(16, 7))
    x = np.arange(len(cases))
    w = 0.35

    ax.bar(x - w / 2, m['tap_mean'], w, yerr=m['tap_std'], capsize=3,
           label=f'Agent (mean={np.mean(m["tap_mean"]):.2f}/5)', color='#2196F3', alpha=0.85)
    ax.bar(x + w / 2, m['exp_tap'], w,
           label=f'Experimental (mean={np.mean(m["exp_tap"]):.2f}/5)', color='#E91E63', alpha=0.85)

    # Annotate non-5 experimental values
    for i, v in enumerate(m['exp_tap']):
        if v is not None and v < 5:
            ax.text(i + w / 2, v + 0.05, f'{int(v)}', ha='center', va='bottom',
                    fontsize=9, fontweight='bold', color='red')

    ax.set_xlabel('Case', fontsize=12)
    ax.set_ylabel('Green TAP Flags (out of 5)', fontsize=12)
    ax.set_title('TAP Green Flags — Agent vs Experimental\n(Original excluded)', fontsize=14)
    ax.set_xticks(x)
    ax.set_xticklabels(cases, rotation=45, ha='right', fontsize=9)
    ax.legend(fontsize=11)
    ax.set_ylim(0, 5.5)
    ax.set_yticks(range(6))
    ax.grid(axis='y', alpha=0.3)
    plt.tight_layout()
    plt.savefig(out_dir / 'fig7_tap_flags.png', dpi=150, bbox_inches='tight')
    plt.close()
    print('Saved fig7_tap_flags.png')


def plot_liabilities(m, out_dir):
    """Fig 8: Liabilities (H and L) — agent vs experimental."""
    cases = m['cases']
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 10), sharex=True)
    x = np.arange(len(cases))
    w = 0.35

    ax1.bar(x - w / 2, m['liab_h_mean'], w, yerr=m['liab_h_std'], capsize=3,
            label=f'Agent (mean={np.mean(m["liab_h_mean"]):.1f})', color='#2196F3', alpha=0.85)
    ax1.bar(x + w / 2, m['exp_liab_h'], w,
            label=f'Experimental (mean={np.mean(m["exp_liab_h"]):.1f})', color='#E91E63', alpha=0.85)
    ax1.set_ylabel('Liabilities Count', fontsize=12)
    ax1.set_title('Heavy Chain Liabilities — Agent vs Experimental\n(Original excluded)', fontsize=13)
    ax1.legend(fontsize=11)
    ax1.grid(axis='y', alpha=0.3)

    ax2.bar(x - w / 2, m['liab_l_mean'], w, yerr=m['liab_l_std'], capsize=3,
            label=f'Agent (mean={np.mean(m["liab_l_mean"]):.1f})', color='#2196F3', alpha=0.85)
    ax2.bar(x + w / 2, m['exp_liab_l'], w,
            label=f'Experimental (mean={np.mean(m["exp_liab_l"]):.1f})', color='#E91E63', alpha=0.85)
    ax2.set_xlabel('Case', fontsize=12)
    ax2.set_ylabel('Liabilities Count', fontsize=12)
    ax2.set_title('Light Chain Liabilities — Agent vs Experimental\n(Original excluded)', fontsize=13)
    ax2.set_xticks(x)
    ax2.set_xticklabels(cases, rotation=45, ha='right', fontsize=9)
    ax2.legend(fontsize=11)
    ax2.grid(axis='y', alpha=0.3)

    plt.tight_layout()
    plt.savefig(out_dir / 'fig8_liabilities.png', dpi=150, bbox_inches='tight')
    plt.close()
    print('Saved fig8_liabilities.png')


def plot_dashboard(m, out_dir):
    """Fig 11: Summary dashboard — mean +/- SD across all cases."""
    metrics = [
        'Seq Identity\nto Exp (%)',
        'Germline ID\nHeavy (%)',
        'Germline ID\nLight (%)',
        'CNN_P\nHumanness',
        'TAP Green\nFlags (/5)',
        'Total\nLiabilities',
    ]

    a_liab_total = [h + l for h, l in zip(m['liab_h_mean'], m['liab_l_mean'])]
    e_liab_total = [h + l for h, l in zip(m['exp_liab_h'], m['exp_liab_l'])]

    agent_means = [
        np.mean(m['id_mean']),
        np.mean(m['gl_h_mean']),
        np.mean(m['gl_l_mean']),
        np.mean(m['cnnp_mean']),
        np.mean(m['tap_mean']),
        np.mean(a_liab_total),
    ]
    agent_stds = [
        np.std(m['id_mean']),
        np.std(m['gl_h_mean']),
        np.std(m['gl_l_mean']),
        np.std(m['cnnp_mean']),
        np.std(m['tap_mean']),
        np.std(a_liab_total),
    ]
    exp_means = [
        np.nan,
        np.mean(m['exp_gl_h']),
        np.mean(m['exp_gl_l']),
        np.mean(m['exp_cnnp']),
        np.mean(m['exp_tap']),
        np.mean(e_liab_total),
    ]
    exp_stds = [
        np.nan,
        np.std(m['exp_gl_h']),
        np.std(m['exp_gl_l']),
        np.std(m['exp_cnnp']),
        np.std(m['exp_tap']),
        np.std(e_liab_total),
    ]

    fig, axes = plt.subplots(1, 6, figsize=(18, 6))

    for i, ax in enumerate(axes):
        a_m, a_s = agent_means[i], agent_stds[i]
        e_m, e_s = exp_means[i], exp_stds[i]

        if i == 0:
            ax.bar([0], [a_m], yerr=[a_s], capsize=6, color='#2196F3', alpha=0.85, width=0.5)
            ax.text(0, a_m + a_s + 1, f'{a_m:.1f}', ha='center', va='bottom',
                    fontsize=11, fontweight='bold')
            ax.set_xticks([0])
            ax.set_xticklabels(['Agent'], fontsize=10)
        else:
            ax.bar([0, 1], [a_m, e_m], yerr=[a_s, e_s], capsize=6,
                   color=['#2196F3', '#E91E63'], alpha=0.85, width=0.5)
            for j, (val, std) in enumerate(zip([a_m, e_m], [a_s, e_s])):
                fmt = f'{val:.1f}' if val > 2 else f'{val:.3f}'
                if i == 4:
                    fmt = f'{val:.2f}'
                offset = 1 if val > 2 else 0.02
                ax.text(j, val + std + offset, fmt, ha='center', va='bottom',
                        fontsize=11, fontweight='bold')
            ax.set_xticks([0, 1])
            ax.set_xticklabels(['Agent', 'Exp'], fontsize=10)

        ax.set_title(metrics[i], fontsize=11, fontweight='bold')
        ax.grid(axis='y', alpha=0.3)

        if i == 0:
            ax.set_ylim(0, 100)
        elif i in [1, 2]:
            ax.set_ylim(50, 100)
        elif i == 3:
            ax.set_ylim(0, 1.15)
        elif i == 4:
            ax.set_ylim(0, 5.8)
        elif i == 5:
            ax.set_ylim(0, max(a_m, e_m) * 1.5)

    fig.suptitle('HumAb Benchmark Summary Dashboard (n=25 cases, Original excluded)\n'
                 'Mean ± SD across all cases', fontsize=14, fontweight='bold')
    plt.tight_layout()
    plt.savefig(out_dir / 'fig11_dashboard.png', dpi=150, bbox_inches='tight')
    plt.close()
    print('Saved fig11_dashboard.png')


def main():
    parser = argparse.ArgumentParser(description="Plot HumAb benchmark evaluation figures")
    parser.add_argument("agent_results", help="Directory with agent results and eval_all_modes.json")
    args = parser.parse_args()

    out_dir = Path(args.agent_results)
    eval_data, all_df, gt, case_order = load_data(out_dir)
    m = collect_metrics(eval_data, all_df, gt, case_order)

    n = len(m['cases'])
    print(f"\nGenerating figures for {n} cases...\n")

    plot_identity_all_modes(m, out_dir)
    plot_identity_mean_std(m, out_dir)
    plot_germline_identity(m, out_dir)
    plot_cnnp(m, out_dir)
    plot_tap(m, out_dir)
    plot_liabilities(m, out_dir)
    plot_dashboard(m, out_dir)

    print(f"\nAll figures saved to {out_dir}")


if __name__ == "__main__":
    main()
