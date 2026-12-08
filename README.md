# GMX v2 Growth, Referral Channel, Incentive DiD & Risk-Signal Analytics

> **Web3 Exchange Growth, Channel & Marketing Risk Analytics Portfolio** | Built on **100% real on-chain GMX v2 data** (Arbitrum & Avalanche Subsquid + real Binance `ARBUSDT` daily closes; independently cross-checked 3/3 against Arbitrum One JSON-RPC) — **zero synthetic users, zero simulated markets, zero fabricated fraud labels**.
>
> **Tech Stack**: `SQL (DuckDB)` · `Python` · `Date-Paired DiD (Newey-West HAC 7/14/28d + Event Study + Placebo)` · `Pre-Experiment A/B Power Analysis` · `Excel (Formula-Driven Weekly Ops Report)` · `Tableau Public CSV Marts` · `pytest`

[English Summary](#english-summary) · [核心业务发现](#核心业务发现) · [可视化图表](#可视化图表) · [交付物与复现](#交付物与复现) · [最终审计报告](AUDIT_FINAL_REPORT.md)

---

## English Summary

Built for **Web3 Growth Data Analyst / Channel Operations / Business Finance & Marketing Risk** roles using real GMX v2 Arbitrum referral API census data (`2026-06-01` to `2026-11-30`: **374 active affiliates**, **2,935 active referred traders**, **112,985 unique bound addresses**, **$9.00B referred volume** — *note: referral-endpoint census only, not total GMX platform volume*) plus a 3.4-year dual-chain daily panel (`2023-08-01` to `2026-12-06`, 0 missing days):

- **Channel & Affiliate Performance (Native vs. Snapshot Attribution Separated)**:
  - *Native historical affiliate aggregation* (`affiliateReferralTradeStatsByHours`): `374` active affiliates (`188` ≥`$100K`), `$9.00B` referred volume, `$244.97K` rebates (`0.27 bps`), `$290.93K` trader discounts (`$535.90K` combined subsidy = `0.60 bps`); Top 1% (`4` affiliates) drive `70.31%` of volume (Top 10 = `84.5%`).
  - *Current-snapshot `traderReferrals` mapping*: explicitly separated from native affiliate stats because `traderReferrals` reflects latest bound code only (`4.8%` of historical affiliate volume maps to 0 current traders due to later code switching).
- **Timestamp-Calibrated Acquisition Funnel & Exact vs. Interval Retention**:
  - Strictly deduplicated to `112,985` unique bound addresses (`112,406` new-to-window + `579` existing traders binding a new code), using binding timestamp `bind_ts` vs. hourly trade buckets (`1,217` same-hour ambiguous binds flagged). Unverified codes are classified as `UNKNOWN`.
  - **External Affiliate / KOL (`n = 1,588`)**: Strict post-bind-hour conversion **`77.46%`**, Inclusive (`>= bind hour`) conversion **`86.21%`**, Fixed D7 bind-to-trade conversion **`84.69%`**; Exact Day +7 retention **`20.6%`** / Rolling D1–7 repeat **`63.3%`**; Exact Day +30 **`12.4%`** / Rolling D8–30 **`49.1%`**.
  - **All Converted Referred Traders** (anchored at inclusive first observed post-bind trade, right-censoring calibrated): Exact Day +7 **`21.51%`** (`436/2,027`) / Rolling D1–7 **`62.66%`** (`1,270/2,027`); Exact Day +30 **`14.01%`** (`241/1,720`) / Rolling D8–30 **`53.95%`** (`928/1,720`).
- **Date-Paired DiD Evaluation of Arbitrum STIP (`2023-11-08` to `2024-03-29`) & Budget Cost Recovery**:
  - Paired cross-chain difference series (`Δy_t = log1p(Y_arb,t) - log1p(Y_avax,t)`, Newey-West HAC `lag=14` with `7/14/28d` lag & baseline sensitivity, monthly Event Study, and `2023-09-25` in-time placebo `p = 0.4203`). *Causal Limit*: `N_treated = 1` vs `N_control = 1` cannot isolate concurrent chain-level shocks; pre-trend `p > 0.05` is a diagnostic, not causal proof.
  - **Multiplicative Counterfactual (Log-DiD)**: Volume `+116.1%` (`+$15.93B`), Protocol Fees `+94.7%` (`+$11.82M`, 95% CI `[$9.10M, $14.06M]`); **Level DiD**: `+$168.6M/day` volume, `+$141.0K/day` fees (`p < 0.0001`). Post-STIP log-lift decays sharply toward baseline after emissions stop.
  - **Budget-Scenario Cost Recovery (NOT Net ROI)**: Under the public 12M ARB STIP grant (Arbitrum DAO STIP, Nov 2023; 10M ARB direct trading+LP mid-scenario @ real avg Binance `ARBUSDT = $1.6156` → `$16.16M`), **Budget-Scenario Gross Fee Recovery Ratio = `73.2%`** (95% CI `[56.3%, 87.0%]`), and under GMX v2's public fee-split assumption (`63%` GM LPs / `27%` GMX Stakers / `10%` Treasury → `37%` non-LP), **Assumed 37% Protocol+Staker Recovery Ratio = `27.1%`**.
- **Self-Referral & Manual-Review Risk-Signal Audit**:
  - `NO_RULE_HIT` (`2,825` traders, `$352.9K` = `65.84%`).
  - `SELF_REFERRAL_SAME_ADDRESS` (`trader == affiliate`, `59` addresses): **`$133,986`** (`25.00%`) risk-associated subsidy payout (`$77,439` affiliate rebate portion). *Note*: GMX v2 smart contracts do not prohibit self-referral on-chain; reported strictly as a policy-efficiency finding, not a violation claim.
  - Heuristic signals (`MANUAL_REVIEW_1TO1_PROXY`, `CAPTIVE_AFFILIATE`, `BURST_VOLUME`; `51` addresses): `$49,061` (`9.15%`) flagged for human ops review. Confirmed fraud loss = **N/A** (no KYC/ground-truth labels).
- **Pre-Experiment A/B Design Proposal (Not Executed)**: Separates Post-First-Trade randomization, Bind-Time ITT randomization, and Affiliate Cluster randomization (`DEFF`), alongside a formula-driven 4-sheet Excel weekly ops workbook and 5 Tableau Public CSV marts.

---

## 核心业务发现（100% 真实链上数据）

### 1. 渠道质量与归属边界（[CHANNEL_PERFORMANCE_REPORT.md](reports/CHANNEL_PERFORMANCE_REPORT.md)）
- **原生代理侧聚合统计**（GMX v2 Arbitrum 推荐接口 6 个月普查，非 GMX 全平台全量交易）：活跃代理 **`374`** 家、有效代理（≥`$100K`）**`188`** 家（`50.3%`）、推荐成交额 **`$9.00B`**、总渠道补贴 **`$535.90K`**（代理返佣 `$244.97K` + 交易折扣 `$290.93K`，综合 `0.60 bps`）；**Top 1%（4 家代理）贡献 `70.31%` 成交额**（Top 10 占 `84.5%`）。
- **当前快照映射推断统计**：明确标注 `traderReferrals` 仅保存最新绑定关系（`4.8%` 历史代理成交额因用户后续改绑而对应 0 当前映射用户），与原生聚合统计严格隔离呈现。

### 2. 时间戳校准漏斗与留存（[FUNNEL_LIFECYCLE_REPORT.md](reports/FUNNEL_LIFECYCLE_REPORT.md)）
- 严格按唯一地址去重（`112,985` 户，含 `112,406` 新增与 `579` 已有交易者改绑），按 `bind_ts` 与小时桶对齐并披露 `1,217` 户同小时模糊交易；无归属或空码归为 `UNKNOWN`。
- **外部代理 / KOL 渠道（`n = 1,588`）**：严格绑定后（`> bind hr`）转化率 **`77.46%`**，包含同小时成交的宽松口径 **`86.21%`**，固定 D7 绑定转化 **`84.69%`**；精确 D7 留存 **`20.6%`** / 区间 D1–7 复交易 **`63.3%`**；精确 D30 **`12.4%`** / 区间 D8–30 **`49.1%`**。
- **全量转化交易者**（以包含同小时的首次观察成交为起点、右侧校准分母）：精确 D7 留存 **`21.51%`**（区间 D1–7 复交易 **`62.66%`**），精确 D30 留存 **`14.01%`**（区间 D8–30 复交易 **`53.95%`**）。

### 3. 日期配对 DiD 评估 STIP 激励与预算回收情景（[INCENTIVE_DID_ROI_REPORT.md](reports/INCENTIVE_DID_ROI_REPORT.md)）
- 构造日度跨链差值序列（Arbitrum 实验组 vs Avalanche 对照组，Newey-West HAC `7/14/28d` 滞后敏感性 + 月度 Event Study + `2023-09-25` 事前安慰剂检验 `p = 0.4203`）。**因果边界声明**：仅 1 条处理链与 1 条对照链，无法完全剥离链级同期生态冲击，事前趋势 `p > 0.05` 不等于因果识别成立。
- **乘法反事实估计（对数 DiD）**：STIP 期间成交额 `+116.1%`（`+$15.93B`）、协议总手续费 `+94.7%`（`+$11.82M`，95% CI `[$9.10M, $14.06M]`）；**水平值 DiD**：日均增量成交额 `+$168.6M/天`、手续费 `+$141.0K/天`（`p < 0.0001`）；激励结束后对数相对提升迅速回落。
- **预算成本回收情景（非净 ROI）**：依据 Arbitrum DAO 公开 STIP 1,200 万 ARB 拨款（[Arbitrum Governance STIP](https://forum.arbitrum.foundation/)，2023-11 启动；对照组 Avalanche 未获 Arbitrum DAO ARB 拨款），在 1,000 万 ARB 直投情景（按同期真实 Binance `ARBUSDT` 均价 `$1.6156` 折算 `$16.16M`）下：**总手续费回收率 = `73.2%`**（95% CI `[56.3%, 87.0%]`）；按 GMX v2 公开费用分配情景假设（63% GM LP / 27% GMX 质押者 / 10% 国库 → 非 LP 侧 `37%`），**协议与质押者侧回收率 = `27.1%`**。

### 4. 同址自推与风险信号人工审核队列（[ANTI_SYBIL_LEAKAGE_REPORT.md](reports/ANTI_SYBIL_LEAKAGE_REPORT.md)）
- 未命中规则组统一标为 `NO_RULE_HIT`（`2,825` 户，`$352.9K` = `65.84%`）。
- **同址自推（`SELF_REFERRAL_SAME_ADDRESS`, `trader == affiliate`）**：`59` 个地址关联补贴 **`$133,985.77`**（占 `25.00%`，其中代理返佣部分 `$77,439.00`）。由于 GMX v2 合约未在链上禁止自推，本项仅作**返佣政策效率评估**，不对任何具体账户作违规认定。
- **启发式待审信号（`MANUAL_REVIEW_*`）**：`51` 个地址关联补贴 `$49,061`（`9.15%`），归入人工复核队列；无 KYC/人工审核标签，**确认违规损失记为 N/A**（不虚构 Precision/Recall）。

---

## 可视化图表

### 1. 渠道质量与帕累托集中度
![Channel Quality](reports/figures/fig01_channel_quality.png)

### 2. 时间戳校准漏斗与留存敏感性
![Funnel & Lifecycle](reports/figures/fig02_funnel_lifecycle.png)

### 3. 日期配对 DiD、Event Study 与预算回收情景
![Incentive DiD & ROI](reports/figures/fig03_incentive_did_roi.png)

### 4. 同址自推与待审风险信号关联补贴审计
![Risk Signal Audit](reports/figures/fig04_anti_sybil_leakage.png)

---

## 交付物与复现

- **SQL Casebook**：[`sql/growth_analytics_casebook.sql`](sql/growth_analytics_casebook.sql)
- **A/B 实验设计方案（未执行）**：[`reports/AB_EXPERIMENT_DESIGN.md`](reports/AB_EXPERIMENT_DESIGN.md)（区分首单后随机化、绑定时 ITT 与代理聚类随机化 `DEFF`）
- **Excel 运营周报（4-Sheet 动态公式）**：[`reports/weekly_ops_report_2026-11.xlsx`](reports/weekly_ops_report_2026-11.xlsx)
- **Tableau Public 宽表与指南**：[`data/tableau_exports/`](data/tableau_exports/) 与 [`reports/TABLEAU_DASHBOARD_GUIDE.md`](reports/TABLEAU_DASHBOARD_GUIDE.md)
- **独立链上对账与审计报告**：[`reports/evidence/gmx_provenance_and_reconciliation.json`](reports/evidence/gmx_provenance_and_reconciliation.json) 与 [`AUDIT_FINAL_REPORT.md`](AUDIT_FINAL_REPORT.md)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python src/ingest/fetch_gmx_data.py
MPLBACKEND=Agg python run_all.py
pytest -v tests/
```
