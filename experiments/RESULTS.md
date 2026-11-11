# Experiment results

Data collected 2026-11-11T16:20:39+00:00 from Polymarket's public APIs: 5077 resolved Yes/No markets (volume >= $10k). Categories: crypto 120, economy 916, finance 170, geopolitics 1228, other 24, politics 774, sports 555, tech 1233, weather 57.

Prices are taken 1 and 7 days before each market's *scheduled* end date, and only if the market was still open at that moment. (A first version measured from the actual resolution time; that leaked the outcome - a YES that resolves early was observed right before its news - and showed a fake +8-point YES edge. It is gone after the fix.)

Every return below is per $1 staked, after a 1-cent slippage assumption and the market's real taker fee (61% of these markets charge one). 95% confidence intervals in brackets.

## 1. Is the market calibrated? (price vs how often YES actually happened)

**7 days before resolution — all**

| price bucket | n | avg price | YES rate | gap |
|---|---|---|---|---|
| 0.00-0.05 | 1542 | 0.013 | 0.012 | -0.002 ± 0.005 |
| 0.05-0.15 | 619 | 0.091 | 0.084 | -0.007 ± 0.022 |
| 0.15-0.30 | 522 | 0.226 | 0.230 | +0.004 ± 0.036 |
| 0.30-0.50 | 424 | 0.392 | 0.399 | +0.006 ± 0.047 |
| 0.50-0.70 | 273 | 0.596 | 0.626 | +0.030 ± 0.057 |
| 0.70-0.85 | 167 | 0.774 | 0.790 | +0.016 ± 0.062 |
| 0.85-0.95 | 142 | 0.906 | 0.908 | +0.003 ± 0.047 |
| 0.95-1.00 | 120 | 0.975 | 0.983 | +0.008 ± 0.023 |

**7 days before resolution — excluding sports**

| price bucket | n | avg price | YES rate | gap |
|---|---|---|---|---|
| 0.00-0.05 | 1527 | 0.013 | 0.012 | -0.001 ± 0.005 |
| 0.05-0.15 | 594 | 0.091 | 0.086 | -0.005 ± 0.023 |
| 0.15-0.30 | 339 | 0.217 | 0.263 | +0.045 ± 0.047 |
| 0.30-0.50 | 273 | 0.387 | 0.381 | -0.006 ± 0.058 |
| 0.50-0.70 | 205 | 0.602 | 0.615 | +0.012 ± 0.067 |
| 0.70-0.85 | 151 | 0.776 | 0.788 | +0.012 ± 0.065 |
| 0.85-0.95 | 140 | 0.906 | 0.907 | +0.001 ± 0.048 |
| 0.95-1.00 | 120 | 0.975 | 0.983 | +0.008 ± 0.023 |

**1 day before resolution — all**

| price bucket | n | avg price | YES rate | gap |
|---|---|---|---|---|
| 0.00-0.05 | 2098 | 0.009 | 0.011 | +0.002 ± 0.005 |
| 0.05-0.15 | 370 | 0.090 | 0.097 | +0.007 ± 0.030 |
| 0.15-0.30 | 424 | 0.224 | 0.236 | +0.012 ± 0.040 |
| 0.30-0.50 | 346 | 0.392 | 0.416 | +0.024 ± 0.052 |
| 0.50-0.70 | 276 | 0.589 | 0.572 | -0.016 ± 0.058 |
| 0.70-0.85 | 159 | 0.775 | 0.786 | +0.011 ± 0.064 |
| 0.85-0.95 | 132 | 0.907 | 0.886 | -0.021 ± 0.054 |
| 0.95-1.00 | 320 | 0.980 | 0.984 | +0.004 ± 0.014 |

**1 day before resolution — excluding sports**

| price bucket | n | avg price | YES rate | gap |
|---|---|---|---|---|
| 0.00-0.05 | 2072 | 0.009 | 0.012 | +0.002 ± 0.005 |
| 0.05-0.15 | 303 | 0.089 | 0.106 | +0.017 ± 0.035 |
| 0.15-0.30 | 238 | 0.220 | 0.252 | +0.032 ± 0.055 |
| 0.30-0.50 | 221 | 0.388 | 0.412 | +0.024 ± 0.065 |
| 0.50-0.70 | 179 | 0.594 | 0.542 | -0.052 ± 0.073 |
| 0.70-0.85 | 131 | 0.775 | 0.779 | +0.004 ± 0.071 |
| 0.85-0.95 | 128 | 0.908 | 0.883 | -0.025 ± 0.056 |
| 0.95-1.00 | 320 | 0.980 | 0.984 | +0.004 ± 0.014 |

## 2. Market accuracy by category (Brier score, lower = more accurate)

| category | T-7d Brier (n) | T-1d Brier (n) |
|---|---|---|
| crypto | — | 0.0588 (66) |
| economy | 0.0851 (807) | 0.0698 (800) |
| finance | 0.0934 (114) | 0.1574 (80) |
| geopolitics | 0.0751 (886) | 0.0516 (995) |
| other | 0.1015 (9) | 0.0983 (24) |
| politics | 0.0998 (576) | 0.0978 (598) |
| sports | 0.1778 (460) | 0.1740 (533) |
| tech | 0.0792 (957) | 0.0375 (972) |
| weather | — | 0.2315 (57) |
| ALL | 0.0950 (3809) | 0.0793 (4125) |

## 3. Simple strategies, no AI (what the AI has to beat)

**Entered 7 days before resolution**

| strategy | bets | win rate | ROI per $1 [95% CI] |
|---|---|---|---|
| Buy YES on longshots (<15%) | 2161 | 3% | -50.2% [-65.1%, -35.3%] |
| Buy NO on longshots (<15%) | 2161 | 97% | -0.3% [-1.1%, +0.5%] |
| Buy YES on favorites (>85%) | 258 | 94% | -0.8% [-3.8%, +2.3%] |
| Buy NO on favorites (>85%) | 258 | 6% | -37.6% [-70.1%, -5.1%] |
| Buy YES on 40-60% markets | 329 | 52% | +2.7% [-8.1%, +13.4%] |
| Random side, agent price range 5-95% (the cost hurdle) | 2150 | 52% | -0.7% [-7.5%, +6.0%] |

<details><summary>Buy YES on longshots (<15%) by category</summary>

| category | bets | ROI [95% CI] |
|---|---|---|
| economy | 495 | -47.9% [-78.3%, -17.4%] |
| finance | 67 | -100.0% [-100.0%, -100.0%] |
| geopolitics | 595 | -64.7% [-79.9%, -49.6%] |
| politics | 365 | -35.3% [-68.7%, -1.9%] |
| sports | 40 | -73.4% [-125.5%, -21.4%] |
| tech | 596 | -39.4% [-79.4%, +0.6%] |

</details>

<details><summary>Buy NO on longshots (<15%) by category</summary>

| category | bets | ROI [95% CI] |
|---|---|---|
| economy | 495 | -0.9% [-2.5%, +0.7%] |
| finance | 67 | +2.7% [+1.9%, +3.5%] |
| geopolitics | 595 | -0.7% [-2.3%, +0.9%] |
| politics | 365 | +0.3% [-2.0%, +2.5%] |
| sports | 40 | +4.3% [-1.1%, +9.7%] |
| tech | 596 | -0.3% [-1.6%, +1.0%] |

</details>

<details><summary>Buy YES on favorites (>85%) by category</summary>

| category | bets | ROI [95% CI] |
|---|---|---|
| economy | 66 | -1.4% [-6.7%, +3.9%] |
| geopolitics | 56 | -1.7% [-9.9%, +6.5%] |
| politics | 32 | -5.0% [-15.8%, +5.9%] |
| tech | 98 | +1.1% [-3.1%, +5.3%] |

</details>

<details><summary>Buy NO on favorites (>85%) by category</summary>

| category | bets | ROI [95% CI] |
|---|---|---|
| economy | 66 | -57.2% [-105.8%, -8.6%] |
| geopolitics | 56 | -11.6% [-88.9%, +65.7%] |
| politics | 32 | +47.4% [-120.1%, +214.9%] |
| tech | 98 | -63.3% [-99.1%, -27.4%] |

</details>

<details><summary>Buy YES on 40-60% markets by category</summary>

| category | bets | ROI [95% CI] |
|---|---|---|
| economy | 52 | -10.7% [-37.3%, +16.0%] |
| geopolitics | 48 | +7.5% [-21.1%, +36.1%] |
| politics | 34 | +3.4% [-30.6%, +37.4%] |
| sports | 124 | +11.0% [-6.7%, +28.7%] |
| tech | 55 | -10.4% [-36.0%, +15.3%] |

</details>

<details><summary>Random side, agent price range 5-95% (the cost hurdle) by category</summary>

| category | bets | ROI [95% CI] |
|---|---|---|
| economy | 374 | +5.3% [-10.7%, +21.3%] |
| finance | 60 | -19.9% [-45.9%, +6.1%] |
| geopolitics | 456 | +7.3% [-9.8%, +24.4%] |
| politics | 371 | -7.8% [-26.2%, +10.6%] |
| sports | 445 | -0.9% [-12.3%, +10.4%] |
| tech | 437 | -4.4% [-18.5%, +9.6%] |

</details>

**Entered 1 day before resolution**

| strategy | bets | win rate | ROI per $1 [95% CI] |
|---|---|---|---|
| Buy YES on longshots (<15%) | 2468 | 2% | -58.8% [-72.1%, -45.5%] |
| Buy NO on longshots (<15%) | 2468 | 98% | -0.6% [-1.3%, -0.0%] |
| Buy YES on favorites (>85%) | 450 | 96% | -1.1% [-3.1%, +0.8%] |
| Buy NO on favorites (>85%) | 450 | 4% | -41.5% [-71.8%, -11.3%] |
| Buy YES on 40-60% markets | 319 | 46% | -10.2% [-21.0%, +0.6%] |
| Random side, agent price range 5-95% (the cost hurdle) | 1710 | 51% | -2.4% [-9.2%, +4.3%] |
| Momentum: price rose >10pt in the last week -> buy YES (fell -> NO) | 554 | 73% | -3.6% [-9.7%, +2.5%] |
| Reversal: price rose >10pt -> buy NO (fell -> YES) | 554 | 27% | -4.0% [-25.5%, +17.4%] |

<details><summary>Buy YES on longshots (<15%) by category</summary>

| category | bets | ROI [95% CI] |
|---|---|---|
| crypto | 44 | -29.0% [-135.9%, +78.0%] |
| economy | 525 | -68.5% [-90.1%, -46.8%] |
| finance | 21 | -100.0% [-100.0%, -100.0%] |
| geopolitics | 686 | -65.8% [-86.3%, -45.2%] |
| politics | 373 | -30.1% [-71.2%, +11.1%] |
| sports | 93 | -67.0% [-99.2%, -34.7%] |
| tech | 694 | -69.2% [-98.0%, -40.4%] |

</details>

<details><summary>Buy NO on longshots (<15%) by category</summary>

| category | bets | ROI [95% CI] |
|---|---|---|
| crypto | 44 | -3.3% [-9.7%, +3.0%] |
| economy | 525 | -0.6% [-1.8%, +0.7%] |
| finance | 21 | +3.0% [+1.3%, +4.8%] |
| geopolitics | 686 | -0.3% [-1.4%, +0.7%] |
| politics | 373 | -2.2% [-4.3%, -0.2%] |
| sports | 93 | +2.5% [-2.0%, +7.0%] |
| tech | 694 | +0.1% [-0.9%, +1.0%] |

</details>

<details><summary>Buy YES on favorites (>85%) by category</summary>

| category | bets | ROI [95% CI] |
|---|---|---|
| economy | 81 | -4.3% [-9.7%, +1.1%] |
| geopolitics | 118 | +0.4% [-3.1%, +3.8%] |
| politics | 44 | -6.8% [-16.9%, +3.3%] |
| tech | 172 | +1.1% [-1.0%, +3.2%] |

</details>

<details><summary>Buy NO on favorites (>85%) by category</summary>

| category | bets | ROI [95% CI] |
|---|---|---|
| economy | 81 | -15.7% [-98.8%, +67.4%] |
| geopolitics | 118 | -66.1% [-99.9%, -32.3%] |
| politics | 44 | +71.8% [-87.5%, +231.0%] |
| tech | 172 | -68.8% [-114.3%, -23.4%] |

</details>

<details><summary>Buy YES on 40-60% markets by category</summary>

| category | bets | ROI [95% CI] |
|---|---|---|
| economy | 51 | -8.9% [-36.0%, +18.1%] |
| geopolitics | 40 | -18.3% [-50.0%, +13.5%] |
| politics | 51 | -17.0% [-44.7%, +10.8%] |
| sports | 132 | -1.9% [-18.4%, +14.6%] |

</details>

<details><summary>Random side, agent price range 5-95% (the cost hurdle) by category</summary>

| category | bets | ROI [95% CI] |
|---|---|---|
| economy | 268 | +7.1% [-9.8%, +23.9%] |
| finance | 56 | +12.4% [-36.0%, +60.8%] |
| geopolitics | 317 | -6.3% [-22.0%, +9.5%] |
| politics | 262 | -5.8% [-24.2%, +12.5%] |
| sports | 507 | -3.4% [-14.2%, +7.3%] |
| tech | 225 | -1.9% [-23.1%, +19.2%] |
| weather | 48 | -2.3% [-42.0%, +37.4%] |

</details>

## 4. How much of an 8-point edge do fees eat?

| price | fee rate | fee per share | share of an 8-pt edge |
|---|---|---|---|
| 0.1 | 0.03 | 0.0027 | 3% |
| 0.1 | 0.04 | 0.0036 | 5% |
| 0.1 | 0.05 | 0.0045 | 6% |
| 0.1 | 0.07 | 0.0063 | 8% |
| 0.3 | 0.03 | 0.0063 | 8% |
| 0.3 | 0.04 | 0.0084 | 10% |
| 0.3 | 0.05 | 0.0105 | 13% |
| 0.3 | 0.07 | 0.0147 | 18% |
| 0.5 | 0.03 | 0.0075 | 9% |
| 0.5 | 0.04 | 0.0100 | 12% |
| 0.5 | 0.05 | 0.0125 | 16% |
| 0.5 | 0.07 | 0.0175 | 22% |
| 0.7 | 0.03 | 0.0063 | 8% |
| 0.7 | 0.04 | 0.0084 | 11% |
| 0.7 | 0.05 | 0.0105 | 13% |
| 0.7 | 0.07 | 0.0147 | 18% |
| 0.9 | 0.03 | 0.0027 | 3% |
| 0.9 | 0.04 | 0.0036 | 4% |
| 0.9 | 0.05 | 0.0045 | 6% |
| 0.9 | 0.07 | 0.0063 | 8% |

## 5. Sum-of-prices arbitrage, live scan

1000 active events scanned, 116 complete multi-outcome events, 2 with all-in cost below payout right now.

| event | side | legs | profit after fees | days to resolution | baskets at top of book |
|---|---|---|---|---|---|
| Discord IPO Closing Market Cap | YES | 8 | +3.51% | 415.5 | 5.0 |
| Bromley FC vs. Notts County FC | YES | 3 | +0.53% | 2.9 | 0.33 |

## 6. Single forecast vs ensemble median

Cannot be backtested honestly: Claude's web search would find the already-known outcomes of resolved markets. The agent therefore records every sample live and scores market price vs first sample vs median once each analysed market resolves (dashboard: "مقارنة دقة التوقعات").
