# 榕林的星露谷小工具

一个只读的 Stardew Valley 存档分析、事件预测和个人 Agent 工具。既可以通过命令行输出双语中文 Markdown、JSON 或自包含 HTML，也可以启动适配手机、iPad 和电脑的私人 Web 服务。可识别的原版名称显示为“太阳鱼（Sunfish）”，既方便中文阅读，也保留可检索的游戏原名。

项目地址：<https://github.com/ronglin02/stardew>

本项目参考了 [MouseyPounds/stardew-checkup](https://github.com/MouseyPounds/stardew-checkup) 的检查范围和基础游戏清单，但没有把原来的单文件浏览器脚本直接翻译成 Python。实现被重新拆分为：安全加载、XML 辅助、规范化解析、进度分析和报告渲染五层，方便测试、维护和增加模组适配。

> 当前版本：`0.5.0`。支持从 1.2 老存档到 1.6 系列的新统计/多人结构。默认生成适合交给大模型排日程的精简规划报告；加 `--full` 恢复完整审计级数据导出。对未知版本和模组字段采用“尽量读取、明确标记、不静默丢弃”的策略。

## Web 服务：最简单的部署

Docker 是最短路径：

```bash
docker compose up -d --build
```

然后在部署机器上访问 `http://127.0.0.1:18000`。Compose 默认映射宿主机的 `0.0.0.0:18000`；只允许本机访问时设置 `STARDEW_BIND_IP=127.0.0.1`。Agent 登录密钥由 `STARDEW_AGENT_ACCESS_KEY` 设置，未设置时默认为 `admin`，局域网或公网部署前应覆盖为自己的长随机密钥，例如：

```bash
STARDEW_AGENT_ACCESS_KEY='替换为你的长随机密钥' docker compose up -d --build
```

也可以直接运行：

```bash
python3 -m pip install -e .
STARDEW_AGENT_ACCESS_KEY='替换为你的长随机密钥' STARDEW_HOST=0.0.0.0 stardew-web
```

Web 服务包括：

- **存档解析**：后端全内存读取，不创建上传临时文件；页面直接预览 HTML，并下载 HTML、Markdown、JSON；
- **存档预测**：集成 MouseyPounds 的 MIT 预测算法与 sizau 中文内容，22 个预测标签页完全在浏览器运行，支持选择或拖拽存档，存档不会上传；
- **火山地牢**：`/volcano` 支持上传存档自动填参或手填种子，查看每日楼层、宝箱、龙牙与地图预览；集成 trillian 的 MIT 开源算法，适用于 1.6 系列；
- **作物利润**：`/crops` 对比 45 种作物，支持季节、播种日期、数量、种子来源、预算、肥料、职业、加工方式，显示利润图表并导出 CSV；
- **隐藏 Agent**：双击标题旁的叶片图标进入 `/_valley-agent`；访问密钥读取服务端环境变量 `STARDEW_AGENT_ACCESS_KEY`（默认 `admin`），回答采用流式 Markdown 渲染；输出时默认跟随到底部，手动上翻会暂停跟随，回到底部后恢复；
- **Agent 上下文**：文件选择器支持无扩展名存档和 Markdown；原始存档只提取精简规划版，同一会话始终只保留一份内存上下文，换文件会替换，离开页面会主动删除，24 小时 TTL 仅用于异常退出兜底；
- **Agent 管理**：`/_valley-agent/admin` 设置 OpenAI-compatible Base URL、Key、手工模型和代理；可在独立下拉框读取 `/models`、自行选择后填入，并查看脱敏连接测试日志；
- **Wiki 阅读**：Agent 会把中文主题映射成英文词条并检索[英文官方 Stardew Valley Wiki](https://stardewvalleywiki.com/Stardew_Valley_Wiki)，在回答下方附上实际来源。

新工具的使用范围、计算假设和浏览器测试说明见 [docs/WEB_TOOLS.md](docs/WEB_TOOLS.md)。作物加工收益按全部收成最终加工完成计算，不限制机器数量，也不计加工和陈酿耗时。

模型 Key 只保存在服务端权限为 `0600` 的配置文件中，从不返回浏览器。Base URL 返回管理页时只显示 `cpa******vip` 形式，协议、端口、路径和后缀路径都不会暴露。纯域名会自动使用 `/v1`，已填写的 `/ronglin/v1` 等自定义路径则原样保留。更完整的部署、代理与反向代理说明见 [docs/WEB_SERVER.md](docs/WEB_SERVER.md)。

## 能读取什么

- 文件和兼容性：普通 XML、gzip、zlib、raw-deflate（包括常见 Switch 压缩存档）；PC、旧版多人和 1.6 多人结构；目录内自动识别完整存档并避开 `SaveGameInfo`。
- 存档总览：游戏版本、农场类型、日期、游戏内时间、实际游玩时长、天气、每日运气、玩家数量、独立钱包、文件哈希和压缩方式。
- 每位玩家：身份、金钱、生命/体力、房屋、矿井层数、技能经验与下一级差值、职业、1.6 精通、背包、装备、关系、任务、成就、邮件、事件、Stats 和 ModData。
- 玩家细节：存档时刻的位置、朝向、速度与表情；发型、肤色、衣裤、配色和宠物偏好；上次睡眠、结婚天数、洞穴选择、升级队列、矿井到底次数、访问地点、听过的曲目、邮箱和对话触发历史。
- 物品细节：价格、可食性、限定 ID、ModData；机器当前产物、就绪状态和剩余分钟；工具等级、附件和附魔；武器伤害/防御/暴击；服装类型与染色；箱型、颜色、冰箱标记和嵌套内容。
- 收集进度：烹饪、制作、钓鱼、基础出货、古物、矿物、博物馆捐赠、秘密纸条、姜岛日记残页、星之果实。
- 世界信息：全部地点摘要与放置物精确坐标、生产机器、箱子和箱内物品、作物生长/浇水/肥料状态、普通树和果树、资源块、大型地形、家具、碎片、建筑、动物、宠物、孩子、社区中心收集包和世界状态 ID。
- 建筑与动物：建筑 GUID、皮肤、尺寸、门、施工/升级、室内地点、容量、涂装和建筑箱；鱼塘、宠物碗、马厩等专属字段；动物 ID/主人、位置、成熟/产出周期、抚摸、繁殖、心情和售价。
- 团队与订单：进行中特别订单和公告板候选分开输出，含每个收集/投递/出货目标、当前数量、投递地点与金钱/邮件/友谊/齐钻奖励；另含团队库存、玩家间关系和地窖分配。
- 世界参数：分区域天气、今日特餐、自定义乐队/书名、矿井与头骨山洞难度、神龛、金色椰子、鹦鹉平台、浣熊、藏宝图腾、矿井永久变化、祝尼魔赛车排行榜以及完整 Options 设置。
- 里程碑：金钱成就、怪物讨伐、社区中心/Joja 路线、爷爷评分、姜岛升级、金色核桃、能力书、钥匙与特殊能力、街机通关、浣熊帮助次数。
- 完美度：按 1.5+ 权重输出逐项计算表。基础出货、烹饪、制作、钓鱼、技能、基础 NPC 关系、建筑、核桃、星之果实和怪物目标均参与；因模组和后续版本可能动态改变内容，报告明确标为“估算”。
- 诊断：XML 元素数、标签种类、最大深度、命名空间、常见标签，便于分析游戏更新或模组兼容问题。

未知 ID 会以“未知/模组”形式保留。工具不会因为不认识某个模组物品就拒绝整份存档。

## 快速开始

要求 Python 3.10 或更高版本。安装会同时带上轻量的 FastAPI、Uvicorn 与 HTTPX Web 依赖。

```bash
cd /path/to/Stardew
python3 -m pip install -e .
stardew-save --help
```

Windows PowerShell 通常使用：

```powershell
cd D:\path\to\Stardew
py -m pip install -e .
stardew-save --help
```

不安装也可以直接从源码运行：

```bash
PYTHONPATH=src python3 -m stardew_save_tool --help
```

### 1. 最短命令：生成摘要 HTML

```bash
stardew-save "/path/to/Saves/MyFarm_123456789"
```

默认生成 `农场名_报告.html`，内容保留日程规划所需的进度、背包、关系、收集包、建筑/动物、农场箱子、当前作物状态与生产/灌溉设备坐标；省略邮件、事件、Stats、Options 和所有无关地点的逐格对象。

指定输出文件时，格式由后缀自动判断：

```bash
stardew-save "/path/to/save" -o report.html
stardew-save "/path/to/save" -o report.md
stardew-save "/path/to/save" -o report.json
```

### 2. 需要完整审计数据时加 `--full`

```bash
stardew-save "/path/to/save" --full -o detailed-report.html
```

默认精简版已经包含日程规划所需的日期、资金、完美度、社区中心、技能/装备、社交、任务、配方、收集进度、农场作物状态、设备坐标、建筑/动物、农场箱子库存和特别订单。`--full` 额外展开完整邮件、事件、Stats、ModData、游戏设置、NPC 名册、全部地点逐格对象、原始世界状态和完整缺失清单。JSON 始终包含完整结构，所以 `--full` 只控制 Markdown/HTML 展示。

### 3. 查找存档

```bash
stardew-save find
```

也可以指定自己的存档根目录：

```bash
stardew-save find "/path/to/StardewValley/Saves"
```

常见存档位置：

| 平台 | 典型目录 |
| --- | --- |
| Windows | `%APPDATA%\StardewValley\Saves` |
| Linux / Steam Deck | `~/.config/StardewValley/Saves` |
| macOS | `~/Library/Application Support/StardewValley/Saves` |
| Steam Cloud (Linux) | `~/.local/share/Steam/userdata/<用户>/413150/remote` |

每个存档目录通常形如 `农场名_数字ID/`，其中同名无扩展名文件才是完整存档。`SaveGameInfo` 只是选择界面摘要，不能用于完整分析。可以直接把整个 `农场名_数字ID` 目录交给本工具，它会自动选择正确文件。

### 4. 验证存档

验证只读取并显示几项信息，不创建文件：

```bash
stardew-save validate "/path/to/Saves/MyFarm_123456789"
```

### 5. 生成 JSON 供程序处理

```bash
stardew-save "/path/to/save" -o report.json
```

JSON 是规范化后的稳定结构，不是 XML 的机械转换。比如所有 1.6 `(O)145` 物品 ID 都会保留原值，同时规范化为 `145` 方便比较。

### 6. 生成适合分享的脱敏报告

```bash
stardew-save "/path/to/save" -o public-report.html --redact
```

`--redact` 会隐藏：

- 源文件绝对路径和 SHA-256；
- 农场名、玩家名、孩子名、宠物名、动物名和自定义马名；
- 游戏唯一 ID、多人玩家 ID、最喜欢的东西和配偶字段。
- 建筑/动物 GUID、物品主人、宠物/马匹关联 ID、特别订单参与者、地窖/玩家关系映射，以及玩家填写的乐队名和书名。

邮件、事件、ModData 仍可能暴露所装模组或游戏经历；默认摘要不会展示这些完整原始列表。

## 命令行完整用法

```text
stardew-save INPUT [-o OUTPUT] [--full] [--redact]
                   [--force] [--max-size-mb N]

stardew-save validate INPUT [--redact] [--max-size-mb N]
stardew-save find [DIRECTORY] [--redact] [--max-size-mb N]
```

主要选项：

| 选项 | 说明 |
| --- | --- |
| `INPUT` | 完整存档文件，或包含完整存档的单个存档目录 |
| `-o, --output` | 输出文件；`.html`、`.md`、`.json` 自动决定格式，使用 `-` 输出 Markdown |
| `--full` | 输出完整审计级报告：所有地点逐格对象、完整玩家/世界原始数据、邮件、事件、Stats、Options 等 |
| `--redact` | 隐藏常见个人信息，适合分享 |
| `--force` | 允许覆盖已有输出；默认拒绝覆盖 |
| `--max-size-mb` | 输入文件和解压 XML 的安全上限，默认 64 MiB |

输出到 stdout 的例子：

```bash
stardew-save "/path/to/save" -o -
```

## 报告如何理解

### 双语中文名称

人类可读的 Markdown/HTML 会优先显示中文并保留原名，例如 `太阳鱼（Sunfish）`、`农舍（FarmHouse）`、`收集目标（CollectObjective）`。翻译表覆盖原版地点、NPC、建筑、动物、鱼类、常用物品、机器、工具、武器、料理、博物馆藏品和常见运行时类型。

JSON 继续保存存档原始名称和 ID，不会因展示翻译改变程序接口。未收录的新版本或模组名称保留原文，不使用不可靠的自动机翻；玩家、动物和农场的自定义名称也不会被误译。

### 技能

报告同时展示“根据经验计算的等级”和存档里的 `farmingLevel` 等字段。二者通常相同；若不同，可能是临时增益、模组修改或损坏存档。等级 10 的基础技能需要累计 15,000 XP。1.6 精通经验单独显示，不与五项基础经验混算。

### 星之果实

主要按七个游戏邮件标记判断，并兼容 1.6.4+ 矿井 100 层宝箱的替代标记。如果 `gotMaxStamina` 已存在，则像游戏一样把它作为完成覆盖信号。报告仍会列出实际 `maxStamina`，便于发现模组体力差异。

### 物品 ID

1.6 引入了限定物品 ID，例如：

- `(O)145`：对象（Object）145，即 Sunfish；
- `(W)4`：武器；
- `(BC)12`：大型制作设备。

JSON 同时给出 `qualified_id`（原始值）和 `id`（去限定前缀后的值）。未知 ID 不代表存档错误，通常来自模组或更新后的内容。

### 完美度

报告按游戏 1.5+ 的 100 分结构列出每一项权重。多人目标使用各玩家在该项目中的最好成绩，世界目标全局共享，豁免书另行加分。“挚友”按版本化基础 NPC 名单计算：可约会 NPC 达到 8 心，其余达到 10 心。由于工具不加载当前游戏安装中的内容包，模组动态增加/移除 NPC 或物品时仍可能与游戏内结果不同。因此字段名是 `estimated_percent`，报告也不会伪称为对任意模组组合都精确。

### 爷爷评分

爷爷评分按累计收入、三个相关成就、社区中心、技能总等级、约八心关系数、宠物好感、婚姻/房屋升级和两把钥匙逐项展示。12 分会获得四根蜡烛。报告区分“根据当前存档预计的蜡烛”和神龛已经保存的 `grandpaScore`。

### 模组存档

模组内容采用三条规则：

1. 认识的基础内容参与基础游戏完成率；
2. 不认识的条目仍出现在原始/未识别清单中；
3. 不用未知条目擅自扩大基础游戏分母。

这能避免一个模组物品导致整个报告失败，也避免把任意模组配方误判成基础游戏完美度要求。

## 作为 Python 库使用

最简单的入口返回只含 Python 基础类型的字典，可直接 JSON 序列化：

```python
from stardew_save_tool import parse_save

document = parse_save("/path/to/MyFarm_123456789", redact=False)

print(document["save"]["farm_name"])
print(document["players"][0]["skills"])
print(document["world"]["museum"])
print(document["perfection"]["estimated_percent"])
```

单独渲染：

```python
from stardew_save_tool import parse_save
from stardew_save_tool.reporting import render_markdown, render_html, render_json

document = parse_save("/path/to/save", redact=True)
markdown = render_markdown(document)                  # 默认摘要
html = render_html(document, detail="full")           # 显式详细版
json_text = render_json(document)
```

更底层的两阶段入口适合缓存 XML 加载结果：

```python
from stardew_save_tool.loader import load_save
from stardew_save_tool.parser import parse_loaded_save

loaded = load_save("/path/to/save", max_bytes=128 * 1024 * 1024)
document = parse_loaded_save(loaded, redact=False)
```

规范化 JSON 字段说明见 [docs/REPORT_SCHEMA.md](docs/REPORT_SCHEMA.md)，设计与扩展方式见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 安全与只读保证

- 读取和报告命令不写回存档，也没有“修复”或“编辑”代码路径；
- 拒绝带 `DOCTYPE` 或 `ENTITY` 声明的 XML，降低实体扩展类攻击风险；
- 压缩数据采用流式、有上限解压，防止压缩炸弹占满内存；
- 默认最大输入/解压大小 64 MiB，可按可信大存档需要显式调整；
- 输出使用临时文件写完后原子替换，默认不覆盖已有报告；
- 即便如此，任何手动处理游戏存档前仍应备份整个存档目录。

## 项目结构

```text
src/stardew_save_tool/
├── cli.py          # 直接报告入口，以及 validate / find 辅助命令
├── loader.py       # 路径/内存加载、解压、安全校验、XML 解析
├── xmlutil.py      # 命名空间与 .NET 字典序列化辅助
├── parser.py       # 规范化玩家、世界和进度分析
├── data.py         # 版本化基础游戏清单与阈值
├── localization.py # 双语中文展示词典与组合名称处理
├── reporting.py    # Markdown / JSON / 自包含 HTML
├── models.py       # 加载阶段值对象
├── errors.py       # 面向调用者的异常类型
└── web/
    ├── app.py      # 全内存报告、隐藏 Agent API 与服务组装
    ├── pages.py    # 静态页面路由与内容安全策略
    ├── contexts.py # 会话绑定、过期清理的 Agent 附件存储
    ├── settings.py # 服务端 Agent 配置与 URL 脱敏
    ├── security.py # Session、CSRF 与登录限速
    ├── wiki.py     # 英文官方 Stardew Valley Wiki 检索与正文清理
    ├── llm.py      # OpenAI-compatible 模型客户端
    └── static/
        ├── common/    # 公共样式、文件选择/拖拽与有界解压
        ├── predictor/ # 现有存档预测器
        ├── volcano/   # 火山预测存档适配与界面
        ├── crops/     # 作物数据、纯计算函数、界面
        ├── vendor/    # 第三方 WASM、pako 与许可
        └── agent/     # 隐藏助手与管理界面
```

测试使用一个覆盖 1.6 多人、玩家历史、武器/附魔、服装、机器、箱子、作物、树木、资源块、鱼塘、宠物碗、动物、特别订单、区域天气、Options、博物馆和模组 ID 的合成存档，并额外验证压缩、目录发现、脱敏和危险 XML 拒绝。开发回归还交叉读取约 9.8 万元素的 1.3 五人联机存档与约 12 万元素的 1.6.8 存档。

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

如果安装了项目，也可以：

```bash
python3 -m unittest discover -s tests -v
```

包含 Web 与 Agent 帮助模块的完整测试：

```bash
python3 -m pip install -e '.[test]'
python3 -m pytest -q
```

## 与 Stardew Checkup 的关系

参考项目非常适合浏览器中快速检查，且多年积累了大量准确的里程碑逻辑。本项目保留了它最有价值的思路：版本化清单、多人最佳进度、把“还缺什么”放在结果核心。重构后的区别是：

- Python CLI，可批处理、自动化和接入其他程序；
- 核心结果是稳定字典/JSON，而不是直接拼 HTML；
- Python 加载、解析、分析、渲染层不依赖 jQuery/DOM；
- 支持 Markdown、JSON、自包含 HTML 三种输出；
- 默认保留模组未知项并提供 XML 结构诊断；
- 增加压缩上限、DTD/实体拒绝、脱敏和默认不覆盖等本地工具保护。

基础内容清单和检查思想的归属及 MIT 许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 常见问题

### 提示“根节点是 Farmer，预期 SaveGame”

选中了 `SaveGameInfo`。请改选同目录下与目录同名的无扩展名文件，或直接传入整个存档目录。

### 提示文件不是 XML，也不是受支持压缩格式

文件可能是 Steam Cloud 元数据、备份索引、被截断的同步文件，或者不是 Stardew Valley 存档。先用 `validate` 检查；目录方式通常比手选文件更稳妥。

### 大型模组存档超过 64 MiB

确认文件可信后提高上限，例如：

```bash
stardew-save "/path/to/save" --max-size-mb 128 -o report.md
```

### 为什么报告很长

摘要版适合日常查看：

```bash
stardew-save "/path/to/save" -o summary.html
```

默认摘要已针对大模型日程规划保留农场库存、作物状态与设备坐标；需要完整审计数据时再运行：

```bash
stardew-save "/path/to/save" --full -o detailed.html
```

### 是否会损坏存档

不会。工具只读取输入并另写报告，代码中没有保存回游戏 XML 的功能。不过备份存档依然是良好习惯。

## 许可

项目代码使用 MIT License，见 [LICENSE](LICENSE)。Stardew Valley 名称与游戏内容归其权利人所有；本项目是非官方工具，与 ConcernedApe 或发行商无隶属关系。
