"""
i18n.py
=======
Lightweight internationalisation for the dashboard.

Design: translations are keyed by the ENGLISH source string. `t("Some text")`
returns the Chinese version when the language is set to "zh", otherwise the
English original (also the fallback when a key is missing).

Domain terms are intentionally KEPT IN ENGLISH inside the Chinese strings:
    CPF, CPF LIFE, HDB, SGD, IRAS, Monte Carlo, Die-With-Zero, p10, p90, SWR.
"""
from __future__ import annotations

import streamlit as st

LANGUAGES = {"English": "en", "中文": "zh"}


def get_lang() -> str:
    return st.session_state.get("lang", "en")


def set_lang(code: str) -> None:
    st.session_state["lang"] = code


def t(text: str) -> str:
    """Translate an English source string to the active language."""
    if get_lang() == "en":
        return text
    return _ZH.get(text, text)


def tcat(name: str) -> str:
    """Translate a spending-category name."""
    if get_lang() == "en":
        return name
    return _ZH_CATEGORIES.get(name, name)


# ---------------------------------------------------------------------------
# Chinese translations, keyed by the exact English source string.
# ---------------------------------------------------------------------------
_ZH = {
    # --- Language selector / sidebar chrome ---
    "Language": "语言",
    "Assumptions": "假设参数",
    "Every number here is editable. Nothing is hidden.":
        "这里的每个数字都可以修改，没有任何隐藏假设。",
    "↺ Reset all inputs to defaults": "↺ 将所有输入重置为默认值",
    "Clears every saved input and restores the model defaults. Use this if numbers look stale after an update.":
        "清除所有已保存的输入并恢复模型默认值。如果更新后数字看起来异常，请使用此功能。",
    "⚙️ System parameters": "⚙️ 系统参数",
    "Shared market, policy and simulation assumptions. Set these once — they don't depend on the specific person.":
        "共享的市场、政策与模拟假设。设置一次即可——它们不依赖于具体的人。",
    "👤 Personal parameters": "👤 个人参数",
    "Person- and household-specific numbers. These are what you change to compare people or scenarios.":
        "针对个人与家庭的数值。比较不同的人或情景时，调整这些即可。",
    "Investment & market": "投资与市场",
    "CPF policy rates": "CPF 政策利率",
    "Tax": "税务",
    "Dynamic spending (guardrails)": "动态支出（护栏规则）",
    "Die-With-Zero objective": "Die-With-Zero 目标",
    "Simulation controls": "模拟参数",
    "Household & timeline": "家庭与时间轴",
    "Opening balances & savings": "期初资产与储蓄",
    "HDB property": "HDB（组屋）房产",
    "CPF (salary & savings)": "CPF（薪资与储蓄）",
    "Spending categories (today's SGD/yr)": "支出类别（当前 SGD/年）",

    # --- Sidebar expander headers ---
    "1. Household & timeline": "1. 家庭与时间轴",
    "2. Opening balances & savings": "2. 期初资产与储蓄",
    "3. Investment & market": "3. 投资与市场",
    "4. CPF": "4. CPF（公积金）",
    "5. HDB property": "5. HDB（组屋）房产",
    "6. Tax": "6. 税务",
    "7. Die-With-Zero objective": "7. Die-With-Zero 目标",
    "8. Simulation controls": "8. 模拟参数",
    "9. Spending categories (today's SGD/yr)": "9. 支出类别（当前 SGD/年）",

    # --- Sidebar field labels ---
    "Current age (both spouses)": "当前年龄（夫妻双方）",
    "Household size": "家庭人数",
    "1 person": "1 人",
    "2 people (couple)": "2 人（夫妻）",
    "Per-person costs (living, healthcare, insurance, travel) scale with this; shared costs (housing abroad, the HDB flat) do not.":
        "人均成本（生活、医疗、保险、旅行）随此缩放；共享成本（海外住房、HDB 组屋）不变。",
    "Retirement age": "退休年龄",
    "Plan until age": "规划至年龄",
    "Cash + investments (SGD)": "现金 + 投资（SGD）",
    "CPF total, both spouses (SGD)": "CPF 总额，夫妻双方（SGD）",
    "Annual savings while working (SGD)": "工作期间年储蓄（SGD）",
    "Savings growth /yr": "储蓄增长率 /年",
    "Monte Carlo (random returns)": "Monte Carlo（随机收益）",
    "Expected return /yr": "预期年收益率",
    "Volatility /yr": "波动率 /年",
    "General inflation /yr": "总体通胀率 /年",
    "Inflation volatility": "通胀波动率",
    "Reference SWR": "参考安全提取率 SWR",
    "CPF blended interest /yr": "CPF 综合利率 /年",
    "All CPF inputs are PER PERSON. The model multiplies by household size.":
        "所有 CPF 输入均为每人金额。模型会按家庭人数相乘。",
    "Net CPF contribution /yr, per person (SGD)": "CPF 年净缴款，每人（SGD）",
    "2026: max mandatory CPF is ~S$37,740 per person (37% up to the S$102k annual salary ceiling), less any CPF (OA) used for the mortgage.":
        "2026 年：每人最高强制 CPF 约 S$37,740（37%，以 S$102k 年薪上限为限），扣除用于房贷的 CPF（OA）。",
    "→ combined: {v}/yr": "→ 合计：{v}/年",
    "→ combined: {v}/mo": "→ 合计：{v}/月",
    "Contribution growth /yr": "缴款增长率 /年",
    "CPF LIFE start age": "CPF LIFE 起始年龄",
    "CPF calculation mode": "CPF 计算方式",
    "From salary (auto)": "根据薪资自动计算",
    "Manual": "手动输入",
    "'From salary' computes CPF contributions AND the CPF LIFE payout automatically from each person's salary using official 2026 rules.":
        "「根据薪资」使用官方 2026 年规则，根据每人薪资自动计算 CPF 缴款及 CPF LIFE 领取额。",
    "Monthly salary, per person (SGD)": "每月薪资，每人（SGD）",
    "Gross monthly salary. CPF is charged at 37% up to the S$8,000 monthly Ordinary Wage ceiling (2026).":
        "税前月薪。CPF 按 37% 计缴，以 2026 年每月 S$8,000 普通工资上限为限。",
    "Annual bonus (months of salary)": "年终奖金（月薪月数）",
    "Voluntary CPF top-up /yr, per person (SGD)": "自愿 CPF 补缴 /年，每人（SGD）",
    "Extra voluntary contribution. Total CPF (mandatory + voluntary) is capped at the S$37,740 CPF Annual Limit (2026).":
        "额外自愿缴款。CPF 总额（强制 + 自愿）以 2026 年 S$37,740 的 CPF 年度上限为限。",
    "Pay HDB mortgage from CPF (OA)": "用 CPF（OA）偿还 HDB 房贷",
    "If on, the annual mortgage payment (per person share) is deducted from CPF inflow, since HDB loans are typically serviced via OA.":
        "开启后，年度房贷还款（按人均份额）将从 CPF 流入中扣除，因为 HDB 贷款通常通过 OA 偿还。",
    "→ gross CPF inflow: {v}/yr per person": "→ CPF 毛流入：每人 {v}/年",
    "→ net CPF inflow: {v}/yr per person": "→ CPF 净流入：每人 {v}/年",
    "→ projected RA at 55: {ra} → CPF LIFE {pay}/mo per person":
        "→ 预计 55 岁退休账户：{ra} → CPF LIFE 每人 {pay}/月",
    "→ combined: {c}/yr contribution, {m}/mo payout":
        "→ 合计：缴款 {c}/年，领取 {m}/月",
    "Estimate CPF LIFE payout from Retirement Account": "根据退休账户估算 CPF LIFE 领取额",
    "Uses the official 2026 CPF LIFE Standard-Plan table to convert a person's Retirement Account balance at 55 into a monthly payout.":
        "使用官方 2026 年 CPF LIFE 标准计划表，将某人 55 岁时的退休账户余额换算为每月领取额。",
    "RA at 55, per person": "55 岁时退休账户余额，每人",
    "Custom amount": "自定义金额",
    "RA at 55 (SGD)": "55 岁时退休账户余额（SGD）",
    "→ est. {v}/mo per person": "→ 每人估算 {v}/月",
    "CPF LIFE monthly payout, per person (today's SGD)": "CPF LIFE 每月领取，每人（当前 SGD）",
    "2026 CPF LIFE Standard, per person from 65: BRS ~S$950, FRS ~S$1,780, ERS ~S$3,440. Default assumes ~FRS.":
        "2026 年 CPF LIFE 标准计划，每人 65 岁起：BRS 约 S$950，FRS 约 S$1,780，ERS 约 S$3,440。默认假设约为 FRS。",
    "Basic Retirement Sum (BRS)": "基本退休存款 BRS",
    "Full Retirement Sum (FRS)": "全额退休存款 FRS",
    "Enhanced Retirement Sum (ERS)": "超额退休存款 ERS",
    "Payout escalation /yr": "领取金额年增长率",
    "Inflate payout to start age": "将领取金额按通胀调整至起始年龄",
    "If on, today's payout figure is grown by inflation until the start age.":
        "开启后，当前领取金额将按通胀增长至起始年龄。",
    "Current flat value (SGD)": "当前组屋价值（SGD）",
    "Appreciation /yr": "增值率 /年",
    "Mortgage balance (SGD)": "房贷余额（SGD）",
    "Mortgage rate /yr": "房贷利率 /年",
    "Mortgage years left": "剩余房贷年限",
    "Monthly rent today (SGD)": "当前每月租金（SGD）",
    "Rent inflation /yr": "租金通胀率 /年",
    "Vacancy rate": "空置率",
    "Maintenance (% of rent)": "维护费（占租金 %）",
    "Fixed annual costs (SGD)": "固定年度成本（SGD）",
    "Property tax (% of rent)": "房产税（占租金 %）",
    "Rent only after retirement": "仅退休后出租",
    "Sell HDB?": "出售 HDB？",
    "Sell age": "出售年龄",
    "Selling cost %": "出售成本 %",
    "Effective tax on net rent": "净租金实际税率",
    "Effective tax on other income": "其他收入实际税率",
    "Max acceptable ruin prob": "可接受的最大破产概率",
    "Target ending assets LOW (today's SGD)": "目标期末资产下限（当前 SGD）",
    "Target ending assets HIGH (today's SGD)": "目标期末资产上限（当前 SGD）",
    "Emergency fund held aside (today's SGD)": "预留应急基金（当前 SGD）",
    "Monte Carlo paths": "Monte Carlo 路径数",
    "Random seed": "随机种子",
    "Return/inflation correlation": "收益与通胀相关性",
    "Edit base amount and inflation per category.": "编辑每个类别的基础金额与通胀率。",
    "Edit base amount and inflation per category. Amounts tagged '/person' scale with household size; 'shared' do not.":
        "编辑每个类别的基础金额与通胀率。标记为「/人」的金额随家庭人数缩放；「共享」的则不变。",
    "/person": "/人",
    "shared": "共享",
    "Scaling": "缩放方式",
    "Amount": "金额",
    "Infl %": "通胀 %",

    # --- Health insurance coverage ---
    "Health insurance coverage": "医疗保险方案",
    "A Singapore Integrated Shield Plan only covers you for EMERGENCIES while abroad. Living in CN/TH/JP, an international or regional expat plan is what you can actually use.":
        "新加坡 Integrated Shield Plan 在海外仅覆盖紧急情况。长住中国/泰国/日本时，国际或区域性外派医疗保险才是你真正能用得上的。",
    "Expat coverage tier": "外派医疗保险层级",
    "Regional Asia is the best fit for a CN/TH/JP lifestyle; Worldwide also covers treatment back in Singapore/Japan; Local Thai is cheapest but Thailand-only and age-limited.":
        "「亚洲区域」最适合中国/泰国/日本的生活方式；「全球」还覆盖回新加坡/日本就医；「泰国本地」最便宜但仅限泰国且有年龄限制。",
    "Also keep a cheap SG MediShield Life base (hybrid)": "同时保留便宜的新加坡 MediShield Life 基础（混合）",
    "Retains basic Singapore public-hospital coverage (MediSave-payable) so you're covered if you return to Singapore for treatment.":
        "保留新加坡公立医院基础保障（可用 MediSave 支付），以便回新加坡就医时仍有覆盖。",
    "Regional Asia (CN/TH/JP portable)": "亚洲区域（中国/泰国/日本 可携带）",
    "Local Thai (Thailand-only)": "泰国本地（仅限泰国）",
    "Worldwide (incl. Singapore)": "全球（含新加坡）",

    # --- Sidebar totals ---
    "Totals (today's SGD/yr)": "合计（当前 SGD/年）",
    "While working:": "工作期间：",
    "When retired:": "退休后：",

    # --- Sidebar footer ---
    "Model is illustrative, not financial advice. Validate CPF LIFE, IRAS rental tax and HDB rules against official sources.":
        "本模型仅供参考，不构成财务建议。请以官方来源核实 CPF LIFE、IRAS 租金税和 HDB 相关规定。",

    # --- Title / caption ---
    "Singapore Retirement Cash-Flow Model — *Die With Zero*":
        "新加坡退休现金流模型 — *Die With Zero*",
    "Goal: maximise lifetime spending & experiences while keeping the probability of running out of money below the chosen tolerance. Not maximising inheritance.":
        "目标：在将资金耗尽概率控制在设定容忍度以下的前提下，最大化一生的支出与体验，而非最大化遗产。",
    "Running Monte Carlo simulation...": "正在运行 Monte Carlo 模拟……",

    # --- Tab names ---
    " Executive summary": " 执行摘要",
    " Assumptions": " 假设参数",
    " Year-by-year": " 逐年明细",
    " Charts": " 图表",
    " Sensitivity & scenarios": " 敏感性与情景",
    " Retirement readiness": " 退休可行性",
    " Die-With-Zero": " Die-With-Zero",

    # --- Executive summary ---
    "Retirement age (tested)": "退休年龄（测试）",
    "Probability of success": "成功概率",
    "Share of Monte Carlo paths where the investment portfolio never hits zero before the plan horizon.":
        "在规划期内投资组合始终未耗尽的 Monte Carlo 路径占比。",
    "Median ending assets": "期末资产中位数",
    "Unlucky (p10) ending": "不利情形（p10）期末资产",
    "What this model does": "本模型的功能",
    "Key assumptions (all editable in the sidebar)": "关键假设（均可在侧边栏修改）",
    "Market & CPF": "市场与 CPF",
    "HDB & objective": "HDB 与目标",
    "Assumption": "假设",
    "Value": "数值",
    "Expected return": "预期收益率",
    "Volatility": "波动率",
    "Inflation": "通胀率",
    "Inflation vol": "通胀波动率",
    "CPF interest": "CPF 利率",
    "CPF LIFE start": "CPF LIFE 起始",
    "CPF LIFE monthly (today)": "CPF LIFE 月领取（当前）",
    "Flat value": "组屋价值",
    "Appreciation": "增值率",
    "Mortgage": "房贷",
    "Mortgage rate": "房贷利率",
    "Monthly rent (today)": "月租金（当前）",
    "Vacancy": "空置率",
    "Max ruin prob": "最大破产概率",
    "Target ending band": "目标期末区间",
    "Yes @ {age}": "是 @ {age}",
    "No": "否",
    "Spending categories (today's SGD/yr, each grows at its own inflation)":
        "支出类别（当前 SGD/年，各自按其通胀率增长）",
    "Category": "类别",
    "Annual (today)": "年度（当前）",
    "Applies": "适用阶段",
    "Retired only": "仅退休",
    "Working only": "仅工作",
    "All years": "所有年份",
    "Total spend while WORKING": "工作期间总支出",
    "Total spend when RETIRED": "退休后总支出",
    "Shared (all-years) spend": "共享（所有年份）支出",
    "Sum of all-years + working-only categories (today's SGD/yr).":
        "所有年份 + 仅工作类别之和（当前 SGD/年）。",
    "Sum of all-years + retired-only categories, at the go-go base (today's SGD/yr).":
        "所有年份 + 仅退休类别之和，按活跃期基准（当前 SGD/年）。",
    "Categories that apply in every year (today's SGD/yr).":
        "每年都适用的类别（当前 SGD/年）。",
    "Totals are base amounts in today's dollars before inflation and before life-phase (go-go/slow-go/no-go) multipliers. Actual yearly spend is shown in the Year-by-year and Charts tabs.":
        "合计为当前币值的基础金额，未计入通胀及人生阶段（活跃期/放缓期/静养期）系数。实际每年支出见「逐年明细」与「图表」标签。",

    # --- Year-by-year ---
    "Year-by-year ledger (representative median-assumption path)":
        "逐年现金流明细（代表性中位假设路径）",
    "Show spending & assets in today's dollars": "以当前币值显示支出与资产",
    "Money columns shown in **{unit}**.": "金额列以 **{unit}** 显示。",
    "today's SGD": "当前 SGD",
    "nominal SGD": "名义 SGD",
    "today's $": "当前币值",
    "Download full ledger (CSV)": "下载完整明细（CSV）",

    # --- Charts ---
    "Monte Carlo fan charts & representative path": "Monte Carlo 扇形图与代表性路径",
    "Investment balance (today's $)": "投资余额（当前币值）",
    "Net worth (today's $)": "净资产（当前币值）",
    "CPF balance (nominal)": "CPF 余额（名义）",
    "Age": "年龄",
    "% of portfolio": "占投资组合 %",
    "SGD / yr": "SGD / 年",
    "Portfolio withdrawal rate": "投资组合提取率",
    "Reference SWR": "参考安全提取率 SWR",
    "Annual spending by category (nominal SGD)": "按类别的年度支出（名义 SGD）",
    "Annual income sources & withdrawals (nominal)": "年度收入来源与提取（名义）",
    "Employment savings": "工作储蓄",
    "CPF LIFE": "CPF LIFE",
    "Net rental": "净租金",
    "HDB sale": "HDB 出售",
    "Portfolio withdrawal": "投资组合提取",
    "10-90th pct": "10–90 百分位",
    "25-75th pct": "25–75 百分位",
    "Median": "中位数",

    # --- Dynamic spending / guardrails ---
    "6b. Dynamic spending (guardrails)": "6b. 动态支出（护栏规则）",
    "Enable dynamic spending guardrails": "启用动态支出护栏",
    "Models a realistic retiree who trims flexible spending in bad markets and restores it when markets recover — instead of rigidly spending the same amount every year.":
        "模拟真实退休者：在市场不佳时削减弹性支出，市场恢复后再恢复支出——而非每年僵化地花费相同金额。",
    "Adjusted in bad markets (flexible): ": "市场不佳时调整（弹性）：",
    "Never cut (essential): ": "从不削减（必需）：",
    "Cut spending when withdrawal rate exceeds": "当提取率超过此值时削减支出",
    "Restore spending when withdrawal rate below": "当提取率低于此值时恢复支出",
    "Cut size per trigger": "每次触发的削减幅度",
    "Floor: min flexible spending": "下限：最低弹性支出",
    "Floor {p}% means flexible spending is never cut below that share of your planned amount.":
        "下限 {p}% 表示弹性支出永远不会低于计划金额的该比例。",
    "Dynamic spending (guardrails)": "动态支出（护栏规则）",
    "Dynamic spending: flexible-budget level over time": "动态支出：弹性预算水平随时间变化",
    "Flexible spend vs. plan (%)": "弹性支出占计划 %",
    "Flexible spend level": "弹性支出水平",
    "dynamic_explain": (
        "当市场下跌、提取率升至 **{up}%** 以上时，模型会**将弹性支出削减 {cut}%**"
        "（在承压期间逐年持续削减，直至计划的 **{floor}%** 下限）。当市场恢复、"
        "提取率降至 **{lo}%** 以下时，弹性支出会恢复至计划的 100%（不会超过）。\n\n"
        "- **不佳年份削减（弹性）：** {flex}\n"
        "- **从不削减（必需）：** {essential}\n\n"
        "下图显示代表性路径上的弹性预算水平（100% = 完整计划）。"
    ),

    # --- Sensitivity ---
    "Market scenarios": "市场情景",
    "Running scenarios...": "正在运行情景分析……",
    "Stress tests & sensitivity": "压力测试与敏感性",
    "Running stress tests...": "正在运行压力测试……",
    "HDB strategy: keep vs. sell": "HDB 策略：保留 vs. 出售",
    "Comparing HDB scenarios...": "正在比较 HDB 情景……",
    "Selling the HDB converts an appreciating, income-producing asset into liquid capital. It raises spendable liquidity but usually lowers total net worth (you lose rent + future appreciation) and, for this couple who live abroad cheaply, is rarely needed for sustainability.":
        "出售 HDB 会将一项增值且产生收入的资产转为流动资金。它提升了可支配流动性，但通常会降低总净资产（失去租金及未来增值）；对于长期在海外低成本生活的这对夫妻而言，通常并非维持可持续性所必需。",

    # --- Readiness ---
    "Retirement readiness by age": "按年龄的退休可行性",
    "Sweeping retirement ages 36–50...": "正在扫描退休年龄 36–50……",

    # --- Die With Zero ---
    "Die-With-Zero optimisation": "Die-With-Zero 优化",
    "Finds how much you can spend on flexible categories (travel, housing abroad, daily living, discretionary) while respecting your ruin tolerance and end-of-life cushion.":
        "在满足破产容忍度与临终缓冲的前提下，计算你在弹性类别（旅行、海外住房、日常生活、可自由支配支出）上能花多少。",
    "Optimising spending...": "正在优化支出……",
    "Recommended flexible-spend scale": "推荐弹性支出比例",
    "Multiplier applied to your flexible spending categories vs. the sidebar baseline.":
        "相对侧边栏基准，应用于弹性支出类别的乘数。",
    "Success at recommended plan": "推荐方案的成功概率",
    "Median ending (safe plan)": "期末中位数（稳健方案）",
    "Recommended annual spending (today's SGD)": "推荐年度支出（当前 SGD）",
    "Metric": "指标",
    "Annual spend BEFORE CPF LIFE": "CPF LIFE 之前的年支出",
    "Annual spend AFTER CPF LIFE": "CPF LIFE 之后的年支出",
    "Max travel budget": "最大旅行预算",
    "Max discretionary spend": "最大可自由支配支出",
    "Unlucky (p10) ending assets": "不利情形（p10）期末资产",
    "Lucky (p90) ending assets": "有利情形（p90）期末资产",
    "Amount ": "金额 ",
    "Safety-first vs. aggressive (true Die-With-Zero) trade-off":
        "稳健优先 vs. 激进（真正 Die-With-Zero）的权衡",
    "Plan": "方案",
    "Safety-first (p10 cushion protected)": "稳健优先（保护 p10 缓冲）",
    "Aggressive (median → target band)": "激进（中位数 → 目标区间）",
    "Flexible-spend scale": "弹性支出比例",
    "Spend before CPF LIFE (today's $)": "CPF LIFE 之前支出（当前币值）",
    "Success prob": "成功概率",
    "Median ending (today's $)": "期末中位数（当前币值）",
    "Best withdrawal strategy by age": "按年龄的最佳提取策略",

    # --- Long narrative blocks (whole-string keys) ---
    "exec_what_model_does": """
- **区分**流动投资、CPF（在 CPF LIFE 前锁定）以及 HDB 组屋。
- **逐年模拟**：从当前年龄到规划终点，完整的现金流账本——收益、储蓄、提取、
  CPF 利息与领取、租金收入、税费，以及各自按其通胀率增长的分类支出。
- 采用对数正态收益的 **Monte Carlo**，从而捕捉**收益顺序风险**
  （退休初期的糟糕市场）——这是提前退休者面临的最大威胁。
- **Die-With-Zero** 标签寻找的是*你能安全花掉的最大金额*，而非能囤积多少。
    """,
    "exec_key_finding": "**需牢记的关键结论：** 由于你可能在 40 多岁退休并规划至 100 岁，"
        "资金需支撑约 55 年以上。在如此长的期限内，一个 5% 破产风险的稳健方案在*典型/顺利*"
        "市场中仍会留下大量缓冲——不承担更多风险就无法精确归零。Die-With-Zero 标签同时"
        "展示稳健方案与激进方案。",
    "dwz_strategy_md": """
- **工作期（至 {r_age} 岁）：** 依靠工作收入生活；持续储蓄；**不要**动用投资。
  CPF 自动累积且被锁定。
- **提前退休（{r_age}–{payout_age} 岁）：** 这是提取最高的阶段——CPF LIFE 尚未开始。
  以**投资组合 + 净租金**支付生活与大量旅行开支。在此阶段前置安排体验（「活跃期」），
  但需在退休最初几年保持提取纪律，以抵御收益顺序风险。
- **CPF LIFE 起（{payout_age} 岁起）：** 终身收入下限开始生效
  （当前约 {monthly}/月）加上租金——二者合计覆盖（此时已降低的「放缓期」）支出的
  很大一部分，因此投资组合提取下降。
- **晚年（80 岁以上）：** 旅行自然减少；医疗上升。有意识地将剩余资产提取至目标缓冲水平，
  而非刻意保全。
    """,
    "dwz_guardrail": "推荐策略：采用**护栏（guardrail）**方法——按推荐水平支出，但若退休最初约 10 年内"
        "投资组合明显落后于中位路径，则在一两年内将弹性/旅行支出削减 10–15%。"
        "这一动态规则比任何单一固定提取率都更有价值。",

    # --- Verdict messages (template keys) ---
    "verdict_ok": "在退休年龄 {r_age}，该方案满足你的破产容忍度"
        "（成功率 {succ:.1f}% ≥ {target:.0f}%）。",
    "verdict_fail": "在退休年龄 {r_age}，该方案**未**满足你的破产容忍度"
        "（成功率 {succ:.1f}% < {target:.0f}%）。请推迟退休、削减支出，"
        "或查看 Die-With-Zero 标签以获取可持续方案。",
    "earliest_ok": "**在当前支出水平下，最早可持续退休年龄：{age}**"
        "（首个达到你 {target:.0f}% 成功目标的年龄）。",
    "earliest_none": "在当前支出水平下，测试的退休年龄（36–50）均未达到你的成功目标。"
        "请削减支出（见 Die-With-Zero 标签）或提高储蓄/收益。"
        "注：「所需投资」显示的是你进入每个年龄时持有的投资组合中位数。",
}

_ZH_CATEGORIES = {
    "Daily living (food, local transport, utilities)": "日常生活（餐饮、本地交通、水电）",
    "Housing abroad (rent/lodging in CN/TH/JP)": "海外住房（中国/泰国/日本 租金/住宿）",
    "Healthcare (out-of-pocket, routine)": "医疗（自付，日常）",
    "Health insurance — Regional Asia (CN/TH/JP portable)": "医疗保险 — 亚洲区域（中国/泰国/日本 可携带）",
    "Health insurance — Local Thai (Thailand-only)": "医疗保险 — 泰国本地（仅限泰国）",
    "Health insurance — Worldwide (incl. Singapore)": "医疗保险 — 全球（含新加坡）",
    "Health insurance — SG MediShield Life base": "医疗保险 — 新加坡 MediShield Life 基础",
    "International travel (base: CN/TH flights & trips)": "国际旅行（基础：中国/泰国 机票与行程）",
    "Japan / developed-country stay (2 months)": "日本/发达国家停留（2 个月）",
    "Electronics replacement (amortised)": "电子产品更换（摊销）",
    "Major purchases / lumpy (amortised)": "大额购置/一次性（摊销）",
    "Emergency buffer (amortised annual)": "应急缓冲（年度摊销）",
    "Pre-retirement lifestyle top-up (SG cost of living)": "退休前生活方式补充（新加坡生活成本）",
}
