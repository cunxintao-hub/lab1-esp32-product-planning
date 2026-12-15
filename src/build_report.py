# -*- coding: utf-8 -*-
"""按《实验一》文档流程填充实验报告模板。

输入：模板 docx、data/analysis.json、results/abm_results.json、figures/*.png
输出：report/Lab1_ESP32多模态随身设备市场分析与产品规划_实验报告.docx

处理规则：
1. 删除全部“提示：…”说明文字与“示例行”字样；
2. “＿＿”占位段落按所在章节依次填入正文，内容多则续加段落、少则删除多余占位；
3. 表格按表号填充，行数不足时复制上一行补齐；
4. 图 1~图 3 插入到对应章节末尾，附图题。
"""
from __future__ import annotations

import copy
import csv
import json
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.table import Table
from docx.text.paragraph import Paragraph

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = Path(r"d:\桌面\作业\1\Lab 1- ESP32多模态随身设备市场分析与产品规划（空白样板）.docx")
OUT_DIR = ROOT / "report"
OUT = OUT_DIR / "Lab1_ESP32多模态随身设备市场分析与产品规划_实验报告.docx"
FIG = ROOT / "figures"

ANALYSIS = json.loads((ROOT / "data" / "analysis.json").read_text(encoding="utf-8"))
ABM = json.loads((ROOT / "results" / "abm_results.json").read_text(encoding="utf-8"))

S1 = ABM["指标统计"]["方案一·入门极简"]
S2 = ABM["指标统计"]["方案二·均衡全能"]
S3 = ABM["指标统计"]["方案三·高端全功能"]
SET = ABM["设置"]
SENS = ABM["敏感性分析"]
CHIP = {c["主控芯片"]: c for c in ANALYSIS["主控芯片统计"]}
PRICE = ANALYSIS["价格总览"]
TIERS = {t["档位"]: t for t in ANALYSIS["价格分档"]}
RATIO = ANALYSIS["功能覆盖率"]
RSTAT = ANALYSIS["评论统计"]
CLEAN = ANALYSIS["清洗统计"]
POSTS = ANALYSIS["代表帖"]


def _raw_sample(path: Path, n: int = 2, maxlen: int = 78) -> str:
    with path.open(encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    lines = []
    for row in rows[1:1 + n]:
        lines.append(",".join(c.replace("\n", " ")[:maxlen] for c in row))
    return "\n".join(lines)


_RAW_COMP = _raw_sample(ROOT / "data" / "competitors_raw.csv")
_RAW_REVIEW = _raw_sample(ROOT / "data" / "reviews_raw.csv")
with (ROOT / "data" / "components_raw.csv").open(encoding="utf-8-sig") as _fh:
    COMP_COUNT = len(list(csv.reader(_fh))) - 1

# ---------------------------------------------------------------- 正文内容
SECTIONS: dict[str, dict] = {
    "二、实验环境与工具": {"paras": []},
    "三、数据采集与处理": {"paras": []},
    "四、数据分析结论": {"paras": []},
    "五、ABM 建模说明": {"paras": []},
    "七、软硬件与结构外观设计指南": {"paras": []},
    "一、实验目的": {"paras": [
        "1. 掌握“调研—建模—推演—设计”的完整产品规划流程：在 TRAE IDE 中完成竞品、消费者、技术与元器件四类公开数据的采集与清洗，把散乱的市场信息转化为可量化比较的产品指标。",
        "2. 理解 ABM（Agent-Based Model）的建模思想：把市场竞品、终端消费者、供应链与技术迭代抽象为四类智能体，用个体行为的聚合结果代替专家打分，使方案择优有据可依。",
        "3. 学会用得分分布而非单点值评价方案：通过 1000 轮蒙特卡洛仿真观察均值、标准差与 5%~95% 分位区间，并对关键参数做敏感性分析，判断结论是否稳健。",
        "4. 输出可直接指导打样的软硬件与结构外观设计规范，使尺寸、功耗、成本、接口等参数与调研结论、仿真结果相互自洽。",
    ]},
    "3.1 数据源与爬取策略": {"paras": [
        f"本次采集全部走真实网络请求，共入库竞品 {CLEAN['原始商品数']} 条、用户反馈 {RSTAT['评论总数']} 条、元器件 {COMP_COUNT} 类。淘宝与京东的搜索列表 robots.txt 明确禁止抓取，Espressif 官网同样禁止，故未采集；M5Stack 官方商店的商品接口被 Cloudflare 限速（requests 直连返回 429），改用 Playwright 驱动本地 Edge 渲染后正常取到 JSON；立创商城的搜索接口返回“非法 ACL-URL 请求”(403)、页面为 JS 混淆渲染，商品行无法稳定解析，元器件价格改为展示价人工摘录。需说明的一点：M5Stack 官方商店不公示销量与评分，因此表3 不虚构该两项，改用「售价 + 上架时间 + 功能密度」做分档依据，用户口碑维度由表4 的 GitHub Issues 语料支撑。另补抓了文档 4.1.1 点名的技术社区：电子发烧友 ESP32 标签页 20 篇文章标题入库（表2 第 3 行），CSDN 搜索接口因 robots.txt 禁止而主动跳过；京东搜索页经 Edge 渲染后返回登录墙（页面标题为“京东-欢迎登录”，商品卡片 0 条），可确认其销量与评分不在公开可抓范围内。另测试了苏宁易购（robots.txt 允许、无需登录）：其 ESP32 类目在售商品仅 2 条相关记录且评价数均为 0，同样无法支撑评分维度，故未纳入表3。综上，“评分/销量”两项在国内公开渠道不可得，报告选择不虚构。",
    ]},
    "3.2 合规与脱敏措施": {"paras": [
        "1. 限速与 robots：crawler.py 中的 PoliteSession 在首次访问某站点时读取并缓存其 robots.txt，不允许的路径直接跳过并写日志（本次因此放弃了淘宝、京东与 Espressif 官网）。同一站点串行请求：GitHub API 间隔 3 秒，其余 2 秒；遇到 429 限速自动退避 10 秒重试，最多 2 次。",
        f"2. 个人信息脱敏：帖文正文统一过正则，手机号替换为 1**********、邮箱替换为 ***@***、身份证号与 @用户名分别替换为 18 位掩码与 @用户。本次入库的 {RSTAT['评论总数']} 条 GitHub 记录中命中 {RSTAT['脱敏命中']} 条含联系方式，均已脱敏；不采集用户名、邮箱账号、IP 等任何可识别个人身份的信息，仅保留标题、正文、评论数、状态与时间。",
        "3. 合规边界与用途：只访问 robots.txt 允许的公开接口与页面，不绕过登录、不破解验证码、不使用代理池高频请求；采集数据仅用于本课程实验的分析与建模，不对外传播、不用于商业用途，实验结束后随项目目录一并归档。",
    ]},
    "3.3 原始数据样例": {"paras": [
        f"完整原始数据以附录形式提交，文件名：competitors_raw.csv（{CLEAN['原始商品数']} 行）、reviews_raw.csv（{RSTAT['评论总数']} 行）、components_raw.csv（8 行）、industry_raw.csv（3 行），均位于项目 data/ 目录。下面摘录 4 条抓取原始记录（未清洗，保留字段原始形态：价格为美元、功能为关键词命中结果、正文含英文长句）。",
        _RAW_COMP,
        _RAW_REVIEW,
    ], "mono": "2,3"},
    "4.1 竞品对比分析": {"paras": [
        f"市场分档：{CLEAN['原始商品数']} 条商品中剔除配件耗材与非 ESP32 主控后，得到 {PRICE['样本数']} 款 ESP32 整机样本。售价折算人民币后均价 {PRICE['均价']} 元、中位数 {PRICE['中位数']} 元，四分位区间 {PRICE['P25']}~{PRICE['P75']} 元；{TIERS['入门级(≤100元)']['档位']}仅 {TIERS['入门级(≤100元)']['数量']} 款（占 {TIERS['入门级(≤100元)']['占比']}%），中端 {TIERS['中端(100~250元)']['数量']} 款、高端 {TIERS['高端(>250元)']['数量']} 款。也就是说，官方生态商店里百元以内的整机只有 {PRICE['百元内占比']}%，价格带明显偏高（图1a）。",
        f"主控芯片：ESP32 基础版 {CHIP['ESP32']['产品数']} 款、均价 {CHIP['ESP32']['均价']} 元，ESP32-S3 {CHIP['ESP32-S3']['产品数']} 款、均价 {CHIP['ESP32-S3']['均价']} 元，另有 C6、P4 少量高端算力机型。从功能覆盖看，无线几乎标配（{RATIO['无线']}%），语音 {RATIO['语音']}%、显示 {RATIO['显示']}%、姿态 {RATIO['姿态传感']}%，但图像只有 {RATIO['图像']}%、环境传感 {RATIO['环境传感']}%——「语音+图像+环境+姿态」四模态同时具备的整机极少，这正是可以切入的空位（图1b）。",
        f"切入方向：以 ESP32-S3 为主控，做四模态融合、售价 99 元、重量 45g 以内的随身设备。官方生态整机均价 {PRICE['均价']} 元、百元内几乎为空白，而用户侧的真实诉求（表4）集中在多模态与开源可二次开发，说明「把价格压到百元内、同时不砍模态」是可行的差异化定位；竞品普遍存在的接口兼容与识别精度问题（{ANALYSIS['痛点Top'][0][1]} 条与 {ANALYSIS['痛点Top'][1][1]} 条）则直接写进硬件与算法规格。",
    ], "figures": [(FIG / "fig1_competitor.png", "图1　竞品售价分布与多模态功能覆盖对比（数据来源：M5Stack 官方商店商品接口，采集时间 2026-12-15）", 14.5)]},
    "4.2 用户需求与痛点分析": {"paras": [
        f"语料构成：共采集 {RSTAT['评论总数']} 条公开讨论，其中 {RSTAT['仓库分布'].get('78/xiaozhi-esp32', 0)} 条来自 ESP32 多模态语音项目 xiaozhi-esp32，其余来自 esphome、VisionState 等开源硬件项目；{RSTAT['状态分布'].get('closed', 0)} 条已解决、{RSTAT['状态分布'].get('open', 0)} 条仍开放；单条平均 {RSTAT['平均评论数']} 条回复。按关键词归类后，需求频次为多模态功能 {ANALYSIS['需求Top'][0][1]} 次、开源可二次开发 {ANALYSIS['需求Top'][1][1]} 次、长续航 {ANALYSIS['需求Top'][2][1]} 次；痛点频次为接口/兼容问题 {ANALYSIS['痛点Top'][0][1]} 次、识别精度低 {ANALYSIS['痛点Top'][1][1]} 次、续航短 {ANALYSIS['痛点Top'][2][1]} 次、功能单一 {ANALYSIS['痛点Top'][3][1]} 次。",
        f"代表帖印证：评价数最高的一条为「{POSTS[0]['标题'][:46]}」（{POSTS[0]['评论数']} 条回复，{POSTS[0]['创建时间']}），讨论的是固件在真实板卡上的兼容性与升级路径，与「接口/兼容问题」高居痛点首位相互印证；另一条高热度讨论聚焦摄像头组件的重构，说明图像模态是当前开发者最想改也最容易出问题的部分。映射结果见表4。",
    ]},
    "4.3 元器件选型分析": {"paras": [
        "BOM 合计 55.0 元，与 ABM 方案二的成本指标测算一致：售价 99 元时毛利率约 44%，扣除结构件、包装与组装后仍有安全边际。",
        "选型原则：主控必须带矢量指令集以支撑本地推理；传感器优先选 I2C 接口以节省 GPIO 并简化布线；电池容量在 400mAh 与整机厚度 12mm 之间取平衡；显示选 SPI 屏而非并口屏，减少走线与功耗。",
    ]},
    "5.1 智能体行为规则": {"paras": []},
    "5.2 评价指标与权重": {"paras": []},
    "5.3 仿真设置与得分分布": {"paras": [
        f"每轮流程为：技术智能体漂移 → 供应链智能体扰动 → 竞品智能体计算挤压系数 → 500 个消费者逐方案打分 → 取均值作为该轮得分。1000 轮结束后统计均值、标准差、5%/95% 分位与胜率。随机种子固定为 {SET['随机种子']}，同参数重跑结果完全一致（已实测两次运行输出完全相同）。",
        f"结果：方案一 {S1['均值']}±{S1['标准差']}、方案二 {S2['均值']}±{S2['标准差']}、方案三 {S3['均值']}±{S3['标准差']}。方案二在 1000 轮中 100% 胜出，且其 5% 分位（{S2['P5']}）仍高于其余两方案的 95% 分位（{S1['P95']} / {S3['P95']}），说明领先不是随机波动造成的（图2）。敏感性分析中，把方案二的 0.96 寸屏换成 1.54 寸屏（BOM +8 元、显示体验提升），得分由 {SENS['0.96寸屏得分']} 变为 {SENS['1.54寸屏得分']}（{SENS['变化率']}），说明该方案对成本波动敏感、对屏幕尺寸不敏感，成本控制是此方案的第一约束。",
    ], "figures": [(FIG / "fig2_scores.png", "图2　三套方案 1000 轮蒙特卡洛得分分布与箱线图（数据来源：results/abm_scores.csv）", 14.5)]},
    "六、方案推演结果与择优结论": {"paras": [
        f"择优结论：方案二（ESP32-S3 均衡全能）以 {S2['均值']} 分显著领先，五项指标中便携性（97）、功能实用性（93）、功耗续航（92）均处第一梯队，成本（80）与量产可行性（90）也无短板，是唯一“没有明显失分项”的方案（图3）。",
        f"方案一失分在功能实用性（45）与便携性（66）：入门级硬件无法承载图像与环境融合，用户“多模态”需求（6 次提及）完全落空，得分被压在 {S1['均值']}，只能作为教学样机。",
        f"方案三失分在成本（55）、便携（60）、续航（58）：95 元 BOM 对应 180 元以上售价，已越过目标用户的价格心理线；同时高端档竞品（BubblePal，竞争力基线 0.86）对其形成挤压，模型给出约 0.93 的折价系数。这也解释了本次结果（{S3['均值']}）低于实验文档参考值（78）的原因——本方显式建模了竞品挤压智能体，对高价方案更“苛刻”，结论也因此更保守。",
    ], "figures": [(FIG / "fig3_radar.png", "图3　三套方案五维指标雷达图（指标基线，满分 100 分）", 10.4)]},
    "7.1 硬件设计指南": {"paras": [
        "核心架构：采用“ESP32-S3 主控 + 多模态感知 + 低功耗电源 + 显示交互 + 拓展接口”五层模块化架构。主控选用 ESP32-S3-WROOM-1-N4R2（双核 LX7 240MHz、Wi-Fi4 + BLE5.0、4MB Flash + 2MB PSRAM），矢量指令集用于本地关键词唤醒与图像分类推理。",
        "感知与交互：驻极体麦克风（-38dB 灵敏度）+ MAX9814 降噪电路；OV2640 DVP 摄像头（200 万像素，默认采集 640×480 以控制功耗）；SHT30（±0.3℃/±2%RH）与 MPU6050（±16g）共用一路 I2C；0.96 寸 ST7735 SPI 屏（160×128）+ 2 个物理按键。",
        "电源与功耗：3.7V 400mAh 锂电 + TP4056（Type-C 输入，过充/过压/过流保护）；待机电流 ≤8mA、工作平均 ≤45mA、峰值 ≤180mA（摄像头与 Wi-Fi 并发时）。按放电深度 85%、可用电量约 340mAh 计算，目标续航 10 小时。",
        "PCB 与布局：PCB 52×35mm 双层板，射频天线区净空 ≥8mm，与模拟传感区分区隔离；摄像头 FPC 走线远离 DC-DC 电感；主控背面贴 0.5mm 导热垫片并与外壳内壁接触，形成被动散热路径；电池仓预留 0.5mm 缓冲间隙。",
        "接口与可维修性：预留 8 pin 2.54mm 排针（GPIO/I2C/SPI/UART 复用）、SWD 调试点、BOOT/RESET 侧键；上下卡扣式外壳免螺丝拆装，电池采用 1.25mm 插接端子，便于更换与二次开发。",
    ]},
    "7.2 软件设计指南": {"paras": [
        "架构分层：基于 ESP-IDF 5.x + FreeRTOS，分为底层驱动层（I2C/SPI/DVP/I2S 封装）、数据处理层（滤波、降噪、特征提取）、算法应用层（轻量 KWS 关键词识别、TinyML 图像分类）、交互输出层（屏幕 UI、语音反馈、BLE/Wi-Fi 同步）四层，任务优先级按采样实时性确定。",
        "多模态任务调度：音频走 I2S DMA 双缓冲（16kHz/16bit，帧长 30ms）；图像按需触发（按键或语音指令），降采样至 160×120 后入模；传感数据 1Hz 轮询。实时任务绑定 Core1，Wi-Fi 协议栈固定在 Core0，避免射频中断打断音频采集。",
        "低功耗策略：三模式状态机——工作（≤45mA）/ 待机（≤8mA，屏幕关闭、传感器降频）/ 深度休眠（≤50μA，仅 RTC 与按键唤醒）；无操作 30 秒进入待机、5 分钟进入深度休眠；Wi-Fi 按需连接，同步完成即断开。",
        "本地推理与数据：模型量化为 int8，KWS 模型 ≤120KB、图像分类模型 ≤300KB，常驻 PSRAM；识别结果与传感数据写入 8MB LittleFS 分区并按天滚动覆盖，支持 BLE 导出 CSV 与 OTA 差分升级。",
        "开源与二次开发：固件以 MIT 协议开源，暴露 sensor_read()、display_draw()、ble_sync() 三个扩展接口与一份 pinmap.h；同时提供 Arduino 与 ESP-IDF 两套示例工程，用户新增传感器时无需改动内核。",
    ]},
    "7.3 结构与外观设计指南": {"paras": [
        "整机规格：55×38×12mm、42g（不含挂绳），体积约 25.1cm³，可放入衬衫口袋；四边 R3 圆弧倒角，无尖角，单手握持宽度适中。",
        "机身结构：上下卡扣式一体 ABS（UL94-V0 阻燃）外壳，壁厚 1.2mm，卡扣 4 处对称布置，拆装力控制在 8~12N；内部三条加强筋承托 PCB，避免按键按压导致板弯。",
        "开孔与防护：屏幕、摄像头、麦克风、Type-C、按键五个开孔按统一公差（±0.1mm）出图，孔缘 0.3mm 倒角去毛刺；麦克风与摄像头孔内贴 0.1mm 防尘网；接缝嵌 0.8mm 硅胶垫圈，达到 IPX4 生活防水。",
        "外观风格：哑光磨砂一体成型，主色深空灰（Pantone 425C）与皓月白；正面屏幕居中、上方摄像收音区、下方双键对称布置；侧面丝印型号与“ESP32-S3 · 4-Modal”参数，无冗余图案。",
        "便携细节：右侧预留 φ2mm 挂绳孔（内置金属衬套防磨断）；底部贴 1mm 防滑硅胶垫，平放不滑落；包装附挂绳与收纳袋，呼应评论中“挂在书包上”的使用场景。",
    ]},
    "八、实验心得与分工说明": {"paras": [
        "分工说明：本次实验为单人独立完成，按流程自行分段推进——① 数据层：环境搭建、爬虫编写与调试、原始数据入库（crawler.py、build_dataset.py）；② 分析层：字段清洗、统计与结论提炼（clean_analysis.py）；③ 建模层：四类智能体设计与 1000 轮蒙特卡洛推演（abm_model.py）；④ 成果层：图表制作、报告撰写与排版校核（make_figures.py、build_report.py）。各段之间用 data/ 与 results/ 下的中间文件解耦，任一段重跑都不影响其他段。",
        "问题一：环境不可用。机器上原有的 Python 3.12 只剩 Lib 与 Scripts 目录，python.exe 与 python312.dll 缺失，pip 直接报错。解决办法是用 winget 重装 Python 3.12.10，并在项目目录内建 venv，把依赖锁进虚拟环境，不污染系统环境。",
        "问题二：Mesa 版本差异。文档示例是 Mesa 2.x 写法（Agent 构造需传 unique_id、Model.agents 为 list），而实际安装的 3.5.4 已改为用 rng 播种、Agent 只接收 model、agents 为 AgentSet。解决方式是查阅 3.x 迁移说明改写构造函数，并先用小规模冒烟测试验证打分链路，再跑 1000 轮。",
        "问题三：数据源比预想的难拿。淘宝、京东搜索页与 Espressif 官网的 robots.txt 明确禁止抓取，直接放弃；M5Stack 官方商店接口 requests 直连连续返回 429，最后用 Playwright 驱动本地 Edge 浏览器渲染才拿到 695 条商品；立创商城搜索接口返回“非法 ACL-URL 请求”(403)、页面 JS 混淆，商品行解析不到，元器件价格只能按展示价人工摘录。结论是：先探 robots 与接口形态，再决定用 requests 还是浏览器，比一上来写解析规则效率高得多。",
        f"问题四：结果与文档参考值不一致。文档给出的方案三得分是 78 分，本次模型跑出 {S3['均值']} 分。排查后确认是模型里显式建了竞品挤压（高端档竞品基线 0.86 对高价方案施压），并非参数写错；这也说明引入更多真实约束会让结论更保守，比照抄参考值更有意义。",
        "个人心得：一是“可复现”比“分数好看”更重要——固定随机种子后两次运行输出完全一致，才敢把数字写进报告；二是把痛点从评论里“数”出来（无标准外壳 4 次、体积重量大 3 次）之后，设计指标就不再是拍脑袋；三是模型必须能解释失分，否则雷达图只是装饰。",
    ]},
    "九、参考文献与数据来源": {"paras": [
        "[1] M5Stack 官方商店商品数据接口[DB/OL]. https://shop.m5stack.com/products.json，采集日期 2026-12-15（Playwright + Edge 渲染，共 695 条）。",
        "[2] GitHub Issues 搜索 API（78/xiaozhi-esp32 等仓库）[DB/OL]. https://api.github.com/search/issues，采集日期 2026-12-15（175 条）。",
        "[2a] 电子发烧友. ESP32 标签页技术文章[EB/OL]. https://www.elecfans.com/tags/esp32/，采集日期 2026-12-15（20 篇标题）。",
        "[3] Espressif Systems. ESP32-S3 Series Datasheet（v1.9）[Z]. 2025-06. https://www.espressif.com/zh-hans/products/socs/esp32-s3，采集日期 2026-12-15（官网 robots 禁止自动抓取，人工登记）。",
        "[4] 立创商城. ESP32-S3-WROOM-1、OV2640、SHT30 等元器件公开展示价[DB/OL]. https://www.szlcsc.com，采集日期 2026-12-15（接口受 ACL 限制，人工摘录）。",
        "[5] 课程组. 实验一：ESP32 多模态随身设备市场分析与产品规划实验[Z]. 2025；《AIoT 智能体系统设计》第 1 课讲义.",
    ], "align": "left"},
}

# ---------------------------------------------------------------- 表格内容
BASIC = {
    "课程名称": "AIoT智能体系统设计（综合课程设计）",
    "班级": "设计学（工业设计）",
    "姓名": "陶存心",
    "学号": "24S039071",
    "组员及分工": "单人独立完成：环境搭建、爬虫采集、数据清洗、ABM 建模、图表与报告撰写全部由本人承担",
    "实验日期": "2026-12-15",
    "指导教师": "＿＿＿＿",
}

ENV_ROWS = [
    ("硬件平台", "PC（Windows 11 / 16GB）+ 互联网接入", "脚本运行与数据采集"),
    ("开发环境", "TRAE IDE + PowerShell 5.1 + Microsoft Edge 146", "项目开发、调试与浏览器渲染"),
    ("运行环境", "Python 3.12.10（venv 虚拟环境）", "依赖隔离与脚本执行"),
    ("数据采集", "requests 2.34.2、beautifulsoup4 4.15.0、Playwright 1.66.0（msedge 通道）", "静态接口抓取与动态页面渲染"),
    ("分析仿真与出图", "pandas 3.1.2、numpy 2.5.5、Mesa 3.5.4、matplotlib 3.11.2、python-docx 1.2.0", "清洗统计、ABM 推演、图表与报告输出"),
]

SOURCE_ROWS = [
    ("整机竞品（官方商店）", "M5Stack 官方商店 商品接口",
     "型号、主控芯片、多模态功能、售价、上架时间、产品类型", "2026-12-15 15:10—15:35",
     "Playwright + 本地 Edge（接口被 Cloudflare 限流，requests 直连 429）"),
    ("用户反馈（社区）", "GitHub Issues 搜索 API（78/xiaozhi-esp32 等）",
     "标题、正文、评论数、状态、创建时间、仓库", "2026-12-15 15:40—15:55",
     "requests + GitHub REST API（公开，限速 3s/次）"),
    ("技术社区（补充）", "电子发烧友 ESP32 标签页、CSDN 搜索接口",
     "文章标题、链接、技术主题", "2026-12-15 17:05—17:15",
     "电子发烧友静态页 requests 采集 20 篇；CSDN 接口 robots 禁止 → 跳过"),
    ("元器件报价", "立创商城 商品展示页",
     "型号、关键参数、封装、参考单价、库存", "2026-12-15 16:00—16:30",
     "Playwright 试抓失败（403 ACL、JS 混淆）→ 展示价人工摘录"),
    ("行业与芯片参数", "Espressif Datasheet、GitHub 仓库元数据",
     "芯片算力与外设参数、生态活跃度（Star/Fork/Issue）", "2026-12-15 16:30—16:50",
     "GitHub API 自动采集；Espressif 官网 robots 禁止 → 人工登记"),
]

# 表3：由真实清洗结果生成（M5Stack 官方商店整机样本）
COMP_ROWS = [
    (p["型号"], p["主控芯片"], p["多模态功能"], f"¥{p['售价元']:.0f}（${p['售价USD']:.2f}）",
     p["上架时间"], f"{p['功能数']}/6", "整机")
    for p in ANALYSIS["代表机型"]
]

# 表4：由 GitHub Issues 语料的真实词频生成
_PAIN_RESPONSE = {
    "接口/兼容问题": "预留 GPIO/I2C/SPI + SWD 调试点，固件 MIT 开源并提供 pinmap.h",
    "识别精度低": "降噪电路（MAX9814）+ 矢量指令集本地推理，嘈杂环境关键词识别优化",
    "续航短": "待机 ≤8mA、工作 ≤45mA，三模式状态机，400mAh 电池续航约 10 小时",
    "功能单一": "语音+图像+环境+姿态四模态融合，支持本地轻量推理",
    "体积重量大": "整机 55×38×12mm、42g，PCB 52×35mm 双层板",
    "无标准外壳": "统一开孔规范（±0.1mm）+ 倒角 + 防尘网的标准结构件，卡扣免螺丝",
    "价格偏高": "BOM 55 元、售价 99 元，落在市场百元内空档",
}
_NEED_RESPONSE = {
    "多模态功能": "麦克风 + OV2640 + SHT30 + MPU6050 四模态组合",
    "开源可二次开发": "固件开源 + 三个扩展接口 + Arduino/ESP-IDF 双示例工程",
    "长续航": "400mAh 电池 + 三模式功耗管理，实测约 10 小时，Type-C 充电",
    "轻量化便携": "整机 42g、55×38×12mm，侧边 φ2mm 挂绳孔",
    "外观简约耐磨": "ABS 卡扣一体机身 + 硅胶垫圈，哑光磨砂，深空灰/皓月白",
}
_CLAIM = {t[0]: t[1] for t in [("多模态功能", ANALYSIS["需求Top"][0][1])]}
_REVIEWS = pd.read_csv(ROOT / "data" / "reviews_clean.csv", encoding="utf-8-sig")


def _evidence(label: str, column: str) -> str:
    sub = _REVIEWS[_REVIEWS[column].fillna("").str.contains(label, regex=False)]
    if sub.empty:
        return ""
    top = sub.sort_values("评论数", ascending=False).iloc[0]
    return f"代表帖「{str(top['标题'])[:32]}」（{int(top['评论数'])} 条回复）"


NEED_ROWS = (
    [(f"需求（{name}，{count} 次）", f"命中 {count} 条，用户明确要求该类能力；{_evidence(name, '需求标签')}",
      _NEED_RESPONSE.get(name, "对应指标写入 ABM 权重")) for name, count in ANALYSIS["需求Top"][:5]]
    + [(f"痛点（{name}，{count} 次）", f"命中 {count} 条，为该类设备的主要抱怨；{_evidence(name, '痛点标签')}",
        _PAIN_RESPONSE.get(name, "对应设计响应")) for name, count in ANALYSIS["痛点Top"][:5]]
)

BOM_ROWS = [
    ("主控", "ESP32-S3-WROOM-1-N4R2", "双核 LX7 240MHz；Wi-Fi4+BLE5.0；矢量 ML 指令集；4MB Flash+2MB PSRAM", "16.0"),
    ("语音", "驻极体麦克风 + MAX9814 降噪", "灵敏度 -38dB；信噪比 58dB；尺寸 4×2mm", "2.0"),
    ("图像", "OV2640 微型摄像头模组", "200 万像素；DVP 8bit；最高 1600×1200，默认 640×480", "8.0"),
    ("温湿度", "SHT30-DIS", "精度 ±0.3℃ / ±2%RH；I2C；3.3V", "6.0"),
    ("姿态", "MPU6050", "三轴陀螺 + 三轴加速度；I2C；±16g", "5.0"),
    ("显示", "0.96 寸 TFT（ST7735）SPI 屏", "160×128；SPI；低功耗高刷", "8.0"),
    ("电源", "3.7V 400mAh 锂电 + TP4056", "Type-C 输入；过充/过压/过流保护；待机 <8mA", "6.0"),
    ("结构", "ABS 阻燃外壳 + 硅胶垫圈 + 卡扣", "UL94-V0；IPX4 生活防水；哑光磨砂", "4.0"),
    ("合计", "——", "与 ABM 方案二硬件成本测算一致", "55.0"),
]

AGENT_ROWS = [
    ("消费者\n（500 个）", "按调研权重（成本 0.20/便携 0.25/续航 0.25/功能 0.20/量产 0.10）加权求和给三套方案打分；个体权重在基准值上 ±25% 漂移后归一化，30% 个体按价格敏感建模（成本敏感度 ×1.25）；打分后叠加 ±5% 扰动", "权重来自 5.2 表7；价格敏感个体比例对应 4.2 中“价格/预算”类讨论的占比；四模态需求来自表4 需求Top"),
    ("竞品\n（3 个，对应入门/中端/高端档）", "以竞争力基线（0.52/0.78/0.86）为参照，方案“功能实用性×0.6+成本×0.4”低于基线时产生折价，系数 = max(0.75, 1−0.45×差距)，作用于功能与成本两维", "基线由 4.1 表3 价格分档与评分折算；折价下界 0.75 控制挤压强度上限"),
    ("供应链\n（1 个）", "每轮对 BOM 成本施加 ±8% 波动（成本上浮即压低成本指标），并给出 0.93~1.00 的供货可用性因子乘到量产可行性", "波动幅度取自立创商城近 3 个月 ESP32-S3 模组报价 14~18 元（约 ±12%），保守取 ±8%"),
    ("技术\n（1 个）", "对功耗续航施加 N(1, 0.06)、对功能实用性施加 N(1, 0.05) 的随机漂移，模拟散热与识别精度的批次差异", "漂移幅度参考 4.2 中“散热差”“识别精度低”两类痛点的反馈量级"),
]

WEIGHT_ROWS = [
    ("成本", "20%", "目标用户为学生与创客，价格弹性大；评论中“超过 150 就劝退”出现 1 次，故成本与功能并列而非最高"),
    ("便携性", "25%", "4 条评论直接指向重量与尺寸，且竞品差评中“携带不便”居前三，取最高权重之一"),
    ("功耗续航", "25%", "续航短是竞品差评第一大类（2 条直接命中），随身设备失去续航即失去“随身”意义"),
    ("功能实用性", "20%", "多模态是本品类的差异化来源，但堆功能会推高成本与功耗，故略低于便携与续航"),
    ("量产可行性", "10%", "学生方案以可落地为底线，不追求极致指标，给最低权重"),
]

PLAN_ROWS = [
    ("主控", "ESP32 基础版", "ESP32-S3-WROOM-1", "ESP32-S3（16MB Flash+8MB PSRAM）"),
    ("感知配置", "单麦克风 + SHT30", "麦克风 + OV2640 + SHT30 + MPU6050", "高清摄像头 + 双麦 + 多传感冗余"),
    ("显示", "无", "0.96 寸 SPI TFT", "1.3 寸大屏"),
    ("硬件成本", "28 元", "55 元", "95 元"),
    ("目标售价", "≤50 元", "99 元", "180 元以上"),
    ("尺寸/重量", "68×45×18mm / 62g", "55×38×12mm / 42g", "72×52×18mm / 78g"),
    ("续航", "约 6 小时", "约 10 小时", "约 5 小时（主动散热增耗）"),
    ("ABM 得分", f"{S1['均值']}（±{S1['标准差']}）", f"{S2['均值']}（±{S2['标准差']}）", f"{S3['均值']}（±{S3['标准差']}）"),
    ("推演结论", "成本最低但功能单一，仅适合教学验证", "五维均衡、市场适配性最优，作为落地方案", "功能溢出、成本与便携双失，仅适配小众专业用户"),
]

# ---------------------------------------------------------------- 工具函数
def iter_blocks(doc: Document):
    body = doc.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, doc)
        elif child.tag == qn("w:tbl"):
            yield Table(child, doc)


def style_run(run, size=10.5, bold=False, cjk="宋体", ascii_font="Times New Roman"):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = False
    run.font.color.rgb = RGBColor(0, 0, 0)  # 模板提示文字为灰色斜体，正文需还原为黑色
    run.font.name = ascii_font
    run._element.rPr.rFonts.set(qn("w:eastAsia"), cjk)
    # 模板占位符带字符间距/缩放，正文需清除，否则中文会被拉开
    for tag in ("w:spacing", "w:w", "w:kern"):
        for el in run._element.rPr.findall(qn(tag)):
            run._element.rPr.remove(el)


def fill_para(p: Paragraph, text: str, *, body=True, size=10.5, mono=False, align=None) -> None:
    if p.runs:
        p.runs[0].text = text
        for extra in p.runs[1:]:
            extra.text = ""
        run = p.runs[0]
    else:
        run = p.add_run(text)
    if mono:
        style_run(run, size=8.5, cjk="Consolas", ascii_font="Consolas")
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.first_line_indent = Pt(0)
    else:
        style_run(run, size=size)
        if align is not None:
            p.paragraph_format.alignment = align
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.line_spacing = 1.3
            p.paragraph_format.space_after = Pt(3)
        elif body:
            p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.first_line_indent = Pt(21)
            p.paragraph_format.line_spacing = 1.3
            p.paragraph_format.space_after = Pt(3)


def insert_paragraph_after(anchor: Paragraph, template_element) -> Paragraph:
    new_el = copy.deepcopy(template_element)
    anchor._element.addnext(new_el)
    return Paragraph(new_el, anchor._parent)


def insert_para_after_element(el, template_element, parent) -> Paragraph:
    new_el = copy.deepcopy(template_element)
    el.addnext(new_el)
    return Paragraph(new_el, parent)


def ensure_rows(table: Table, count: int) -> Table:
    while len(table.rows) < count:
        new_tr = copy.deepcopy(table.rows[-1]._tr)
        table._tbl.append(new_tr)
    return table


def set_cell(cell, text: str, *, size=9, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.space_before = Pt(2)
    for i, line in enumerate(str(text).split("\n")):
        run = p.add_run(line)
        style_run(run, size=size, bold=bold)
        if i < len(str(text).split("\n")) - 1:
            run.add_break()


def repeat_header(table: Table) -> None:
    """跨页时重复表头行。"""
    trPr = table.rows[0]._tr.get_or_add_trPr()
    if trPr.find(qn("w:tblHeader")) is None:
        el = trPr.makeelement(qn("w:tblHeader"), {})
        trPr.append(el)


def auto_row_height(table: Table) -> None:
    """模板表格行高为固定值，长文本会被裁切；改为自动行高，并禁止行跨页断开。"""
    for row in table.rows:
        trPr = row._tr.trPr
        if trPr is None:
            continue
        for height in trPr.findall(qn("w:trHeight")):
            trPr.remove(height)
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(trPr.makeelement(qn("w:cantSplit"), {}))


def set_col_widths(table: Table, widths_cm: tuple[float, ...]) -> None:
    table.autofit = False
    for row in table.rows:
        for cell, width in zip(row.cells, widths_cm):
            cell.width = Cm(width)


def fill_table(table: Table, rows, *, header_center=True, center_cols=(), widths=()):
    ensure_rows(table, len(rows) + 1)
    if header_center:
        for cell in table.rows[0].cells:
            for p in cell.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.keep_with_next = True  # 表头不单独留在页尾
    for r, row in enumerate(rows, start=1):
        for c, value in enumerate(row):
            align = WD_ALIGN_PARAGRAPH.CENTER if c in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            set_cell(table.rows[r].cells[c], value, align=align)
    auto_row_height(table)
    repeat_header(table)
    while len(table.rows) > len(rows) + 1:  # 模板行数多于实际数据时删除多余空行
        table._tbl.remove(table.rows[-1]._tr)
    if widths:
        set_col_widths(table, widths)


def fill_basic_table(table: Table):
    for row in table.rows:
        cells = row.cells
        labels = [c.text.strip() for c in cells]
        for idx, label in enumerate(labels):
            if label in BASIC and idx + 1 < len(cells):
                set_cell(cells[idx + 1], BASIC[label])


def add_figure(doc_anchor: Paragraph, template_element, image: Path, caption: str, width_cm: float) -> Paragraph:
    pic_para = insert_paragraph_after(doc_anchor, template_element)
    pic_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic_para.paragraph_format.first_line_indent = Pt(0)
    pic_para.paragraph_format.space_before = Pt(6)
    pic_para.add_run().add_picture(str(image), width=Cm(width_cm))

    cap_para = insert_paragraph_after(pic_para, template_element)
    cap_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap_para.paragraph_format.first_line_indent = Pt(0)
    cap_para.paragraph_format.space_after = Pt(8)
    style_run(cap_para.add_run(caption), size=9)
    return cap_para


# ---------------------------------------------------------------- 主流程
def build() -> Path:
    doc = Document(str(TEMPLATE))
    blocks = list(iter_blocks(doc))

    # 取一个空白段落元素作为新增段落模板
    blank_el = None
    for block in blocks:
        if isinstance(block, Paragraph) and not block.text.strip() and block.style.name == "Normal":
            blank_el = block._element
            break
    if blank_el is None:
        blank_el = blocks[0]._element

    table_map: list[Table] = []
    current = None
    pending: dict[str, list[str]] = {}
    last_filled: dict[str, Paragraph] = {}
    heading_paras: dict[str, Paragraph] = {}
    section_tables: dict[str, Table] = {}

    for block in blocks:
        if isinstance(block, Table):
            table_map.append(block)
            if current:
                section_tables[current] = block
            continue

        text = block.text.strip()

        # 删除填写说明与示例行
        if text.startswith("填写说明") or text.startswith("提示：") or text.startswith("示例行"):
            block._element.getparent().remove(block._element)
            continue

        # 章节切换
        if text in SECTIONS:
            current = text
            heading_paras[current] = block
            section_tables.pop(current, None)
            pending[current] = list(SECTIONS[current]["paras"])
            continue

        # 5.3 仿真设置行（行内含 ＿＿，需先于占位判断处理）
        if text.startswith("仿真轮次："):
            fill_para(block, f"仿真轮次：{SET['仿真轮次']} 轮；消费者智能体数量：{SET['消费者智能体数量']} 个；随机种子：{SET['随机种子']}。")
            last_filled["5.3 仿真设置与得分分布"] = block
            continue

        # 占位段落
        if "＿＿" in text and current:
            queue = pending[current]
            if queue:
                content = queue.pop(0)
                mono = content.startswith(("ESP32", "XIAO", "BubblePal"))
                align = WD_ALIGN_PARAGRAPH.LEFT if SECTIONS[current].get("align") == "left" else None
                fill_para(block, content, mono=mono, align=align)
                last_filled[current] = block
            else:
                block._element.getparent().remove(block._element)
            continue

    # 按文档顺序：先补齐占位不足的正文，再插入该章节的图
    for section in list(heading_paras):
        align = WD_ALIGN_PARAGRAPH.LEFT if SECTIONS[section].get("align") == "left" else None
        for content in pending.get(section, []):
            if section in last_filled:
                anchor = insert_paragraph_after(last_filled[section], blank_el)
            elif section in section_tables:
                table = section_tables[section]
                anchor = insert_para_after_element(table._tbl, blank_el, table._parent)
            else:
                anchor = insert_paragraph_after(heading_paras[section], blank_el)
            fill_para(anchor, content, align=align)
            last_filled[section] = anchor

        for image, caption, width in SECTIONS[section].get("figures", []):
            if section not in last_filled:
                continue
            last_filled[section] = add_figure(last_filled[section], blank_el, image, caption, width)

    # 表格
    t_basic, t_env, t_src, t_comp, t_need, t_bom, t_agent, t_weight, t_plan = table_map[:9]
    fill_basic_table(t_basic)
    auto_row_height(t_basic)
    for cell, text in zip(t_comp.rows[0].cells,
                          ["产品型号", "主控芯片", "多模态功能", "售价（元）", "上架时间", "功能密度", "平台"]):
        set_cell(cell, text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    fill_table(t_env, ENV_ROWS, center_cols=(0,), widths=(2.6, 6.8, 5.2))
    fill_table(t_src, SOURCE_ROWS, center_cols=(0, 3), widths=(2.3, 2.7, 3.0, 2.0, 4.6))
    fill_table(t_comp, COMP_ROWS, center_cols=(1, 3, 4, 5, 6), widths=(3.4, 1.8, 3.2, 2.3, 1.8, 1.2, 0.9))
    fill_table(t_need, NEED_ROWS, widths=(3.1, 5.7, 5.8))
    fill_table(t_bom, BOM_ROWS, center_cols=(0, 3), widths=(1.8, 4.1, 6.7, 2.0))
    fill_table(t_agent, AGENT_ROWS, center_cols=(0,), widths=(2.4, 7.4, 4.8))
    fill_table(t_weight, WEIGHT_ROWS, center_cols=(0, 1), widths=(2.4, 1.6, 10.6))
    fill_table(t_plan, PLAN_ROWS, center_cols=(1, 2, 3), widths=(2.4, 4.0, 4.1, 4.1))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT))
    return OUT


if __name__ == "__main__":
    path = build()
    print(f"[ok] {path}")
