"""Small, display-only Simplified Chinese glossary for bilingual reports.

The normalized JSON deliberately keeps the save's original names.  This module
is only used by human-readable renderers, so adding or correcting a translation
does not change the public data schema or completion calculations.
"""

from __future__ import annotations

import re


def _pairs(block: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in block.strip().splitlines():
        if not line.strip():
            continue
        english, chinese = line.split("|", 1)
        result[english] = chinese
    return result


TRANSLATIONS = _pairs(r"""
Farm|农场
FarmHouse|农舍
FarmCave|农场洞穴
Greenhouse|温室
Cellar|地窖
Cellar2|地窖 2
Cellar3|地窖 3
Cellar4|地窖 4
Cellar5|地窖 5
Cellar6|地窖 6
Cellar7|地窖 7
Cellar8|地窖 8
Town|鹈鹕镇
Forest|煤矿森林
Mountain|山区
Beach|沙滩
BusStop|巴士站
Backwoods|后山
Railroad|铁路
Tunnel|隧道
Woods|秘密森林
Mine|矿井
SkullCave|头骨山洞
Sewer|下水道
Desert|卡利科沙漠
Club|绿洲赌场
CommunityCenter|社区中心
JojaMart|Joja 超市
AbandonedJojaMart|废弃的 Joja 超市
MovieTheater|电影院
AdventureGuild|探险家公会
AnimalShop|玛妮的牧场
ArchaeologyHouse|博物馆
Blacksmith|铁匠铺
FishShop|鱼店
SeedShop|皮埃尔的杂货店
Saloon|星之果实餐吧
Hospital|诊所
ManorHouse|镇长庄园
WizardHouse|法师塔
WizardHouseBasement|法师塔地下室
WitchHut|女巫小屋
WitchSwamp|女巫沼泽
WitchWarpCave|女巫传送洞穴
BathHouse_Entry|温泉入口
BathHouse_MensLocker|温泉男更衣室
BathHouse_WomensLocker|温泉女更衣室
BathHouse_Pool|温泉浴池
BoatTunnel|船舶隧道
BugLand|突变虫穴
Caldera|火山口
CaptainRoom|威利的船舱
DesertFestival|沙漠节会场
BeachNightMarket|夜市沙滩
Submarine|夜市潜水艇
MermaidHouse|美人鱼船
Summit|山顶
MasteryCave|精通山洞
QiNutRoom|齐先生的核桃房
IslandEast|姜岛东部
IslandFarmCave|姜岛农场洞穴
IslandFarmHouse|姜岛农舍
IslandFieldOffice|姜岛办事处
IslandHut|雷欧的小屋
IslandNorth|姜岛北部
IslandNorthCave1|姜岛北部洞穴
IslandShrine|姜岛神龛
IslandSouth|姜岛南部
IslandSouthEast|姜岛东南部
IslandSouthEastCave|海盗湾
IslandWest|姜岛西部
IslandWestCave1|姜岛西部洞穴
ElliottHouse|艾利欧特的小屋
HaleyHouse|海莉和艾米丽的家
HarveyRoom|哈维的房间
JoshHouse|亚历克斯的家
LeahHouse|莉亚的小屋
LeoTreeHouse|雷欧的树屋
LewisBasement|刘易斯的地下室
SamHouse|山姆的家
SandyHouse|桑迪的商店
ScienceHouse|木匠的商店
SebastianRoom|塞巴斯蒂安的房间
Sunroom|日光室
Tent|莱纳斯的帐篷
Trailer|拖车
Trailer_Big|潘姆的新居

Abigail|阿比盖尔
Alex|亚历克斯
Elliott|艾利欧特
Emily|艾米丽
Haley|海莉
Harvey|哈维
Leah|莉亚
Maru|玛鲁
Penny|潘妮
Sam|山姆
Sebastian|塞巴斯蒂安
Shane|谢恩
Caroline|卡洛琳
Clint|克林特
Demetrius|德米特里厄斯
Dwarf|矮人
Evelyn|艾芙琳
George|乔治
Gus|格斯
Jas|贾斯
Jodi|乔迪
Kent|肯特
Krobus|科罗布斯
Lewis|刘易斯
Linus|莱纳斯
Marnie|玛妮
Pam|潘姆
Pierre|皮埃尔
Robin|罗宾
Sandy|桑迪
Vincent|文森特
Willy|威利
Wizard|法师
Leo|雷欧

Farmhouse|农舍
Shipping Bin|出货箱
Pet Bowl|宠物碗
Silo|筒仓
Coop|鸡舍
Big Coop|大鸡舍
Deluxe Coop|豪华鸡舍
Barn|畜棚
Big Barn|大畜棚
Deluxe Barn|豪华畜棚
Fish Pond|鱼塘
Stable|马厩
Mill|磨坊
Cabin|小屋
Slime Hutch|史莱姆屋
Well|水井
Earth Obelisk|土之图腾柱
Water Obelisk|水之图腾柱
Desert Obelisk|沙漠图腾柱
Island Obelisk|姜岛图腾柱
Gold Clock|黄金钟

White Chicken|白鸡
Brown Chicken|棕鸡
Blue Chicken|蓝鸡
Void Chicken|虚空鸡
Golden Chicken|金鸡
Duck|鸭
Rabbit|兔子
Dinosaur|恐龙
Brown Cow|棕色奶牛
White Cow|白色奶牛
Goat|山羊
Sheep|绵羊
Pig|猪
Ostrich|鸵鸟
Cat|猫
Dog|狗
Turtle|乌龟
Horse|马

Object|物品
ColoredObject|彩色物品
Chest|箱子
Cask|陈酿桶
Furniture|家具
BedFurniture|床
TV|电视
MeleeWeapon|近战武器
FishingRod|鱼竿
Slingshot|弹弓
Pickaxe|十字镐
Axe|斧头
Hoe|锄头
WateringCan|喷壶
MilkPail|挤奶桶
Shears|剪刀
Ring|戒指
Boots|鞋子
Hat|帽子
Clothing|服装
ItemPedestal|物品基座
Torch|火把
CrabPot|蟹笼
FruitTree|果树
Tree|树
HoeDirt|耕地
Bush|灌木
ResourceClump|大型资源块
ItemDeliveryQuest|物品交付任务
FishingQuest|钓鱼任务
SlayMonsterQuest|怪物讨伐任务
ResourceCollectionQuest|资源收集任务
SocializeQuest|社交任务
LostItemQuest|失物任务
CollectObjective|收集目标
DonateObjective|投递目标
ShipObjective|出货目标
MoneyReward|金钱奖励
MailReward|邮件奖励
FriendshipReward|友谊奖励
GemsReward|齐钻奖励
RubyEnchantment|红宝石附魔
EmeraldEnchantment|绿宝石附魔
AquamarineEnchantment|海蓝宝石附魔
AmethystEnchantment|紫水晶附魔
TopazEnchantment|黄水晶附魔
DiamondEnchantment|钻石附魔
Friendly|友好
Dating|恋爱
Engaged|订婚
Married|已婚
Divorced|离婚
Male|男性
Female|女性
male|男性
female|女性
SHIRT|上衣
PANTS|裤子

Slimes|史莱姆
Void Spirits|虚空幽灵
Bats|蝙蝠
Skeletons|骷髅
Cave Insects|洞穴昆虫
Duggies|掘地虫
Dust Sprites|灰尘精灵
Rock Crabs|岩石蟹
Mummies|木乃伊
Pepper Rex|霸王喷火龙
Serpents|飞蛇
Flame Spirits|熔岩精灵

Pufferfish|河豚
Anchovy|凤尾鱼
Tuna|金枪鱼
Sardine|沙丁鱼
Bream|鲷鱼
Largemouth Bass|大嘴鲈鱼
Smallmouth Bass|小嘴鲈鱼
Rainbow Trout|虹鳟鱼
Salmon|鲑鱼
Walleye|大眼鱼
Perch|河鲈
Carp|鲤鱼
Catfish|鲶鱼
Pike|狗鱼
Sunfish|太阳鱼
Red Mullet|红鲻鱼
Herring|鲱鱼
Eel|鳗鱼
Octopus|章鱼
Red Snapper|红鲷鱼
Squid|鱿鱼
Seaweed|海草
Green Algae|绿藻
Sea Cucumber|海参
Super Cucumber|大海参
Ghostfish|鬼鱼
White Algae|白藻
Stonefish|石鱼
Crimsonfish|绯红鱼
Angler|安康鱼
Ice Pip|冰柱鱼
Lava Eel|岩浆鳗鱼
Legend|传说之鱼
Sandfish|沙鱼
Scorpion Carp|蝎鲤鱼
Midnight Carp|午夜鲤鱼
Flounder|比目鱼
Clam|蛤
Mutant Carp|变种鲤鱼
Sturgeon|鲟鱼
Tiger Trout|虎纹鳟鱼
Bullhead|大头鱼
Tilapia|罗非鱼
Chub|鲢鱼
Dorado|麻哈脂鲤
Albacore|长鳍金枪鱼
Shad|西鲱
Lingcod|蛇齿单线鱼
Halibut|大比目鱼
Lobster|龙虾
Crayfish|小龙虾
Crab|螃蟹
Cockle|鸟蛤
Mussel|蚌
Shrimp|虾
Snail|蜗牛
Periwinkle|玉黍螺
Oyster|牡蛎
Woodskip|木跃鱼
Glacierfish|冰川鱼
Void Salmon|虚空鲑鱼
Slimejack|史莱姆鱼
Midnight Squid|午夜鱿鱼
Spook Fish|幽灵鱼
Blobfish|水滴鱼
Stingray|黄貂鱼
Lionfish|狮子鱼
Blue Discus|蓝铁饼鱼
Goby|虾虎鱼
Cave Jelly|洞穴胶
River Jelly|河凝胶
Sea Jelly|海凝胶
Son of Crimsonfish|绯红鱼之子
Ms. Angler|雌鮟鱇鱼
Legend II|传说之鱼二代
Radioactive Carp|放射性鲤鱼
Glacierfish Jr.|小冰川鱼

Stone|石头
Wood|木材
Hardwood|硬木
Fiber|纤维
Sap|树液
Hay|干草
Weeds|杂草
Twig|树枝
Artifact Spot|远古斑点
Seed Spot|种子斑点
Coal|煤炭
Clay|黏土
Bug Meat|虫肉
Slime|史莱姆泥
Bat Wing|蝙蝠翅膀
Solar Essence|太阳精华
Void Essence|虚空精华
Bone Fragment|骨头碎片
Moss|苔藓
Quartz|石英
Fire Quartz|火水晶
Frozen Tear|泪晶
Earth Crystal|地晶
Amethyst|紫水晶
Topaz|黄水晶
Aquamarine|海蓝宝石
Jade|翡翠
Emerald|绿宝石
Ruby|红宝石
Diamond|钻石
Prismatic Shard|五彩碎片
Copper Ore|铜矿石
Iron Ore|铁矿石
Gold Ore|金矿石
Iridium Ore|铱矿石
Radioactive Ore|放射性矿石
Copper Bar|铜锭
Iron Bar|铁锭
Gold Bar|金锭
Iridium Bar|铱锭
Radioactive Bar|放射性锭
Refined Quartz|精炼石英
Geode|晶球
Frozen Geode|冰封晶球
Magma Geode|岩浆晶球
Omni Geode|万象晶球
Mystery Box|谜之盒
Golden Mystery Box|金色谜之盒
Trash|垃圾
Driftwood|浮木
Soggy Newspaper|湿透的报纸
Broken CD|破损的光盘
Broken Glasses|破损的眼镜
Joja Cola|Joja 可乐
Treasure Chest|宝箱
Prize Ticket|兑奖券
Golden Pumpkin|金色南瓜
Pearl|珍珠
Golden Tag|黄金标签

Wild Horseradish|野山葵
Daffodil|黄水仙
Leek|韭葱
Dandelion|蒲公英
Parsnip|防风草
Cave Carrot|山洞萝卜
Coconut|椰子
Cactus Fruit|仙人掌果子
Banana|香蕉
Large Egg (White)|大鸡蛋（白）
Egg (White)|鸡蛋（白）
Egg (Brown)|鸡蛋（棕）
Large Egg (Brown)|大鸡蛋（棕）
Egg|鸡蛋
Milk|牛奶
Large Milk|大壶牛奶
Goat Milk|山羊奶
Large Goat Milk|大壶山羊奶
Green Bean|青豆
Cauliflower|花椰菜
Potato|土豆
Garlic|大蒜
Kale|甘蓝菜
Rhubarb|大黄
Melon|甜瓜
Tomato|西红柿
Morel|羊肚菌
Blueberry|蓝莓
Fiddlehead Fern|蕨菜
Hot Pepper|辣椒
Wheat|小麦
Radish|萝卜
Red Cabbage|红叶卷心菜
Starfruit|杨桃
Corn|玉米
Unmilled Rice|未碾米
Eggplant|茄子
Artichoke|洋蓟
Pumpkin|南瓜
Bok Choy|小白菜
Yam|山药
Chanterelle|鸡油菌
Cranberries|蔓越莓
Holly|冬青树
Beet|甜菜
Ostrich Egg|鸵鸟蛋
Salmonberry|鲑鱼莓
Amaranth|苋菜
Hops|啤酒花
Void Egg|虚空蛋
Poppy|虞美人
Spice Berry|香味浆果
Sea Urchin|海胆
Grape|葡萄
Spring Onion|青葱
Strawberry|草莓
Sweet Pea|甜豌豆
Common Mushroom|普通蘑菇
Wild Plum|野梅
Hazelnut|榛子
Blackberry|黑莓
Winter Root|冬根
Crystal Fruit|水晶果
Snow Yam|雪山药
Sweet Gem Berry|宝石甜莓
Crocus|番红花
Red Mushroom|红蘑菇
Sunflower|向日葵
Purple Mushroom|紫蘑菇
Cheese|奶酪
Goat Cheese|山羊奶酪
Cloth|布料
Truffle|松露
Coffee Bean|咖啡豆
Wool|动物毛
Duck Egg|鸭蛋
Duck Feather|鸭毛
Rabbit's Foot|兔子的脚
Ancient Fruit|上古水果
Tulip|郁金香
Summer Spangle|夏季亮片
Fairy Rose|玫瑰仙子
Blue Jazz|蓝爵
Apple|苹果
Apricot|杏子
Orange|橙子
Peach|桃子
Pomegranate|石榴
Cherry|樱桃
Ginger|姜
Taro Root|芋头
Pineapple|菠萝
Mango|芒果
Powdermelon|霜瓜
Broccoli|西兰花
Carrot|胡萝卜
Summer Squash|夏南瓜

Mayonnaise|蛋黄酱
Duck Mayonnaise|鸭蛋黄酱
Void Mayonnaise|虚空蛋黄酱
Dinosaur Mayonnaise|恐龙蛋黄酱
Truffle Oil|松露油
Honey|蜂蜜
Pickles|腌菜
Jelly|果酱
Beer|啤酒
Wine|果酒
Juice|果汁
Pale Ale|淡啤酒
Mead|蜂蜜酒
Green Tea|绿茶
Coffee|咖啡
Caviar|鱼子酱
Roe|鱼籽
Aged Roe|腌鱼籽
Squid Ink|鱿鱼墨汁
Tea Leaves|茶叶
Cinder Shard|火山晶石
Magma Cap|熔岩菇
Mystic Syrup|神秘糖浆
Raisins|葡萄干
Dried Fruit|果干
Dried Mushrooms|蘑菇干
Smoked Fish|烟熏鱼
Oak Resin|橡树树脂
Maple Syrup|枫糖浆
Pine Tar|松焦油
Battery Pack|电池组

Fried Egg|荷包蛋
Omelet|煎蛋卷
Salad|沙拉
Cheese Cauliflower|乳酪花椰菜
Baked Fish|烤鱼
Parsnip Soup|防风草汤
Vegetable Medley|蔬菜什锦盖饭
Complete Breakfast|完美早餐
Fried Calamari|炸鱿鱼
Strange Bun|奇怪的小面包
Lucky Lunch|幸运午餐
Fried Mushroom|炒蘑菇
Pizza|披萨
Bean Hotpot|豆类火锅
Glazed Yams|琉璃山药
Carp Surprise|惊喜鲤鱼
Hashbrowns|薯饼
Pancakes|薄煎饼
Salmon Dinner|鲑鱼晚餐
Fish Taco|鱼肉卷
Crispy Bass|香酥鲈鱼
Pepper Poppers|爆炒青椒
Bread|面包
Tom Kha Soup|椰汁汤
Trout Soup|鳟鱼汤
Chocolate Cake|巧克力蛋糕
Pink Cake|粉红蛋糕
Rhubarb Pie|大黄派
Cookie|饼干
Spaghetti|意大利面
Fried Eel|炒鳗鱼
Spicy Eel|香辣鳗鱼
Sashimi|生鱼片
Maki Roll|生鱼寿司
Tortilla|墨西哥薄饼
Red Plate|红之盛宴
Eggplant Parmesan|帕尔玛奶酪茄子
Rice Pudding|大米布丁
Ice Cream|冰淇淋
Blueberry Tart|蓝莓千层酥
Autumn's Bounty|秋日恩赐
Pumpkin Soup|南瓜汤
Super Meal|巨无霸餐
Cranberry Sauce|红莓酱
Stuffing|填料
Farmer's Lunch|农夫午餐
Survival Burger|救生汉堡
Dish O' The Sea|海之菜肴
Miner's Treat|矿工特供
Roots Platter|块茎拼盘
Triple Shot Espresso|三倍浓缩咖啡
Seafoam Pudding|海泡布丁
Algae Soup|海藻汤
Pale Broth|清汤
Plum Pudding|梅子布丁
Artichoke Dip|水煮洋蓟
Stir Fry|爆炒青菜
Roasted Hazelnuts|烤榛子
Pumpkin Pie|南瓜派
Radish Salad|萝卜沙拉
Fruit Salad|水果沙拉
Blackberry Cobbler|黑莓脆皮饼
Cranberry Candy|蔓越莓糖果
Bruschetta|意式烤面包
Coleslaw|凉拌卷心菜
Fiddlehead Risotto|意式蕨菜炖饭
Poppyseed Muffin|虞美人籽松糕
Chowder|海鲜杂烩汤
Fish Stew|烩鱼汤
Escargot|法式田螺
Lobster Bisque|龙虾浓汤
Maple Bar|枫糖棒
Crab Cakes|蟹黄糕
Shrimp Cocktail|虾鸡尾酒
Ginger Ale|姜汁汽水
Banana Pudding|香蕉布丁
Mango Sticky Rice|芒果糯米饭
Poi|芋泥
Tropical Curry|热带咖喱
Squid Ink Ravioli|墨汁意大利饺
Moss Soup|苔藓汤

Keg|小桶
Tapper|树液采集器
Heavy Tapper|重型树液采集器
Cask|陈酿桶
Furnace|熔炉
Heavy Furnace|重型熔炉
Charcoal Kiln|煤炭窑
Preserves Jar|罐头瓶
Cheese Press|压酪机
Mayonnaise Machine|蛋黄酱机
Oil Maker|产油机
Loom|织布机
Seed Maker|种子生产器
Recycling Machine|回收机
Crystalarium|宝石复制机
Lightning Rod|避雷针
Bee House|蜂房
Mushroom Log|蘑菇树桩
Dehydrator|脱水机
Fish Smoker|熏鱼机
Bait Maker|鱼饵机
Quality Sprinkler|优质洒水器
Iridium Sprinkler|铱制洒水器
Sprinkler|洒水器
Scarecrow|稻草人
Rarecrow|珍奇乌鸦
Chest|箱子
Big Chest|大箱子
Stone Chest|石箱
Big Stone Chest|大石箱
Crab Pot|蟹笼
Staircase|楼梯
Tent Kit|帐篷套件
Bomb|炸弹
Cherry Bomb|樱桃炸弹
Mega Bomb|超级炸弹
Basic Fertilizer|初级肥料
Quality Fertilizer|高级肥料
Deluxe Fertilizer|顶级肥料
Basic Retaining Soil|初级保湿土壤
Quality Retaining Soil|高级保湿土壤
Deluxe Retaining Soil|顶级保湿土壤
Speed-Gro|生长激素
Deluxe Speed-Gro|高级生长激素
Hyper Speed-Gro|顶级生长激素
Deluxe Bait|高级鱼饵
Challenge Bait|挑战鱼饵
Magic Bait|魔法鱼饵
Magnet|磁铁
Trap Bobber|陷阱浮标
Cork Bobber|软木塞浮标
Treasure Hunter|寻宝者
Dressed Spinner|精装旋式鱼饵
Barbed Hook|倒刺钩
Sonar Bobber|声纳浮标
Deluxe Worm Bin|高级虫饵盒
Warp Totem: Beach|传送图腾：海滩
Warp Totem: Mountains|传送图腾：山区
Warp Totem: Farm|传送图腾：农场
Warp Totem: Desert|传送图腾：沙漠
Warp Totem: Island|传送图腾：姜岛
Rain Totem|雨水图腾
Treasure Totem|宝藏图腾

Galaxy Sword|银河剑
Rusty Sword|生锈的剑
Steel Smallsword|钢制轻剑
Forest Sword|森林剑
Bone Sword|骨剑
Obsidian Edge|黑曜石之刃
Iron Edge|铁刃
Wood Mallet|木锤
Insect Head|昆虫头部
Carving Knife|雕刻刀
Crystal Dagger|水晶匕首
Neptune's Glaive|海王星大剑
Broken Trident|断裂的三叉戟
Bamboo Pole|竹鱼竿
Training Rod|训练用鱼竿
Fiberglass Rod|玻璃纤维鱼竿
Iridium Rod|铱金鱼竿
Scythe|镰刀
Gold Pickaxe|金十字镐
Gold Axe|金斧头
Gold Hoe|金锄头
Gold Watering Can|金喷壶
Milk Pail|挤奶桶
Shears|剪刀
Small Magnet Ring|小磁铁戒指
Glow Ring|光辉戒指
Glowstone Ring|辉石戒指
Vampire Ring|吸血戒指
Jade Ring|翡翠戒指
Sturdy Ring|结实戒指
Space Boots|太空之靴
Genie Shoes|精灵鞋
Fedora|软呢帽
Bucket Hat|渔夫帽
Beanie|毛线帽
Forager's Hat|采集者帽
Squid Hat|鱿鱼帽
Sailor's Cap|水手帽
Skeleton Mask|骷髅面具

Dwarf Scroll I|矮人卷轴 I
Dwarf Scroll II|矮人卷轴 II
Dwarf Scroll III|矮人卷轴 III
Dwarf Scroll IV|矮人卷轴 IV
Chipped Amphora|有缺口的土罐
Arrowhead|箭头
Ancient Doll|古代玩偶
Elvish Jewelry|精灵珠宝
Chewing Stick|咀嚼洁齿棒
Ornamental Fan|装饰扇子
Dinosaur Egg|恐龙蛋
Rare Disc|稀有圆盘
Ancient Sword|古剑
Rusty Spoon|生锈的汤匙
Rusty Spur|生锈的靴刺
Rusty Cog|生锈的齿轮
Chicken Statue|鸡雕像
Ancient Seed|古代种子
Prehistoric Tool|史前工具
Dried Starfish|干海星
Anchor|锚
Glass Shards|玻璃碎片
Bone Flute|骨笛
Prehistoric Handaxe|史前手斧
Dwarvish Helm|矮人头盔
Dwarf Gadget|矮人小工具
Ancient Drum|古代鼓
Golden Mask|黄金面具
Golden Relic|黄金遗物
Strange Doll (Green)|奇怪玩偶（绿色）
Strange Doll (Yellow)|奇怪玩偶（黄色）
Prehistoric Scapula|史前肩胛骨
Prehistoric Tibia|史前胫骨
Prehistoric Skull|史前头骨
Skeletal Hand|骨架手
Prehistoric Rib|史前肋骨
Prehistoric Vertebra|史前脊骨
Skeletal Tail|骨架尾
Nautilus Fossil|鹦鹉螺化石
Amphibian Fossil|两栖动物化石
Palm Fossil|棕榈化石
Trilobite|三叶虫

Quartz|石英
Earth Crystal|地晶
Frozen Tear|泪晶
Fire Quartz|火水晶
Emerald|绿宝石
Aquamarine|海蓝宝石
Ruby|红宝石
Amethyst|紫水晶
Topaz|黄水晶
Jade|翡翠
Diamond|钻石
Prismatic Shard|五彩碎片
Alamite|绿水藻矿
Bixite|黑方石
Baryte|重晶石
Aerinite|青泥石
Calcite|方解石
Dolomite|白云石
Esperite|硅钙石
Fluorapatite|氟磷灰石
Geminite|双子石
Helvite|日光榴石
Jamborite|铁铅矿
Jagoite|柱星叶石
Kyanite|蓝晶石
Lunarite|酸性月岩
Malachite|孔雀石
Neptunite|海王星石
Lemon Stone|柠檬石
Nekoite|新硅钙石
Orpiment|雌黄
Petrified Slime|石化史莱姆
Thunder Egg|雷公蛋
Pyrite|黄铁矿
Ocean Stone|海洋石
Ghost Crystal|幽灵水晶
Tigerseye|虎眼石
Jasper|碧玉
Opal|蛋白石
Fire Opal|火蛋白石
Celestine|天青石
Marble|大理石
Sandstone|砂岩
Granite|花岗岩
Basalt|玄武岩
Limestone|石灰石
Soapstone|皂石
Hematite|赤铁矿
Mudstone|泥石
Obsidian|黑曜石
Slate|板岩
Fairy Stone|精灵石
Star Shards|星之碎片

Coral|珊瑚
Nautilus Shell|鹦鹉螺
Rainbow Shell|彩虹贝壳
Item Pedestal|物品基座
LibraryMuseum|博物馆
Building|建筑
PetBowl|宠物碗
FishPond|鱼塘
NPC|非玩家角色
Pet|宠物
host|主机
farmhand|联机农场工
InProgress|进行中
Complete|已完成
Week|一周
TwoWeeks|两周
Month|一月
Qi|齐先生挑战
Default|山谷
Island|姜岛
Desert|沙漠

Acorn|橡子
Mahogany Seed|桃花心木种子
Maple Seed|枫树种子
Mossy Seed|苔藓种子
Pine Cone|松果
Ancient Seeds|上古种子
Blueberry Seeds|蓝莓种子
Broccoli Seeds|西兰花种子
Carrot Seeds|胡萝卜种子
Cauliflower Seeds|花椰菜种子
Corn Seeds|玉米种子
Fall Seeds|秋季种子
Melon Seeds|甜瓜种子
Mixed Flower Seeds|混合花卉种子
Mixed Seeds|混合种子
Rice Shoot|水稻苗
Starfruit Seeds|杨桃种子
Sunflower Seeds|向日葵种子
Tea Sapling|茶苗
Strange Doll|奇怪玩偶
House Plant|室内盆栽
Basic Window|基础窗户
Wall Basket|壁挂篮
Indoor Palm|室内棕榈
Lg. Futan Bear|大号毛绒熊
Oak Table|橡木桌
Obsidian Vase|黑曜石花瓶
Standing Geode|立式晶洞
Dried Sunflowers|干向日葵
Light Green Rug|浅绿色地毯
Grave Stone|墓碑
Bear Statue|熊雕像
Skeleton|骷髅模型
Small Crystal|小水晶
Crystal Chair|水晶椅
Budget TV|经济型电视
'Little Tree'|《小树》
Brick Fireplace|砖制壁炉
Oak Chair|橡木椅
Red Cottage Rug|红色小屋地毯
Decorative Bowl|装饰碗
Double Bed|双人床
Stove Fireplace|炉灶壁炉
Burlap Rug|粗麻地毯
Bamboo Mat|竹席
Singing Stone|歌唱石
Stone Junimo|石制祝尼魔

Anvil|铁砧
Bait|鱼饵
Barrel Brazier|桶式火盆
Blue Grass Starter|蓝草草籽
Bone Mill|骨头磨坊
Brick Floor|砖地板
Bug Steak|虫肉排
Campfire|营火
Carved Brazier|雕刻火盆
Cobblestone Path|鹅卵石小径
Cookout Kit|野炊工具
Crystal Floor|水晶地板
Crystal Path|水晶小径
Dark Sign|黑暗标牌
Deluxe Scarecrow|豪华稻草人
Drum Block|鼓块
Explosive Ammo|爆炸弹丸
Fairy Dust|仙尘
Farm Computer|农场电脑
Fiber Seeds|纤维种子
Field Snack|工作小食
Flute Block|长笛块
Garden Pot|花盆
Gate|大门
Geode Crusher|晶球破碎机
Glowstone Ring|辉石戒指
Gold Brazier|黄金火盆
Grass Starter|草籽
Gravel Path|砾石小径
Hardwood Fence|硬木围栏
Hopper|加料器
Iridium Band|铱环
Iron Fence|铁围栏
Iron Lamp-post|铁灯柱
Jack-O-Lantern|南瓜灯
Life Elixir|生命药水
Marble Brazier|大理石火盆
Mini-Forge|迷你锻造台
Mini-Jukebox|迷你点唱机
Mini-Obelisk|迷你图腾柱
Monster Musk|怪兽香水
Mystic Tree Seed|神秘树种
Oil of Garlic|蒜油
Ostrich Incubator|鸵鸟孵化器
Quality Bobber|优质浮标
Ring of Yoba|由巴戒指
Rustic Plank Floor|乡村木地板
Skull Brazier|骷髅火盆
Slime Egg-Press|史莱姆压蛋器
Slime Incubator|史莱姆孵化器
Solar Panel|太阳能板
Spinner|旋式鱼饵
Statue Of Blessings|祝福雕像
Statue Of The Dwarf King|矮人王雕像
Stepping Stone Path|垫脚石小径
Stone Brazier|石制火盆
Stone Fence|石围栏
Stone Floor|石地板
Stone Sign|石制标牌
Stone Walkway Floor|石制走道地板
Straw Floor|稻草地板
Stump Brazier|树桩火盆
Text Sign|文字标牌
Thorns Ring|荆棘戒指
Transmute (Au)|点石成金
Transmute (Fe)|点铜成铁
Tree Fertilizer|树肥
Tub o' Flowers|花盆景
Warrior Ring|战士戒指
Weathered Floor|风化地板
Wicked Statue|邪恶雕像
Wild Bait|万能鱼饵
Wild Seeds (Sp)|春季野生种子
Wild Seeds (Su)|夏季野生种子
Wild Seeds (Fa)|秋季野生种子
Wild Seeds (Wi)|冬季野生种子
Wood Fence|木围栏
Wood Floor|木地板
Wood Lamp-post|木灯柱
Wood Path|木径
Wood Sign|木制标牌
Wooden Brazier|木制火盆
Worm Bin|虫饵盒
""")


_CHINESE_RE = re.compile(r"[\u3400-\u9fff]")
_CHINESE_ENGLISH_RE = re.compile(r"^(.+?[\u3400-\u9fff])\s+([A-Za-z][^（）]*)$")
_CHINESE_PAREN_RE = re.compile(r"^(.+?[\u3400-\u9fff])\s+\(([^)]+)\)$")


def _compound_translation(value: str) -> str:
    patterns = (
        (r"^Smoked (.+)$", "烟熏{}"),
        (r"^(.+) Roe$", "{}鱼籽"),
        (r"^(.+) Bait$", "{}鱼饵"),
        (r"^(.+) Wine$", "{}果酒"),
        (r"^(.+) Juice$", "{}果汁"),
        (r"^(.+) Jelly$", "{}果酱"),
        (r"^(.+) Pickles$", "腌{}"),
        (r"^(.+) Seeds$", "{}种子"),
    )
    for pattern, template in patterns:
        match = re.match(pattern, value)
        if not match:
            continue
        base = match.group(1)
        translated = TRANSLATIONS.get(base)
        if translated:
            return template.format(translated)
    return ""


def bilingual(value: object) -> object:
    """Return ``中文（English/raw）`` where a stable glossary entry exists."""

    if not isinstance(value, str) or not value:
        return value
    if "（" in value and "）" in value:
        return value
    parenthesized = _CHINESE_PAREN_RE.match(value)
    if parenthesized:
        return f"{parenthesized.group(1)}（{parenthesized.group(2).strip()}）"
    mixed = _CHINESE_ENGLISH_RE.match(value)
    if mixed:
        return f"{mixed.group(1)}（{mixed.group(2).strip()}）"
    if _CHINESE_RE.search(value):
        return value
    chinese = TRANSLATIONS.get(value) or _compound_translation(value)
    return f"{chinese}（{value}）" if chinese else value
