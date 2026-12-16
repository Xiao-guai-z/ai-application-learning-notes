# 土时 · 土壤属性时空趋势诊断 Skill

一个可安装、可调用、可复现的 Codex Skill。它读取空间对齐的逐年土壤属性 GeoTIFF，逐像元计算 **Theil–Sen 斜率**与**双侧 Mann–Kendall 检验**，输出年度统计、空间分布图、斜率图、显著性分类图和中文报告。

**公开演示：** [土时 · 土壤 pH 时空演变诊断](https://xiao-guai-z.github.io/ai-application-learning-notes/soil-spatiotemporal-trends/docs/) · **论文：** [Li et al. (2025), Geoscience Data Journal, e70012](https://doi.org/10.1002/gdj3.70012) · **数据：** [Zenodo 13978751](https://doi.org/10.5281/zenodo.13978751)

## 真实演示

演示使用论文公开的依安县 2009–2020 年逐年 500 m 土壤 pH 栅格（CC BY 4.0，未修改原值）。Skill 于 2026-12-16 实际运行，完整过程见 [demo/invocation.md](demo/invocation.md)，报告见 [demo/outputs/report.md](demo/outputs/report.md)。

| 指标 | 论文报告 | Skill 复算 |
|---|---:|---:|
| 2009 年区域均值 | 7.205 | 7.204693 |
| 2020 年区域均值 | 7.203 | 7.202839 |
| 显著下降面积 | 1,803.75 km² | 1,803.75 km²（7,215 个像元） |
| 显著上升面积 | 1,633.50 km² | 1,633.50 km²（6,534 个像元） |
| 显著下降占比 | 49.02% | 49.06% |
| 显著上升占比 | 44.39% | 44.43% |

面积为单像元 0.25 km² 的整数倍，两个方向的面积均精确复现。占比差异约 0.04 个百分点：本流程使用栅格共同有效像元 14,705 为分母，论文正文的占比数字与论文自身列出的面积略有出入，原数均保留供核查。

**主要结论：** 区域年均 pH 只下降 0.001854 单位（相对 0.0257%），但逐像元结果中 49.06% 显著下降、44.43% 显著上升，方向相反的趋势在空间上并存。年均值几乎稳定，掩盖了局部方向与速率的分异；统计显著也不等于变化幅度很大。

**边界：** 输入是论文作者通过时空克里金重建的模型曲面。本演示只重新分析发布栅格的趋势，没有重做插值、传播插值误差或识别因果驱动。论文报告的 pH 交叉验证 MAE 为 0.65、RMSE 为 0.76–0.77，解释微小趋势时必须披露模型不确定性。

![区域均值轨迹](docs/assets/figures/annual_trajectory.png)

## 安装与调用

要求 Python 3.10+。安装依赖并将技能目录复制到 Codex 个人技能目录：

```powershell
git clone https://github.com/Xiao-guai-z/ai-application-learning-notes.git
Set-Location ai-application-learning-notes
python -m pip install -r .\soil-spatiotemporal-trends\requirements.txt
New-Item -ItemType Directory -Force "$HOME\.codex\skills" | Out-Null
Copy-Item -Recurse -Force .\soil-spatiotemporal-trends\skills\soil-spatiotemporal-trends "$HOME\.codex\skills\"
Set-Location soil-spatiotemporal-trends
```

开启新会话后显式调用：

```text
使用 $soil-spatiotemporal-trends 分析我的逐年土壤 pH 栅格。先核验文件、单位、网格和缺失，再输出趋势图与报告。
```

技能会先确认属性、单位、土层、年份与文件命名，再运行脚本。输入须为同网格逐年 TIFF，文件名含四位年份；离散点表、自动重投影、插值、归因和预测不在当前范围。

## 直接复现演示

Windows PowerShell：

```powershell
$skill = ".\skills\soil-spatiotemporal-trends"
python "$skill\scripts\soil_trends.py" `
  --input demo\data\PH --pattern "PH_*.tif" `
  --property "soil pH" --unit "pH units" --alpha 0.01 `
  --provenance demo\data\provenance.json --output demo\outputs
python "$skill\scripts\render_report.py" --analysis-dir demo\outputs
```

运行约数秒。`demo/outputs/results.json` 保存输入 SHA-256、年度统计、斜率分布、分类面积、警告和许可来源；`annual_summary.csv`、`trend_classes.csv` 与 `pixel_maps.npz` 供后续核查。渲染器生成四张 PNG 和 `report.md`。

## 仓库结构

```text
ai-application-learning-notes/soil-spatiotemporal-trends/
├── skills/soil-spatiotemporal-trends/   # 可安装 Skill
│   ├── SKILL.md                         # 触发边界、步骤、解释规则
│   ├── agents/openai.yaml               # Codex 界面与默认调用语
│   ├── scripts/soil_trends.py           # 检查、统计、表格与像元结果
│   ├── scripts/render_report.py         # 四张图与中文报告草稿
│   └── references/methods.md            # 公式、假设、文献证据与限制
├── demo/data/PH/                        # 12 个原始 pH TIFF 与来源说明
├── demo/data/literature/                # CC BY 4.0 开放获取论文 PDF
├── demo/data/provenance.json            # 数据、论文、基准元数据
├── demo/outputs/                        # 实际运行结果、报告、原 stdout
├── demo/invocation.md                   # 真实调用记录与解释
├── docs/                                # GitHub Pages 提交站点
├── tests/test_core.py                   # 统计核心行为检查
└── requirements.txt
```

## 方法

对每个全时段共同有效的像元，计算所有年份对的 Theil–Sen 斜率中位数。Mann–Kendall 统计量为 `S = Σ sign(x_j − x_i)`，使用结值方差修正和连续性校正得到 `Z` 与双侧 p 值。默认 `alpha=0.01`；当斜率方向为负且 p 小于 alpha 时归为显著下降，正且显著归为显著上升。论文明确采用 `Z < −2.58` 与 `Z > 2.58`；在本数据上两种表述得到完全相同的分类。

流程同时输出逐年有效覆盖、年度有效区均值、全期共同有效像元均值与逐像元结果。逐像元显著性未校正多重比较和空间自相关，应该用于定位值得关注的空间格局。详见 [方法说明](skills/soil-spatiotemporal-trends/references/methods.md)。

## 验证

```powershell
python -m unittest discover -s tests -v
python -m py_compile skills\soil-spatiotemporal-trends\scripts\soil_trends.py skills\soil-spatiotemporal-trends\scripts\render_report.py
```

在安装 PyYAML 的环境中，可使用 Codex `skill-creator` 的 `quick_validate.py` 检查技能目录。统计行为的独立测试、真实数据复算和图像人工检查共同验证了核心流程。

## 数据、论文与许可

- 论文：Li, S., Wang, J., Lin, X., & Liu, Y. (2025). *A Spatiotemporal Dataset of Soil Properties in Northeast China Based on Soil Sampling and Interpolation From 2009 to 2020*. **Geoscience Data Journal**, 12(3), e70012. [doi:10.1002/gdj3.70012](https://doi.org/10.1002/gdj3.70012)。开放获取，CC BY 4.0。仓库内的 PDF 来自作者机构开放存储库，保持原文未修改。
- 数据：Li, S. (2024). Zenodo record 13978751. [doi:10.5281/zenodo.13978751](https://doi.org/10.5281/zenodo.13978751)。CC BY 4.0。原始 `dataset.rar` 的 MD5 为 `9cb8345071e0e61d7ccf0fcd4d3854b4`，已与平台元数据核对。
- 技能代码与站点：MIT License。原始论文与数据继续适用 CC BY 4.0，署名和许可说明见 [LICENSE](LICENSE)、[demo/data/PH/README.md](demo/data/PH/README.md)。

本项目是独立课程演示，不代表原论文作者的评价或背书。
