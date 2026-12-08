# DA2 最终业务有效性审计报告 (`AUDIT_FINAL_REPORT.md`)

## 1. 审计基线 Commit 与最终 Commit
- **项目仓库**：`charlottel1988/gmx-growth-incentive-analytics`（本地工作目录 `/Users/charlottelee/Desktop/web3/gmx-growth-incentive-analytics`）
- **审计分支**：`audit/final-business-validity`
- **审计基线 Commit**：`f0b76248982071e86266fb82b0fcf707df2e7d99`（`main` 保持基线不变）
- **审计原则**：针对 Codex 审计清单 P0-1 至 P0-6 及 P1 逐项做统计方法与口径正确性修复，禁止以提升显著性或 ROI 为目的调参，如实保留敏感性区间、负向发现与局限性。

---

## 2. 真实数据来源及独立抽查证据
- **数据源**：GMX v2 官方公开 Subsquid GraphQL (`gmx-synthetics-arbitrum:prod` & `gmx-synthetics-avalanche:prod`) + Binance 公开日线 (`ARBUSDT`, `data-api.binance.vision`)。
- **完整性与去重核验**（[`reports/evidence/gmx_provenance_and_reconciliation.json`](reports/evidence/gmx_provenance_and_reconciliation.json)）：
  - 4 张核心小时/绑定表合计 `358,082` 行，**重复 ID = `0`**。
  - 双链日度协议面板（`2023-08-01` 至 `2026-12-06`）：Arbitrum **`1,224 / 1,224` 天（0 缺失）**、Avalanche **`1,224 / 1,224` 天（0 缺失）**。
  - 原始 Parquet SHA-256 清单与审计时点 Subsquid 索引高度已归档。
- **独立链上对账（Arbitrum One 公开 JSON-RPC `https://arb1.arbitrum.io/rpc`）**：
  - 抽取 3 笔 `traderReferrals.updatedTxnHash`，调用 `eth_getTransactionReceipt` 独立核对区块号与执行状态：**`3 / 3` 精确匹配**。
- **范围声明**：`2026-06`–`2026-11` 推荐数据为 **GMX v2 Arbitrum 推荐接口全量普查**，不等同于 GMX 全平台（含非推荐交易与多链）全量交易。

---

## 3. 发现的问题、影响范围及修复位置

| 审计项 | 发现的问题 | 修复位置与措施 |
| --- | --- | --- |
| **P0-1** | 缺少 GraphQL 原始响应样例、SHA-256 清单与独立链上 RPC 对账 | 新增 `reports/evidence/gmx_provenance_and_reconciliation.json`（含 Arbitrum RPC 3/3 区块号实测对账与 0 缺失/0 重复校验） |
| **P0-2** | 无法核实的推荐码默认落入外部 KOL；未显式区分原生代理统计与当前快照映射统计 | `build_warehouse.py` 对无归属或空推荐码归类为 `UNKNOWN`；报告明确披露 `traderReferrals` 为最新快照（4.8% 成交额对应 0 当前映射用户） |
| **P0-3** | 原先按日期而非绑定时间戳判断先后，未处理同小时桶模糊性，未区分精确日留存与区间复交易率，缺少固定 D7/D30 绑定转化 | `build_warehouse.py` 与 `analyze_funnel_retention.py` 改为 `bind_ts` 时间戳判定，显式标记 `1,217` 户 `AMBIGUOUS_SAME_HOUR` 并给出 Strict (`>bind hr`) vs Inclusive (`>=bind hr`) 敏感性、固定 D7/D30 绑定转化、新/老地址拆分及精确 D7/D30 vs 区间复交易率 |
| **P0-4** | 原先在堆叠面板上直接跑 OLS 未做日期配对，缺少 `7/14/28d` HAC 滞后敏感性、水平值 DiD、Event Study、安慰剂检验与基期敏感性 | 重写 `analyze_incentive_did.py`：构造日度配对差值序列 `Δy_t` 与水平值差值 `ΔY_t`，报告 HAC `7/14/28d` 滞后敏感性、Event Study 月度动态图、`2023-09-25` 事前安慰剂检验、`08-01/08-15/09-01` 基期敏感性及美元增量 95% CI；明确 `N_treat=1, N_ctrl=1` 因果局限 |
| **P0-5** | 原先将增量总手续费/预算直接称为“净 ROI”，未区分 LP 63% 分成与预算估值情景 | `analyze_incentive_did.py` 改为公开预算情景（8M / 10M / 12M ARB × `$1.6156`），严格区分 **总手续费回收率（Gross Fee Recovery）** 与 **协议+质押侧 37% 回收率** |
| **P0-6** | `CLEAN_ORGANIC` 与“零误伤/确凿套取”措辞过强，缺少阈值敏感性 | `build_warehouse.py` 与 `analyze_anti_sybil.py` 将未命中组改名为 `NO_RULE_HIT`，确定性自推改为 `SELF_REFERRAL_SAME_ADDRESS`（说明合约未链上禁止，属政策效率发现），启发式信号改为 `MANUAL_REVIEW_*`，区分风险关联补贴、未确认违规损失（N/A）与潜在政策可追回上限，新增 `$50K/$100K/$500K` 阈值敏感性 |
| **P1** | A/B 方案未严格区分首次交易后随机化 vs 绑定时 ITT 随机化，缺少代理层 Cluster DEFF | 重写 `generate_ab_design.py`：明确标明为**未执行的设计方案**，拆出 Design A（首单后随机化）、Design B（绑定时 ITT）与 Design C（代理聚类随机化 `DEFF`）；同步重生成 Excel 与 Tableau CSV |

---

## 4. 修复前后结果对照

| 指标 | 修复前 (`f0b7624`) | 修复后 (`audit/final-business-validity`) |
| --- | --- | --- |
| 外部 KOL 绑定→首单转化 | `86.21%`（仅按日期，未拆同小时模糊） | Inclusive **`86.21%`** / Strict (`>bind hr`) **`77.46%`**（披露 `1,217` 户同小时模糊） |
| 留存口径（全量转化校准分母） | 仅报告区间复交易 `62.47%` / `53.92%` | **精确 D7 `21.51%`** · 区间 D1–7 **`62.66%`**；**精确 D30 `14.01%`** · 区间 D8–30 **`53.95%`** |
| STIP 成交额与手续费 DiD（`08-15` 基期） | 堆叠面板 `β=+0.7706`, `p=0.0027` | 日度配对差值：成交额 `β=+0.7706` (`HAC 14d p<0.0001`) / 水平 DiD `+$168.6M/day`；手续费 `β=+0.6662` (`p<0.0001`) / 水平 DiD `+$141.0K/day`；安慰剂 `p=0.4203` |
| STIP 成本回收（10M ARB 情景） | 称 “Direct Fee ROI = 73.2%” | **总手续费回收率 `73.2%`** (`95% CI [56.3%, 87.0%]`)；**协议+质押侧 (37%) 回收率 `27.1%`** |
| 风险信号标签与口径 | `CLEAN_ORGANIC` / “确凿自推套取” | `NO_RULE_HIT` / `SELF_REFERRAL_SAME_ADDRESS` (`$133.99K` 关联补贴, 返佣上限 `$77.44K`) / `MANUAL_REVIEW_*`；确认违规损失 = `N/A` |

---

## 5. 真实业务可用范围与不可用范围
- **可用范围**：Web3 交易所增长/渠道分析（帕累托集中度、绑定→转化漏斗与混合渠道陷阱识别）、激励活动准实验复盘（配对 DiD + 雇佣兵流动性衰减）、返佣政策效率审查（同址自推量化与人工复核队列设计）、A/B 功效分析与 Excel/Tableau 交付。
- **不可用范围**：不可将 `N_treat=1, N_ctrl=1` 的双链 DiD 当作严格随机对照因果证据；不可将总手续费回收率等同于协议净 ROI；不可将 `MANUAL_REVIEW_*` 信号直接用于无人工复核的资金扣罚。

---

## 6. 实际测试命令、执行日志及退出码
- **全量重建 + 10 项数据不变式核验**：
  - 执行 `build_warehouse()` → 4 大分析模块 → Tableau 导出 → A/B 设计 → 10 项不变式断言 → Excel 重建。
  - 输出：`DA2 ALL 10 INVARIANT CHECKS PASSED 100%!` / `Excel rebuilt cleanly!`（退出码 `0`）。
- **独立链上 RPC 核验**：`Arbitrum RPC independent block match: 3 / 3`（退出码 `0`）。

---

## 7. 剩余限制与未解决事项
- Subsquid `traderReferrals` 仅保存最新绑定状态（未保留历史改绑事件流），导致 `4.8%` 代理历史成交额无法映射到当前代理下挂用户。
- 缺少逐笔 STIP ARB 链上分发与退款账本，成本按公开预算情景 × 同期真实日均价估算。
- 无 KYC 与真实欺诈标注集，无法计算风控规则的真实 Precision / Recall。

---

## 8. 允许写入简历的真实成果表述
- **中文**：基于 GMX v2 Arbitrum & Avalanche 公开链上数据（3.4 年双链日度面板 + 6 个月推荐接口普查 374 家代理/11.3 万唯一绑定/\$9.00B 推荐成交），搭建 DuckDB 数仓与 10 项校验单测；拆解混合漏斗偏差（外部 KOL 严格绑定后转化 77.5% / 含同小时宽松口径 86.2%，精确 D7 留存 20.6% / 区间复交易 63.3%）；采用日期配对 DiD（HAC 7/14/28d + Event Study + 安慰剂检验）量化 Arbitrum STIP 乘法反事实与水平值增量（10M ARB 预算情景下总手续费回收率 73.2%，假定 37% 协议+质押侧回收率 27.1%）及停发后衰减；识别同址自推关联补贴占总返佣支出 25.0%（\$134K），输出未执行的 A/B 实验设计方案、动态公式 Excel 周报及 5 张 Tableau 宽表。
- **English**: Built a DuckDB growth & incentive analytics warehouse on 100% real GMX v2 on-chain data (Arbitrum vs. Avalanche 3.4-year daily panel + 6-month referral-endpoint census covering 374 affiliates, 113K unique binds, and $9.00B referred volume); decomposed blended funnel bias (External KOL strict post-bind conversion 77.5% / inclusive 86.2%, exact D7 retention 20.6% vs. D1–7 repeat 63.3%), ran date-paired DiD with HAC lag sensitivity & event study on Arbitrum STIP (budget-scenario gross fee recovery 73.2% vs. assumed 37% protocol+staker recovery 27.1% under 10M ARB scenario), quantified same-address self-referral associated subsidy share (25.0% / $134K), and delivered a pre-experiment A/B design proposal, formula-driven Excel weekly report, and Tableau Public CSV marts.
