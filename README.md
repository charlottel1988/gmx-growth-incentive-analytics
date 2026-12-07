# GMX v2 Growth, Referral Channel, Incentive DiD & Anti-Sybil Analytics

> **Web3 Exchange Growth, Channel & Marketing Risk Analytics Portfolio** | Built on **100% real on-chain GMX v2 data** (Arbitrum & Avalanche Subsquid + real Binance `ARBUSDT` historical prices) — **zero synthetic users, zero simulated markets, zero fabricated labels**.
>
> **Tech Stack**: `SQL (DuckDB)` · `Python` · `Causal Inference (Natural-Experiment DiD + Newey-West HAC)` · `A/B Power Analysis` · `Excel (Formula-Driven Weekly Ops Report)` · `Tableau Public CSV Marts` · `pytest`

[English Summary](#english-summary) · [核心业务发现](#核心业务发现) · [可视化图表](#可视化图表) · [交付物与复现](#交付物与复现)

---

## English Summary

Designed specifically for **Web3 Growth Data Analyst / Channel Operations Analyst / Business Finance & Marketing Risk** roles, this project analyzes real GMX v2 referral operations (`2026-06-01` to `2026-11-30` full census: **374 affiliates**, **2,935 active referred traders**, **113,073 new referral bindings**, **$9.00B referred volume**) and evaluates Arbitrum's **12M ARB STIP / LTIPP** incentive campaigns (`2023-08-01` to `2024-12-31`):

- **Channel & Affiliate Performance**: Top 1% (`4` affiliates) drive **70.31%** of referred volume (Top 10 = **84.5%**); total 6-month channel subsidy reached **$535.9K** (`$245.0K` rebates + `$290.9K` trader discounts, `0.60 bps` blended cost).
- **Acquisition Funnel & Simpson's Paradox**: Blended bind-to-trade conversion appears to be `1.85%` (`2,094 / 112,985`) because `111,364` wallets auto-bound GMX's official protocol discount codes (`0.63%` conversion). Isolating **External Affiliate / KOL channels** reveals **`86.21%`** bind-to-trade conversion, **`63.3%` D7 repeat**, and **`49.1%` D30 retention** (strictly deduplicated to 1 row per unique trader, post-bind volume only, right-censoring calibrated with Wilson 95% CIs).
- **Natural-Experiment DiD (Arbitrum vs. Avalanche) — STIP Incentive ROI**: Using GMX v2 on Avalanche (identical protocol, 0 ARB subsidy) as a natural control group (**parallel-trends pre-test passed**: `p = 0.790` volume, `p = 0.778` fees; post-launch stabilized baseline `2023-08-15` to `2023-11-07`), STIP drove statistically significant **`+116.1%`** incremental volume (`p = 0.0027`, `+$15.93B`, **`$986.2` volume per $1 direct ARB subsidy**) and **`+94.7%`** incremental fees (`p = 0.0121`, `+$11.82M` → **`73.2%` Direct Fee ROI** at real avg Binance `ARBUSDT = $1.6156`). Post-STIP lift decayed sharply (`+39.3%`, `p = 0.196` cooldown → organic baseline indistinguishable from zero), quantifying mercenary liquidity decay.
- **Anti-Sybil & Rebate Leakage Audit**: Just **59 deterministic exact self-referral addresses (`trader == affiliate`, 2.01% of traders)** captured **`$133,986` = `25.00%`** of all referral subsidies (`$1.65B` volume). Including 1-to-1 dedicated whale proxies (`35`), captive affiliates (`9`), and burst wash suspects (`7`), **3.75% of traders accounted for `$183,046` (`34.16%`) of total payouts**.
- **Actionable Deliverables**: Data-grounded **A/B Experiment Design** (MDE, power analysis, SRM & guardrails), a **formatted multi-sheet Excel Weekly Ops Report** with live formulas, a **SQL Casebook**, and **5 Tableau Public–ready CSV marts**.

---

## 核心业务发现（100% 真实链上数据）

### 1. 渠道质量与代理分层（[CHANNEL_PERFORMANCE_REPORT.md](reports/CHANNEL_PERFORMANCE_REPORT.md)）
- 6 个月全量普查（`2026-06` 至 `2026-11`）：活跃代理 **`374`** 家、有效代理（≥`$100K`）**`188`** 家（`50.3%`）、推荐成交额 **`$9.00B`**、总渠道成本 **`$535.9K`**（代理返佣 `$245.0K` + 交易者折扣 `$290.9K`，综合 `0.60 bps`）。
- 呈现极端二八效应：**Top 1%（4 家代理）贡献 `70.31%` 成交额**（Top 10 占 `84.5%`，Top 20 占 `92.4%`）。

### 2. 拉新漏斗与生命周期（[FUNNEL_LIFECYCLE_REPORT.md](reports/FUNNEL_LIFECYCLE_REPORT.md)）
- **拆解混合漏斗陷阱**：严格按唯一地址去重（`112,985` 户）并仅统计绑定后成交额（`$6.35B ≤ $9.00B`）后，整体绑定→首单转化率仅 `1.85%`，原因是 GMX 官方自动折扣码（`DIRECT_GMX_DISCOUNT` / `EARNED_TRADER_DISCOUNT`）占了 `111,364` 户（转化 `0.63%`）；剔除后，**外部 KOL/代理渠道的绑定→首单转化率高达 `86.21%`**，校准后的 **D7 复交易率 `63.3%`**、**D30 留存 `49.1%`**。
- **五阶段生命周期分层**（截至 `2026-11-30`）：`14.0%` 的 `MATURE_CORE`（412 户，中位活跃 51 天）贡献 **`68.8%`（`$6.19B`）** 成交额；`20.0%` 的 `DORMANT_AT_RISK`（586 户，历史成交 `$1.14B`）是召回核心池。

### 3. 自然实验 DiD 评估 Arbitrum STIP 激励 ROI（[INCENTIVE_DID_ROI_REPORT.md](reports/INCENTIVE_DID_ROI_REPORT.md)）
- **自然实验设计**：以获得 1,200 万 ARB 激励的 **GMX v2 Arbitrum** 为实验组，以完全相同协议但零激励的 **GMX v2 Avalanche** 为对照组，剔除上线前两周冷启动噪声（基期 `2023-08-15` 至 `2023-11-07`，85 天），使用 Newey-West HAC 稳健标准误检验。
- **事前平行趋势检验通过**：成交额 `p = 0.7899`、协议手续费 `p = 0.7776`。
- **STIP 激励效果与 ROI**（按同期真实 Binance `ARBUSDT` 日均收盘价 `$1.6156` 折算，1,000 万直投激励成本 `$16.16M`）：
  - 因果增量成交额 **`+$15.93B`**（**`+116.1%`, `p = 0.0027`**），每 `$1` 补贴撬动 **`$986.2`** 增量成交额；
  - 因果增量手续费 **`+$11.82M`**（**`+94.7%`, `p = 0.0121`**），**直接手续费 ROI = `73.2%`**（含生态拨款 1,200 万 ARB 口径为 `61.0%`）。
- **雇佣兵流动性衰减**：激励结束后，成交额 DiD 提升迅速回落（冷却期 `+39.3%, p = 0.196` → 停发后回归基准），实证说明纯代币补贴难以长期固化留存。

### 4. 反薅羊毛与返佣漏洞量化（[ANTI_SYBIL_LEAKAGE_REPORT.md](reports/ANTI_SYBIL_LEAKAGE_REPORT.md)）
- **零误伤确凿自推（`trader == affiliate`）**：仅 **`59` 个地址（占交易者 `2.01%`）** 就套取了 **`$133,985.77`**，占全部返佣与折扣支出的 **`25.00%`**（头号自推账号 `Tarantel0815` 单户 6 个月套走 `$66.16K`）。
- 叠加 1 对 1 专属马甲鲸鱼（35 户，`$39.8K`）、受控代理（9 户）与单小时突击刷量嫌疑（7 户），**`3.75%`（110 户）占走了 `34.16%`（`$183.0K`）的补贴支出**。
- 输出 3 条可落地交易所风控策略：合约层拦截 `trader == affiliate`、升级 Partner 返佣要求 `≥5` 独立交易者且单户占比 `≤70%`、周返佣 >`$5K` 实行 T+2 延时审核。

---

## 可视化图表

### 1. 渠道质量与帕累托集中度
![Channel Quality](reports/figures/fig01_channel_quality.png)

### 2. 拉新漏斗、留存与生命周期分层
![Funnel & Lifecycle](reports/figures/fig02_funnel_lifecycle.png)

### 3. 自然实验 DiD 激励 ROI 与雇佣兵流动性衰减
![Incentive DiD & ROI](reports/figures/fig03_incentive_did_roi.png)

### 4. 自推与反薅羊毛补贴流失审计
![Anti-Sybil Leakage](reports/figures/fig04_anti_sybil_leakage.png)

---

## 交付物与复现

```text
├── src/
│   ├── ingest/fetch_gmx_data.py             # Arbitrum + Avalanche Subsquid & Binance 真实数据幂等采集
│   ├── warehouse/build_warehouse.py         # DuckDB ODS → DWD → ADS 分层数仓
│   ├── analysis/
│   │   ├── analyze_channels.py              # 渠道质量、代理分层与帕累托集中度
│   │   ├── analyze_funnel_retention.py      # 拉新漏斗（Wilson 95% CI）与五阶段生命周期
│   │   ├── analyze_incentive_did.py         # Arbitrum vs Avalanche 自然实验 DiD 与 STIP ROI
│   │   └── analyze_anti_sybil.py            # 自推与反薅羊毛补贴流失量化
│   └── reporting/
│       ├── build_excel_weekly_report.py     # 带动态公式的 4-Sheet Excel 运营周报生成器
│       ├── export_tableau_marts.py          # 5 张 Tableau Public 宽表导出
│       └── generate_ab_design.py            # 基于真实基线的 A/B 实验设计（MDE / 功效分析 / 护栏指标）
├── sql/growth_analytics_casebook.sql        # 6 个生产级 SQL 分析案例（窗口函数、漏斗、DiD、反作弊）
├── data/tableau_exports/                    # 5 张可直接上传 Tableau Public 的真实数据宽表 CSV
├── reports/
│   ├── CHANNEL_PERFORMANCE_REPORT.md
│   ├── FUNNEL_LIFECYCLE_REPORT.md
│   ├── INCENTIVE_DID_ROI_REPORT.md
│   ├── ANTI_SYBIL_LEAKAGE_REPORT.md
│   ├── AB_EXPERIMENT_DESIGN.md              # A/B 实验方案（含真实样本量与运行周期测算）
│   ├── TABLEAU_DASHBOARD_GUIDE.md           # Tableau Public 4 视图搭建指南
│   └── weekly_ops_report_2026-11.xlsx       # 真实数据生成的 4-Sheet 格式化 Excel 运营周报
└── tests/test_growth_invariants.py          # 数据完整性、口径对账与防未来泄露单测
```

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1. 拉取真实链上数据
python src/ingest/fetch_gmx_data.py

# 2. 一键重建数仓、复算全部 4 份报告/图表、导出 Tableau 宽表与 A/B 方案
MPLBACKEND=Agg python run_all.py

# 3. 运行数据口径与工程不变式单测
pytest -v tests/
```
