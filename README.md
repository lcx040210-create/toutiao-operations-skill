# 今日头条运营 Skill（toutiao-operations）

一套可复用的今日头条 / 头条号长期运营工作流：从账号登录盘点、专业化改造、创作中心任务，到每日选题、事实核实、原创写作与配图、发布、数据分析、收益追踪和每日报告，形成可执行的运营闭环。

## 适用场景

- 从 0 到 1 冷启动一个头条号；
- 已有账号但定位、资料、发文节奏未成体系；
- 需要把「选题—核实—写作—配图—发布—复盘」交给 AI 助手自主执行的日常运营；
- 需要用数据（展现、点击、完读、涨粉、收益）持续优化赛道与标题。

## 核心原则

- 以真实流量、持续涨粉和实际平台收益为目标，不堆数量、不追一次性爆款。
- 不搬运洗稿、不编造事实；未官宣消息明确标注来源与不确定性。
- 原创 / 首发 / AI 声明按实际情况填写，不虚假声明。
- 预估收益与已结算收益分开记录与汇报。
- 扫码、验证码、实名、账号安全、付费与提现由账号本人处理。

## 文件结构

- `SKILL.md`：完整工作流与质量门，助手执行运营时以此为准。
- `skill.yaml`：skill 元数据。
- `references/templates.md`：选题库、发布台账、数据/收益日志、每日报告模板。
- `scripts/article_qa.py`：Markdown 文章发布前质检（标题字数、正文量、段落、标题党/绝对化/未官宣措辞、来源边界），FAIL 非零退出。
- `scripts/ledger.py`：运营台账（init/add-publish/add-metrics/add-revenue/report），CSV 存储，预估与已结算收益分开汇总。
- `scripts/topic_dedupe.py`：选题与已发布标题去重（字符二元组 Jaccard）。
- `lieflat-less-ai-tone/`：第三方去 AI 味 skill 核心文本副本（原作者 shiujan，CC BY-NC 4.0），含 SKILL.md、DETECT.md、LICENSE、README、RESEARCH、references/semantic-criteria.md 与 scripts/*.py；**未包含原包的 PNG 图片 assets 和 examples 案例文件**，原 README 引用的图片在本包内无法显示。商业使用需另行取得原作者授权，详见 `lieflat-less-ai-tone/NOTICE.md`。

## 脚本用法

纯标准库 Python 3，无需安装依赖。在本目录下运行：

```bash
# 发布前：文章质检 + 去 AI 味检测（每篇必须）
python3 scripts/article_qa.py 文章.md
python3 lieflat-less-ai-tone/scripts/detect.py 文章.md

# 定选题前：去重
python3 scripts/topic_dedupe.py 选题.csv 已发布标题.csv

# 发布后：台账记录与每日汇总（数据来自后台回读）
python3 scripts/ledger.py --data-dir ./toutiao-data init
python3 scripts/ledger.py --data-dir ./toutiao-data add-publish --title "标题" --url "链接" --first-release
python3 scripts/ledger.py --data-dir ./toutiao-data add-metrics --title "标题" --impressions 1000 --reads 120
python3 scripts/ledger.py --data-dir ./toutiao-data add-revenue --title "标题" --estimated 1.23 --settled 0
python3 scripts/ledger.py --data-dir ./toutiao-data report
```

脚本不登录、不发布、不抓取后台；台账数据必须来自创作者后台回读后录入。

## 使用方式

把本目录放入助手的 skills 目录后，在对话中提出「运营今日头条」「完成创作中心任务」「给头条号选题发文」「看头条号数据和收益」等需求即可触发。首次运行会先登录盘点账号状态，再制定定位与发文计划。

运营记录（选题库、台账、日报）应保存在账号自己的工作区，不要写回本 skill 仓库；本仓库不包含任何账号 ID、联系方式或凭据。
