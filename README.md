# Lab 1 · ESP32 多模态随身设备市场分析与产品规划

AIoT 智能体系统设计课程 实验一 · 陶存心 24S039071 · 设计学（工业设计）

本仓库包含实验的全流程代码、采集数据、仿真结果与最终报告，可完整复现报告中的每一个数字。

## 目录结构

```
src/          6 个脚本，按数据流串联
  crawler.py         四类数据源采集（M5Stack / GitHub / 技术社区 / 元器件 / 行业）
  build_dataset.py   脏数据注入（用于演示清洗过程）
  clean_analysis.py  pandas 清洗 + 分档统计 + BOM 汇总
  abm_model.py       Mesa 3.5 四智能体建模，1000 轮蒙特卡洛
  make_figures.py    图1~图3 生成（价格分布/得分直方+箱线/雷达）
  build_report.py    组装 Word 报告（python-docx）
data/         原始 CSV、清洗后 CSV、analysis.json、页面快照
results/      abm_scores.csv（1000 轮逐轮得分）、abm_results.json
figures/      figure1~3.png
report.pdf    最终实验报告（12 页）
requirements.txt  依赖与运行顺序
```

## 运行方式

```bash
python -m venv venv
venv\Scripts\activate                 # Windows
pip install -r requirements.txt
playwright install chromium           # 仅抓取官方商店接口时需要

python src/crawler.py --source m5stack  --out data/competitors_raw.csv
python src/crawler.py --source github   --out data/reviews_raw.csv
python src/crawler.py --source community --out data/community_raw.csv
python src/clean_analysis.py
python src/abm_model.py --rounds 1000 --consumers 500 --seed 42
python src/make_figures.py
python src/build_report.py
```

## 数据来源与合规说明

采集遵守 robots.txt，串行低频（GitHub 3 s/次、其余 2 s/次），遇 429 自动退避；帖文正文经正则脱敏（手机号、邮箱、身份证、@用户名），不采集任何可识别个人身份的信息。

| 数据源 | 条数 | 方式 |
|---|---|---|
| M5Stack 官方商店商品接口 | 695 | Playwright + 本地 Edge（接口被 Cloudflare 限流，requests 直连 429） |
| GitHub Issues 搜索 API | 175 | requests + REST API |
| 电子发烧友 ESP32 标签页 | 20 | requests（静态 HTML） |
| 立创商城元器件展示价 | 8 类 | 接口 403「非法 ACL-URL」+ JS 混淆 → 展示价人工摘录 |
| 行业报告 | 3 | 公开摘要人工登记 |

未采集：淘宝、拼多多、知乎、小红书、CSDN 搜索接口、Espressif 官网、什么值得买、中关村在线（robots.txt 禁止）；京东（robots 允许但搜索页对自动化客户端返回空壳 HTML，`data-sku` 为 0，登录后 `pt_key` 被回收）；苏宁易购（robots 允许，但 ESP32 类目仅 2 条相关商品且评价数为 0）。因此「用户评分 / 销量」两项在国内公开渠道不可得，报告未虚构，改以「售价 + 上架时间 + 功能密度」和 GitHub Issue 语料作为替代维度。

## 主要结论

- 清洗后 108 款 ESP32 整机，均价 293.8 元、中位数 269.3 元，百元内整机仅占 12%
- 功能覆盖：无线 99.1%、语音 69.4%、显示 63.9%、环境传感 51.9%、图像 26.9% → 四模态齐全的整机稀缺
- 175 条真实反馈痛点排序：接口兼容 38 > 识别精度 24 > 续航 13 > 功能单一 12
- ABM 1000 轮：方案一 71.49、方案二 90.61、方案三 66.54，方案二胜率 100%，其 P5（87.62）高于另两方案的 P95
- 优选方案：ESP32-S3 + 1.28" 圆屏 + 双麦 + OV2640 + SHT30，BOM 55 元，定价 99 元，续航 10 h

## 说明

`src/` 中的 `crawl_jd_login.py`、`check_jd_session.py`、`crawl_suning.py`、`diag_jd_search.py` 为补充数据源的探测脚本，用于验证「评分 / 销量」是否可得，结果见上文合规说明。
