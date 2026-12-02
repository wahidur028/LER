# P1 results: PA-LER offline dev gate (563 dev triggers; 375 with gold missing from E0)

LER equivalence through pa_core: 563/563. Out-of-fold (5-fold CV). Plan sha 807b77c8.

| Arm | Full support (all) | Full support (E0 missing gold) | Recall of missing groups | Precision of added | Avg k | k distribution | HotpotQA / 2Wiki / MuSiQue | Clue prompts / q | CE pairs / q | Est. inline s |
|---|---|---|---|---|---|---|---|---|---|---|
| LER k=1 | 0.6341 | 0.4507 | 0.4536 | 0.4093 | 1.00 | {0: 1, 1: 562} | 0.942 / 0.791 / 0.424 | 0.0 | 10.8 | 0.22 |
| LER k=2 | 0.7442 | 0.6160 | 0.5996 | 0.2705 | 2.00 | {0: 1, 2: 562} | 0.971 / 0.978 / 0.491 | 0.0 | 10.8 | 0.22 |
| LER k=3 | 0.7638 | 0.6453 | 0.6450 | 0.1940 | 2.99 | {0: 1, 3: 562} | 0.986 / 0.982 / 0.524 | 0.0 | 10.8 | 0.22 |
| LER k=4 | 0.7851 | 0.6773 | 0.6864 | 0.1548 | 3.99 | {0: 1, 4: 562} | 1.000 / 0.991 / 0.558 | 0.0 | 10.8 | 0.22 |
| LER-fullE0 k=2 | 0.7282 | 0.5920 | 0.5917 | 0.2669 | 2.00 | {0: 1, 2: 562} | 0.957 / 0.969 / 0.468 | 0.0 | 0.0 | 0.00 |
| PA k=1 | 0.6394 | 0.4587 | 0.4615 | 0.4164 | 1.00 | {0: 1, 1: 562} | 0.942 / 0.796 / 0.431 | 6.2 | 23.7 | 0.66 |
| PA k=2 | 0.7460 | 0.6187 | 0.6016 | 0.2714 | 2.00 | {0: 1, 2: 562} | 0.971 / 0.978 / 0.494 | 6.2 | 23.7 | 0.66 |
| PA k=3 | 0.7673 | 0.6507 | 0.6469 | 0.1945 | 2.99 | {0: 1, 3: 562} | 0.986 / 0.982 / 0.532 | 6.2 | 23.7 | 0.66 |
| PA k=4 | 0.7869 | 0.6800 | 0.6805 | 0.1535 | 3.99 | {0: 1, 4: 562} | 1.000 / 0.991 / 0.561 | 6.2 | 23.7 | 0.66 |
| PA-adaptive R1 kmin=1 | 0.7780 | 0.6667 | 0.6667 | 0.1595 | 3.76 | {0: 1, 1: 33, 2: 9, 3: 12, 4: 508} | 1.000 / 0.991 / 0.543 | 10.5 | 26.5 | 0.86 |
| PA-adaptive R1 kmin=2 | 0.7798 | 0.6693 | 0.6726 | 0.1578 | 3.84 | {0: 1, 2: 36, 3: 15, 4: 511} | 1.000 / 0.991 / 0.546 | 10.7 | 26.5 | 0.86 |
| PA-adaptive R2 kmin=1 | 0.7353 | 0.6027 | 0.6036 | 0.2122 | 2.56 | {0: 1, 1: 257, 2: 13, 3: 9, 4: 283} | 0.957 / 0.960 / 0.491 | 9.3 | 25.5 | 0.80 |
| PA-adaptive R2 kmin=2 | 0.7655 | 0.6480 | 0.6489 | 0.1930 | 3.03 | {0: 1, 2: 266, 3: 11, 4: 285} | 0.971 / 0.987 / 0.528 | 10.0 | 26.1 | 0.83 |

| Contrast (full support, all triggers) | Δ | 95% CI |
|---|---|---|
| PA k=2 - LER k=2 | +0.0018 | [+0.0000, +0.0053] |
| PA k=2 - LER-fullE0 k=2 | +0.0178 | [-0.0018, +0.0391] |
| LER-fullE0 k=2 - LER k=2 | -0.0160 | [-0.0355, +0.0036] |
| PA-adaptive R1 kmin=1 - LER k=4 | -0.0071 | [-0.0213, +0.0071] |
| PA-adaptive R1 kmin=2 - LER k=4 | -0.0053 | [-0.0195, +0.0071] |
| PA-adaptive R2 kmin=1 - LER k=4 | -0.0497 | [-0.0710, -0.0302] |
| PA-adaptive R2 kmin=2 - LER k=4 | -0.0195 | [-0.0355, -0.0053] |

Adaptive margin over the LER fixed-k line at its average k: PA-adaptive R1 kmin=1 -0.0021, PA-adaptive R1 kmin=2 -0.0019, PA-adaptive R2 kmin=1 -0.0198, PA-adaptive R2 kmin=2 +0.0012

Fitted per fold: f0: floor 0.7, pi0 4.0, Platt a 0.155 b -2.781, tau {'R1 kmin=1': 0.05, 'R1 kmin=2': 0.05, 'R2 kmin=1': 0.05, 'R2 kmin=2': 0.05}; f1: floor 0.7, pi0 4.0, Platt a 0.156 b -2.813, tau {'R1 kmin=1': 0.05, 'R1 kmin=2': 0.05, 'R2 kmin=1': 0.05, 'R2 kmin=2': 0.05}; f2: floor 0.95, pi0 4.0, Platt a 0.144 b -2.742, tau {'R1 kmin=1': 0.05, 'R1 kmin=2': 0.05, 'R2 kmin=1': 0.05, 'R2 kmin=2': 0.05}; f3: floor 0.7, pi0 4.0, Platt a 0.156 b -2.793, tau {'R1 kmin=1': 0.05, 'R1 kmin=2': 0.05, 'R2 kmin=1': 0.05, 'R2 kmin=2': 0.05}; f4: floor 0.7, pi0 4.0, Platt a 0.158 b -2.770, tau {'R1 kmin=1': 0.05, 'R1 kmin=2': 0.05, 'R2 kmin=1': 0.05, 'R2 kmin=2': 0.05}

Stop reasons: PA-adaptive R1 kmin=1: {'k_max': 508, 'low_p': 54, 'pool_exhausted': 1}; PA-adaptive R1 kmin=2: {'k_max': 511, 'low_p': 51, 'pool_exhausted': 1}; PA-adaptive R2 kmin=1: {'chain_complete': 237, 'k_max': 283, 'low_p': 42, 'pool_exhausted': 1}; PA-adaptive R2 kmin=2: {'chain_complete': 234, 'k_max': 285, 'low_p': 43, 'pool_exhausted': 1}

## Gate G1

- G1.1 PA k=2 - LER k=2 >= +0.030 and CI excludes 0: **False**
- G1.2 best adaptive (PA-adaptive R2 kmin=2) above LER fixed-k line: **True**
- G1.3 PA k=2 - LER-fullE0 k=2 > 0: **True**
- PASS: **False**
