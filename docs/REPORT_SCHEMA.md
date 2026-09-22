# 规范化报告结构

`parse_save()` 返回一个 JSON-ready 字典。顶层 `schema_version` 描述本工具的输出结构版本，不是 Stardew Valley 游戏版本。

Markdown/HTML 默认使用双语中文展示名称，例如 `太阳鱼（Sunfish）`；这是渲染层行为。JSON 中的 `name`、`type`、地点名和 NPC 名仍保存规范化后的原始存档值，因此本次展示功能不改变 Schema。

## 顶层字段

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `schema_version` | string | 当前为 `1.2` |
| `generated_at` | ISO-8601 string | 报告生成时间，含本地时区 |
| `metadata` | object | 文件来源、压缩、大小、哈希和脱敏状态 |
| `save` | object | 农场、版本、日期、天气和玩家数 |
| `players` | array | 主机在第一个，之后为有效农场工 |
| `world` | object | 地点、建筑、动物、博物馆、收集包等全局数据 |
| `progress` | object | 社区中心、姜岛、特别订单、爷爷评分 |
| `perfection` | object | 1.5+ 完美度逐项估算；老版本为不可用说明 |
| `diagnostics` | object | XML 结构统计 |
| `warnings` | string array | 高版本或结构异常等非致命问题 |

## `metadata`

```json
{
  "source": "/absolute/path/to/save",
  "source_kind": "file",
  "compression": "none",
  "source_bytes": 6650139,
  "xml_bytes": 6650139,
  "sha256": "...",
  "redacted": false
}
```

`compression` 为 `none`、`gzip`、`zlib` 或 `deflate`。脱敏时 `source` 与 `sha256` 都是 `<已隐藏>`。

## `save`

重要字段：

- `game_version` / `game_version_label`：游戏存档声明版本；
- `farm_name`、`farm_type_id`、`farm_type`；
- `date.year/season/season_zh/day/days_played`；
- `time_of_day`：游戏整数时间，例如 `1340`；
- `play_time_ms` / `play_time_minutes`；
- `unique_game_id`；
- `player_count` / `separate_wallets`；
- `weather.raining/lightning/snowing/debris_weather/tomorrow_code/daily_luck`。

## `players[]`

### `identity`

`role` 是 `host` 或 `farmhand`。`id` 是多人 ID；老单人存档可能用兼容值 `0`。

### `vitals`

当前金钱、累计收入、生命/最大生命、体力/最大体力、矿井最深层、房屋升级、赌场币和齐钻。

`deepest_mine_level > 120` 在游戏老逻辑中可能把头骨山洞深度编码在同一个值里。报告保留原值，不擅自截断。

### `skills[]`

每项包含：

| 字段 | 含义 |
| --- | --- |
| `key` | 稳定英文键，如 `farming` |
| `name` | 中文/英文展示名 |
| `xp` | 存档经验 |
| `level` | 存档报告等级 |
| `calculated_level` | 按基础 XP 阈值重算等级 |
| `xp_to_next` | 距下一级，10 级时为 0 |
| `xp_to_level_10` | 距 15,000 XP |

### `inventory`

```json
{
  "slot_count": 36,
  "used_slots": 12,
  "items": [
    {
      "id": "145",
      "qualified_id": "(O)145",
      "name": "Sunfish",
      "type": "Object",
      "stack": 4,
      "quality": 2,
      "category": -4,
      "slot": 0
    }
  ]
}
```

物品可选字段包括 `mod_data` 与 `preserved_parent_id`。空槽不进入 `items`，但计入 `slot_count`。

所有出现物品的位置（背包、装备、箱子、机器产物、建筑箱和团队库存）共用同一个解析模型。按实际 XML 字段存在情况，还可能输出：

- 通用：`price`、`edibility`、`big_craftable`、`special_item`、`is_recipe`、`owner_id`、`uses`；
- 机器：`ready_for_harvest`、`minutes_until_ready`、`held_object`、`is_on`；
- 工具/武器：`upgrade_level`、`attachments`、`enchantments`、最低/最高伤害、速度、防御、击退、暴击率和暴击倍率；
- 衣物：`clothes_type`、`dyeable`、`clothes_color`、`is_prismatic`；
- 箱子：`chest_type`、`fridge`、`player_chest`、`color`、`contents`。

`held_object`、`attachments` 和 `contents` 仍然是同结构物品。解析器设置了嵌套深度保护，避免异常模组数据无限递归。

### `profile`

- `appearance`：性别枚举、上衣/裤子/鞋/发型/肤色/饰品/胡须索引、头发/裤子/眼睛颜色、宠物类型与品种、自定义标记；
- `realtime`：保存瞬间的像素位置、朝向、移动速度、表情和当前工具栏索引。

这些是存档被写入那一刻的状态，不代表玩家生成报告时仍位于该位置。

### `history`

包含上次床位与睡眠地点、上床时间、结婚天数、农场洞穴选择、垃圾桶等级、工具/房屋升级剩余天数、难度倍率、到达矿井底次数、电影院日期、访问地点、听过的音乐、邮箱、明日邮件、电话、裁缝记录、对话事件和上次死亡遗失物。

`active_dialogue_events`、`previous_dialogue_events` 与 `gifted_items` 的值由游戏序列化器决定，使用 JSON 基础类型保留其原始层级。

### `friendships[]`

包含 NPC 名称、点数、换算心数、Status、本周礼物、今日是否交谈、室友婚姻和求婚拒绝标记。`hearts` 是 `points / 250` 的显示值，并不强制套用可约会/配偶的不同上限。

### `recipes`

`cooking` 与 `crafting` 都区分：

- 基础版本总数；
- 基础已知数；
- 基础已完成数；
- 未知配方；
- 未完成清单；
- 存档原始次数映射。

烹饪的存档结构特殊：已知配方按名字，做过的料理按物品 ID，所以规范化层会交叉映射。

### `collections`

- `basic_shipped`：按 ID 的累计出货；
- `fish_caught`：数量以及原始数组（通常含最大尺寸）；
- `artifacts_found` / `minerals_found`；
- `fishing_summary` / `shipping_summary`：版本化基础清单进度、缺失和未知项。

字典条目统一形如：

```json
{
  "145": {
    "raw_id": "(O)145",
    "name": "Sunfish",
    "count": 12,
    "values": [12, 31]
  }
}
```

### 其他玩家字段

- `quests[]`：当前任务；除标题/说明/剩余天数外，按类型保留接受/取消状态、目标 NPC、请求数量、怪物击杀、奖励说明、后续任务和任务物品；
- `achievements[]`：已获得成就 ID 和名称；
- `stardrops`：七个来源标记及完成覆盖；
- `monsters`：分类讨伐目标和原始怪物击杀；
- `notes`：秘密纸条、日记残页和未知纸条；
- `powers`：能力书、钥匙、特殊能力、姜岛升级；
- `arcade`：草原之王和祝尼魔赛车；
- `mail_received` / `events_seen` / `stats` / `mod_data`：审计级原始数据。

## `world`

### `locations[]`

每个地点包含名字、运行时类型、户外标记、放置物/箱子/地形/作物/果树/普通树/资源/家具/建筑/NPC 计数。完整模式会用：

- `objects[]`：每个放置物及 `tile` 精确格坐标；
- `objects_by_name[]`：放置物按名称和类型聚合；
- `machines[]`：大型制作设备、产物、就绪状态与剩余时间；
- `chests[].items[]`：箱子坐标、类型、颜色和内容；
- `crops[]`：收获 ID、坐标、阶段、成熟/死亡、土壤、肥料与颜色；
- `trees[]` / `fruit_trees[]`：树种、位置、生长、树桩、结果、雷击和施肥；
- `terrain_features_by_type[]`、`resource_clumps[]`、`large_terrain_features[]`、`furniture[]`、`debris[]`；
- `buildings[]`：地点内建筑。

`grandpa_score` 只有农场地点通常有意义；无法读取时为 `-1`。

### `buildings[]` 与 `animals[]`

建筑包含 `id`、运行时/展示类型、皮肤、格坐标、尺寸、施工/升级天数、入住和干草容量、主人、门、涂装、室内地点、建筑箱和动物名。`special` 只在相关字段存在时输出，可包含宠物碗水状态/宠物 GUID、鱼塘鱼种/请求/产物或马匹 ID。

动物包含 ID/主人、名称、基础/运行时类型、年龄、好感、快乐、饱食、位置、当前产物、产出周期、成熟年龄、繁殖、手动/自动抚摸、心情、售价和金色动物饼干状态。脱敏模式隐藏名字与关联 ID。

### 全局集合

- `buildings[]` / `building_count`；
- `animals[]` / `animal_count`；
- `pets[]` / `children[]`；
- `npc_roster[]` / `base_villagers_present[]`：地点中的 NPC 与用于基础社交分母的村民；
- `museum.donated/missing/donated_count/base_total`；
- `bundles[]`：收集包原始布尔槽位；
- `completed_special_orders[]`；
- `team.active_special_orders[]` / `team.available_special_orders[]`；
- `team.global_inventories` / `farmer_friendships` / `cellar_assignments`；
- `world_state_ids[]`；
- `location_weather` / `dish_of_the_day` / `custom_text`；
- `parameters` / `options` / `mine_permanent_changes` / `junimo_kart_leaderboards` / `raccoon_bundles`；
- `golden_walnuts`；
- `perfection_waivers` / `raccoons_helped`。

### `team` 特别订单

`active_special_orders` 表示已经接取、正在进行的订单；`available_special_orders` 表示公告板本期候选，两者不会混合。每个订单包含：

- 内部键、显示文本键/文本、委托人、订单类型、特殊规则、截止日期、持续时间和状态；
- `participant_ids` / `unclaimed_reward_ids`；
- `objectives[]`：目标运行时类型、当前/最大数量、说明、失败条件、投递箱/地点/坐标、上下文标签和确认状态；
- `rewards[]`：奖励运行时类型以及金额、倍率、邮件、友谊或齐钻字段。

游戏往往把未本地化的 `[Gus_Name]` 一类内容键写进存档，而不是最终中文文本。工具忠实保留存档值，不伪造当前游戏安装中的本地化结果。

### 世界参数与设置

`location_weather` 按 `Default`、`Island`、`Desert` 等区域保存雨、雪、雷暴、飞扬物与次日天气。`parameters` 保存书籍、迷你出货箱、危险神龛、金色椰子、鹦鹉平台、矿井难度、玩家上限、随机算法、浣熊周期、藏宝图腾和存档修复版本等根级状态。

`options` 是存档中的游戏设置快照。字段会随游戏版本增加，因此采用保留原标签的 JSON 对象，而不承诺每个设置在所有版本中都存在。矿井永久变化、排行榜和浣熊收集包同样采用 JSON 基础类型保留未知/新版层级。

## `progress`

### `community_center`

记录 Joja 会员状态、六个房间完成状态、完成房间数、完成收集包数、是否看过重开庆典和路线完成判断。优先使用 `CommunityCenter.bundles` 的实时状态；旧版或未保存该节点的存档才回退到房间邮件标记。

`world.bundles[]` 同时保留收集包 ID、房间、名称、已填项目数、项目槽位数、所需项目数、完成状态和奖励领取状态；`items[]` 给出每个物品的 ID、数量、品质和 `donated` 状态。1.6 中部分存档会把每个 `物品/数量/品质` 三元组序列化为三个布尔值；解析器按 `bundleData` 还原为一个项目槽位，避免把献祭数量错误放大三倍。

### `island_upgrades`

包含购买数、总数、剩余标价核桃合计和每个升级条目。多人游戏按主机邮件标记判断，因为升级是全局状态。

### `grandpa`

包含当前计算点数、理论上限、预计蜡烛、神龛当前蜡烛和逐项依据。`current_candles == -1` 表示 XML 未提供可识别值。

### `special_orders`

给出 `completed_count`、`active_count`、`available_count` 和已完成 `ids` 的轻量摘要；订单逐项目标与奖励位于 `world.team`。

## `perfection`

1.5+ 示例：

```json
{
  "available": true,
  "estimated_percent": 73.5,
  "raw_estimated_percent": 71.5,
  "waivers": 2,
  "is_exact": false,
  "caveat": "...",
  "components": []
}
```

每个 component：`name`、`weight`、`ratio`、`points`、`best_player`、`note`。`ratio` 范围为 0–1，`points = weight * ratio`。

为什么固定是估算：工具内置基础版本清单，但纯存档 XML 不含完整的当前游戏内容数据；模组或后续版本可动态改变物品、配方和社交 NPC 分母。调用者不应把 `estimated_percent` 重命名为对任意游戏安装都精确的官方百分比。

## Schema 兼容约定

在 `schema_version == "1.x"` 内：

- 现有字段语义不改变；
- 可以增加新字段；
- 未提供值优先使用空字符串、空数组、空对象、0 或明确哨兵，具体按字段文档；
- 删除/重命名字段或改变类型需要升级主版本。

程序消费者应忽略不认识的新字段，并检查 `schema_version` 主版本。

## 收集与地点补充字段

- `players[].collections.crop_shipping`：混合栽培固定 28 种作物的出货数、距 15 份的缺口，以及单一栽培适用作物的最高出货数。
- `world.golden_walnuts.sources`：130 颗核桃的来源、当前数量、上限和缺口；分别读取一次性标记、有限掉落计数和金色椰子状态。游戏累计计数仍用于完美度，来源标记不一致时报告会提示。
- `world.locations`：包含各地图和建筑的嵌套室内；`parent_location`、`display_name` 标明上级地点及建筑坐标，区分同名小屋。设备和箱子统计遍历全部地点。

精简报告增加纸条/日记阅读及奖励、书籍、出货成就、古物/矿物发现、配方和收藏缺口、浮标及存档成就记录。无永久领取标记的石祝尼魔提示核对实物；未记录的平台成就不直接判作未完成。
