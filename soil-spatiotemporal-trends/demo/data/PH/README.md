# 演示数据：依安县逐年土壤 pH

本目录的 12 个 GeoTIFF 从 Li 等发布的 Zenodo 记录 [10.5281/zenodo.13978751](https://doi.org/10.5281/zenodo.13978751) 的 `dataset.rar` 中原样提取。原始压缩包 3,506,724 字节，MD5 为 `9cb8345071e0e61d7ccf0fcd4d3854b4`，与 Zenodo 元数据一致。

- 时空范围：依安县，2009–2020 年，逐年；原始数据的取样深度为 0–20 cm。
- 属性：土壤 pH；栅格为原作者用时空克里金重建的年度曲面，分辨率为 500 m，坐标系 EPSG:32652。
- 许可：[Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/)。原数据作者为 Shuzhen Li；引用时请同时引用数据 DOI 与论文 DOI `10.1002/gdj3.70012`。
- 修改说明：演示仅选取 pH 文件并重新计算统计量、绘图；TIFF 数值与标签未修改。`results.json` 保存每个输入文件的 SHA-256。

这些栅格经过插值，不是原始点观测，也不包含插值不确定性的完整传播。演示中的显著性描述的是发布栅格中的趋势信号。
