# T4_contributions_to_overall_gains

Contributions use the overall weights (1/4500 per question); non-trigger answers are unchanged, so A + B equals the overall gain exactly. contribution_X is NOT the within-class mean difference: the within-class means (pooled over class triggers, and macro9) are given in the within_class_mean_diff_* columns. share_B_pct is contribution_B / overall x 100 (for LER - Whole pool the two parts have opposite signs).

| study | contrast | metric | contribution_A | contribution_B | within_class_mean_diff_A_pooled | within_class_mean_diff_A_macro9 | within_class_mean_diff_B_pooled | within_class_mean_diff_B_macro9 | sum_A_plus_B | overall_gain_from_rows | share_B_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|
| recovery | LER - RAG baseline | F1 | 0.02423 | 0.10005 | 0.2686 | 0.2761 | 0.4263 | 0.5047 | 0.12428 | 0.12428 | 80.5 |
| recovery | LER - RAG baseline | EM | 0.01911 | 0.09222 | 0.2118 | 0.2146 | 0.393 | 0.4459 | 0.11133 | 0.11133 | 82.8 |
| recovery | Whole pool - RAG baseline | F1 | 0.02159 | 0.11686 | 0.2393 | 0.2456 | 0.498 | 0.5741 | 0.13844 | 0.13844 | 84.4 |
| recovery | Whole pool - RAG baseline | EM | 0.01667 | 0.10756 | 0.1847 | 0.1863 | 0.4583 | 0.5071 | 0.12422 | 0.12422 | 86.6 |
| recovery | LER - Whole pool | F1 | 0.00264 | -0.01681 | 0.0293 | 0.0305 | -0.0716 | -0.0694 | -0.01417 | -0.01417 | 118.6 |
| recovery | LER - Whole pool | EM | 0.00244 | -0.01533 | 0.0271 | 0.0283 | -0.0653 | -0.0612 | -0.01289 | -0.01289 | 119.0 |
| fourpol | LER - Append two | F1 | 0.00184 | 0.04371 | 0.0204 | 0.0198 | 0.1863 | 0.2174 | 0.04555 | 0.04555 | 96.0 |
| fourpol | LER - Append two | EM | 0.002 | 0.04022 | 0.0222 | 0.0224 | 0.1714 | 0.1879 | 0.04222 | 0.04222 | 95.3 |
| fourpol | LER - Append four | F1 | 0.00054 | 0.00857 | 0.006 | 0.0093 | 0.0365 | 0.0384 | 0.00911 | 0.00911 | 94.1 |
| fourpol | LER - Append four | EM | 0.00022 | 0.00689 | 0.0025 | 0.0076 | 0.0294 | 0.0193 | 0.00711 | 0.00711 | 96.9 |
| fourpol | LER - Title only | F1 | 0.00218 | 0.01355 | 0.0242 | 0.0235 | 0.0578 | 0.0904 | 0.01574 | 0.01574 | 86.1 |
| fourpol | LER - Title only | EM | 0.002 | 0.01244 | 0.0222 | 0.0225 | 0.053 | 0.0748 | 0.01444 | 0.01444 | 86.2 |
