# 架构与扩展指南

## 设计目标

这个工具把“不稳定的游戏 XML”和“希望长期稳定使用的报告结构”隔开。解析器不是把 XML 无差别转换成字典，而是建立一个规范化文档：同一含义在 1.2、1.5、1.6 中即使存放位置不同，输出字段仍尽量相同。

核心约束：

1. **只读**：没有从规范化文档写回游戏存档的反向序列化器。
2. **容错但不隐瞒**：未知内容被保留；结构错误抛出面向用户的异常；近似结果明确标注。
3. **版本化**：清单选择在 `data.py` 完成，解析代码不散布大量硬编码版本判断。
4. **可渲染**：解析结果只含 `dict/list/str/int/float/bool/None`，Markdown/HTML 不依赖 XML 节点。
5. **可测试**：加载、解析、渲染分别有稳定入口。

## 数据流

```text
用户路径
  │
  ▼
loader.load_save
  ├─ 文件/目录候选排序
  ├─ 普通 XML / gzip / zlib / deflate 识别
  ├─ 有上限流式解压
  ├─ DOCTYPE / ENTITY 拒绝
  └─ ElementTree 解析 + SaveGame 根校验
  │
  ▼
LoadedSave(root + 来源元数据)
  │
  ▼
parser.parse_loaded_save
  ├─ 版本识别
  ├─ 主机和农场工归一化
  ├─ 玩家字段/字典/集合解析
  ├─ 物品、机器、工具、武器和衣物统一解析
  ├─ 地点坐标、生态、建筑、动物、博物馆解析
  ├─ 特别订单、团队状态、天气、设置与世界参数解析
  ├─ 里程碑、爷爷评分、完美度计算
  └─ XML 结构诊断
  │
  ▼
JSON-ready document
  │
  ├─ localization.bilingual（仅展示名称）
  ├─ reporting.render_markdown
  ├─ reporting.render_json
  └─ reporting.render_html
```

## 模块职责

### `loader.py`

输入边界层。目录输入的候选优先级：

1. 文件名与存档目录名完全相同；
2. 非 `SaveGameInfo`、非 `_old` 的其他文件；
3. 完整存档旧备份；
4. `SaveGameInfo` 最后尝试，但会因根节点不是 `SaveGame` 被拒绝。

压缩格式不靠“文件小于 500 KiB”猜测，而是先检查 XML，再依次尝试 gzip、zlib 和 raw-deflate。解压器每次只允许输出剩余安全额度，避免先完整解压后才检查大小。

`LoadedSave` 保存：解析后的根节点、实际源文件、输入类型、压缩方式、压缩/展开大小和输入 SHA-256。

### `xmlutil.py`

Stardew 存档由 .NET XML 序列化器产生，同一概念经常有包装层：

```xml
<item>
  <key><string>(O)145</string></key>
  <value><ArrayOfInt><int>12</int><int>31</int></ArrayOfInt></value>
</item>
```

`dictionary_items()` 将其统一为 `(key, value_element)`；`first_leaf_text()` 和 `leaf_values()` 再读取标量或数组。所有标签查询都按 local name，兼容 PC 的 `xsi` 与部分平台不同的命名空间前缀。

不要在业务代码中直接写 `element.find("a/b/c")`。那会把路径和命名空间差异重新耦合到分析逻辑。

### `data.py`

保存基础游戏事实：

- 农场类型、季节、技能阈值、职业、成就；
- 星之果实、鱼、料理、制作、基础出货、博物馆清单；
- 怪物类别/目标、能力书、姜岛升级。

版本选择函数：

- `fish_for_version(version)`；
- `recipe_items_for_version(version)`；
- `crafting_recipes(version)`；
- `shipping_for_version(version)`。

增加 1.7 内容时，应先增加版本化数据，再调整必须改变的 XML 解析字段。不要删除旧清单，否则老存档完成率会失真。

### `parser.py`

解析器分三类函数：

- 基础值：`_parse_item`、`_parse_stats`、`_dictionary_counts`、`_optional_scalar_fields`、`_element_to_json`；
- 领域对象：`_parse_player`、`_parse_location`、`_parse_building`、`_parse_special_order`、`_parse_world`；
- 派生分析：`_parse_monsters`、`_perfection`、`_grandpa_evaluation`、`_system_progress`。

关键兼容处理：

- 1.6 Stats：`stats/Values/item/key/value`；老版本：`stats/<字段名>`；
- 1.6 农场工：`farmhands/Farmer`；老版本：Cabin 内 `farmhand`；
- 1.6 限定物品 ID：保留 `(O)145`，另输出规范化 `145`；
- 老版全局 Stats：玩家节点找不到时回退到根节点；
- Switch 压缩在进入解析器前已展开，所以业务逻辑无平台分支。

对于稳定且有明确含义的字段，解析器使用 snake_case 规范化模型。对于 Options、矿井永久变化、浣熊收集包等会频繁随游戏版本改变的结构，`_element_to_json()` 只把局部子树转换为 JSON 基础类型并保留原标签；这比假装拥有一份不会过时的固定 Schema 更可靠。该通用转换只用于已知、有限的子树，不用于整份存档。

### `reporting.py`

Markdown 是主渲染格式。HTML 先生成同一份 Markdown，再由内置、受限转换器转换报告会使用的标题、列表、表格、引用、粗体和行内代码，最后嵌入 CSS。这样三种格式不会各自重新计算进度。

`detail="summary"` 是默认值，生成面向日程规划的受限上下文：保留玩家进度、收集包、技能、装备、社交、任务、农场作物状态、生产/灌溉设备坐标、建筑/动物、农场箱子库存和特别订单；省略邮件、事件、Stats、ModData、游戏设置、NPC 名册、无关地点逐格对象和原始世界状态。CLI 的 `--full` 映射到 `detail="full"`，恢复完整审计级 Markdown/HTML 数据导出。JSON 始终输出完整规范化数据，因为程序消费者不应收到依展示选项裁剪的结构。

### `localization.py`

双语中文只属于展示层。`bilingual()` 把已收录原版名称显示为 `中文（English/raw）`，并处理 `Smoked X`、`X Roe`、`X Wine` 等可组合名称。解析器仍把原始名称写入 JSON，翻译修订不会改变 Schema、排序 ID 或完美度计算。

自定义名称、纯中文文本和未知模组名称保持原样。不要把翻译直接覆盖到 `item["name"]`，否则调用者无法再取得存档原值。

## 添加一个新分析项

假设要加入“新节日比赛记录”：

1. 在真实或合成 fixture 中加入对应 XML，先确认节点位于玩家还是世界。
2. 在 `parser.py` 增加 `_parse_festival_records(element)`，返回只含 JSON 基础类型的数据。
3. 将结果挂在 `player["festivals"]` 或根级 `world/progress`，避免塞进无关的 `stats`。
4. 在 `reporting.py` 增加表格；将会影响日程或完美度决策的内容加入默认精简规划报告，其余原始列表保留给 `detail == "full"` 和 JSON。
5. 在 `tests/test_tool.py` 同时断言规范化字段、Markdown 关键词和 JSON 可序列化。
6. 若内容因版本改变，将事实放进 `data.py` 的版本函数，而不是在渲染器判断版本。
7. 更新 `REPORT_SCHEMA.md`。

## 添加新输出格式

实现函数：

```python
def render_new_format(document: dict[str, Any], detail: str = "full") -> str:
    ...
```

然后在：

- `reporting.render()` 注册格式；
- `cli.py` 的输出后缀映射中注册；
- 测试中验证空表、中文、特殊字符和脱敏数据。

如果目标是 PDF，建议让 CLI 输出 HTML，再调用用户选择的浏览器或 PDF 引擎。核心包刻意不绑定体积较大的排版依赖。

## 模组适配原则

基础清单与模组内容不能混用同一分母。以制作为例：

- `base_total`：所选游戏版本的基础配方数；
- `base_crafted_count`：基础配方中制作过的数量；
- `unrecognized_known`：存档中存在、基础清单不认识的配方。

模组适配有两种合理方式：

1. 保持基础完美度不变，只给未知内容补名称；
2. 新增独立的模组分析器和独立完成率。

不建议自动把所有未知配方加入基础完美度分母，因为很多模组配方根本不参与游戏的 `percentGameComplete()`。

## 性能特征

当前使用标准库 `xml.etree.ElementTree`，会把完整 XML 树载入内存。普通存档通常可接受；加载器的 64 MiB 默认上限同时限制了最坏内存规模。解析地点时会复制报告要求的放置物、坐标和生态状态，但不会把整棵 XML 树机械转换成第二份通用字典。公开 1.6.8 回归样本约 12 万个 XML 元素、6.4 MiB，在开发环境中完整规范化约半秒；具体速度取决于磁盘、Python 版本与模组规模。

如果未来要支持数百 MiB 的极端模组存档，可以给地点对象增加 `iterparse` 专用路径，但需要谨慎处理跨节点的多人和全局分析。不要简单把当前解析器换成流式后假设行为等价。

## 兼容性验证策略

当前自动测试覆盖：

- 1.6 `Values` Stats 和限定 ID；
- 1.6 `farmhands/Farmer`；
- 玩家、关系、配方、集合、任务、装备和 ModData；
- 玩家外观、位置、睡眠/游历历史、服装细节；
- 地点物体坐标、机器产物、箱内物品、作物、树木、资源块、建筑、动物、宠物、博物馆和收集包；
- 特别订单目标/奖励、分区天气、世界参数和 Options；
- zlib 压缩和目录发现；
- 脱敏；
- Markdown/JSON/HTML；
- DTD/实体拒绝。

开发中还用公开项目内的 1.3 多人存档和 1.6.8 存档做过交叉读取验证；这些第三方存档不复制进本仓库。


## Web 工具模块

`web/app.py` 组装服务并处理报告 / Agent API；`web/pages.py` 集中管理页面路由和 CSP；`web/contexts.py` 管理与 Session 绑定的内存附件。页面增加不再需要扩展主 API 文件。

`static/common/save-file.js` 是存档解析页、存档预测页、火山预测页的共同文件入口，统一单文件选择、拖拽状态、重入处理、大小检查。两个预测页还共用 XML / gzip / zlib / raw-deflate 解码和解压输出限制。输入由调用者提供回调，公共模块不依赖 jQuery，也不决定页面如何展示结果。

火山的第三方算法保存在 `static/vendor/volcano`；本项目的参数适配、翻译、界面位于 `static/volcano`。作物模块以 `data.js → engine.js → app.js` 分层，纯计算函数不读取 DOM。新工具无需 Node 或 Rust 构建即可部署，测试时可选用 Node 与 Playwright。维护和计算边界详见 [WEB_TOOLS.md](WEB_TOOLS.md)。

本轮清理移除了旧首页中已无引用的 hero、功能卡片、侧栏等样式，合并公共上传与解压代码，将 pako 移到共享 vendor 目录。保留上游预测算法的功能分支和现有 CLI / Agent 能力。
