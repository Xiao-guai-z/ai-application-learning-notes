---
name: soil-spatiotemporal-trends
description: "Analyze monotonic change in aligned multi-year soil rasters, including soil pH, with pixel-level Theil-Sen slopes, Mann-Kendall tests, spatial maps, and a reproducible report. Use for annual gridded data; do not use for sparse point tables, causal attribution, interpolation, or forecasting."
---

# 土壤属性时空趋势诊断

把一个属性、一个土层、一组逐年且空间对齐的栅格，转换成可追溯的时空趋势证据。数值计算由脚本完成；Agent 负责确认数据语义、运行流程、检查产物和解释结果。

## 适用边界

- 适用于同一地理网格上的多年连续型土壤属性栅格，例如逐年 0–20 cm 土壤 pH。不同属性或土层不得混入同一堆栈。
- 当前版本不把离散采样点、表格、矢量或需要重投影的图层自动拼接。先由用户或上游工具生成对齐栅格；不要静默重采样。
- 分析揭示的是栅格的单调趋势和空间分异。没有设计协变量、对照或因果模型时，不把趋势归因于施肥、气候或管理措施。
- 对已发表的插值或预测栅格做复算，评估的是发布产品中的趋势，不能当作原始观测的独立验证，也不能据此评价插值模型精度。

## 先固定分析语义

从用户输入或数据文档确认四项：目标属性及单位、土层与采样深度、年份范围、文件命名。单位未知时保留“原始单位”，不要推定是 pH、百分比或 mg/kg。时间序列少于 5 年时停止推断性结论，仅可描述；脚本会发出 `short_series` 警告。

目录中的文件需是 TIFF，文件名包含四位年份，例如 `PH_UTM_Zone52_2009.tif`。所有文件必须有相同行数、列数、网格方向和像元大小。NoData 优先读取 TIFF 标签；常见的 `-3.4e38`、`NaN`、无穷值和 `|值| > 1e30` 哨兵值会被排除，原始文件不变。

## 运行

以下命令中的脚本路径相对于本技能目录。选择一个新的输出目录，不覆盖已有分析。

```bash
python scripts/soil_trends.py \
  --input /path/to/annual_rasters \
  --pattern "PH_*.tif" \
  --property "soil pH" --unit "pH units" \
  --alpha 0.01 \
  --output /path/to/analysis
```

可选参数：`--start-year`、`--end-year` 限定时段；`--pixel-area-km2` 为缺少可用投影标签的数据提供已知像元面积；`--provenance FILE.json` 把数据来源、文献和许可见性带入结果。只有来源确实如此时才提供这些信息。

脚本先核对文件和网格，再计算每年有效覆盖与全时段共同有效像元的稳健趋势。`results.json` 是解释时的数值依据，`annual_summary.csv` 和 `trend_classes.csv` 是表格产物，`pixel_maps.npz` 保存逐像元结果供绘图。直接读取 `results.json` 的 `warnings`；出现 `no_area` 时仍可报告像元比例，但不能报告面积。

生成图表与报告草稿：

```bash
python scripts/render_report.py \
  --analysis-dir /path/to/analysis \
  --figure-dir /path/to/analysis/figures \
  --report /path/to/analysis/report.md
```

打开四张 PNG 检查标题、图例、色标、裁切和可读性。把报告视为基于数字的草稿：先用 `results.json` 核对结论中的每个数，再结合研究区、观测设计和数据许可写出解释。

## 解释规则

- 分开报告三种口径：每年的有效区均值、共同有效像元的年度均值、逐像元趋势。覆盖范围变化时，前两种均值尤其不能混用。
- 同时报告趋势方向、斜率、显著性和面积占比。全研究期变化很小，与局部显著减少和显著增加并存并不矛盾；不能用全局均值代替空间分异，也不能用显著像元占比代替净变化量。
- 斜率单位是“属性单位/年”。`alpha=0.05` 对应双侧约 95% 置信水平，`alpha=0.01` 对应约 99%；不要写成“有 99% 的概率存在趋势”。
- 显著性不等于效应量很大。报告斜率范围和中位数，让读者判断变化的实际幅度。逐像元检验也未校正空间相关性，显著性占比应作为诊断证据。
- 明确数据边界：空间覆盖、缺失像元、时间间隔、栅格是观测还是模型输出、插值或预测误差是否已传播。不能把未覆盖区域默认为稳定。
- 方法公式、检验假设与可复现文献案例见 [references/methods.md](references/methods.md)。

## 交付前检查

确认 `results.json` 的年份数与输入一致，共同有效像元数大于零，三种趋势类别的计数之和等于共同有效像元数。报告中的来源、许可和文献链接应指向真实材料；没有 DOI、许可证或数据来源时直接说明未知。只发布有权共享的图层和派生图。
