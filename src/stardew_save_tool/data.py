"""Base-game reference data used for human-friendly progress analysis.

The lists intentionally live outside parsing code.  Modded/unknown IDs are never
discarded; they are reported using their raw qualified IDs.
"""

from __future__ import annotations

import re


FARM_TYPES = {
    "0": "标准农场 (Standard)",
    "1": "河边农场 (Riverland)",
    "2": "森林农场 (Forest)",
    "3": "山顶农场 (Hill-top)",
    "4": "荒野农场 (Wilderness)",
    "5": "四角农场 (Four Corners)",
    "6": "海滩农场 (Beach)",
    "MeadowlandsFarm": "草原农场 (Meadowlands)",
}

SEASONS = {"spring": "春季", "summer": "夏季", "fall": "秋季", "winter": "冬季"}
SKILLS = ("耕种 Farming", "钓鱼 Fishing", "采集 Foraging", "采矿 Mining", "战斗 Combat", "幸运 Luck")
SKILL_KEYS = ("farming", "fishing", "foraging", "mining", "combat", "luck")
SKILL_XP_THRESHOLDS = (0, 100, 380, 770, 1300, 2150, 3300, 4800, 6900, 10000, 15000)
MASTERY_THRESHOLDS = (0, 10_000, 25_000, 45_000, 70_000, 100_000)

PROFESSIONS = {
    0: "牧场主 Rancher", 1: "农耕人 Tiller", 2: "鸡舍大师 Coopmaster", 3: "牧羊人 Shepherd",
    4: "工匠 Artisan", 5: "农业学家 Agriculturist", 6: "渔夫 Fisher", 7: "捕兽者 Trapper",
    8: "垂钓者 Angler", 9: "海盗 Pirate", 10: "水手 Mariner", 11: "诱饵大师 Luremaster",
    12: "护林人 Forester", 13: "收集者 Gatherer", 14: "伐木工 Lumberjack", 15: "萃取者 Tapper",
    16: "植物学家 Botanist", 17: "追踪者 Tracker", 18: "矿工 Miner", 19: "地质学家 Geologist",
    20: "铁匠 Blacksmith", 21: "勘探者 Prospector", 22: "挖掘者 Excavator", 23: "宝石专家 Gemologist",
    24: "战士 Fighter", 25: "侦察兵 Scout", 26: "野蛮人 Brute", 27: "防御者 Defender",
    28: "杂技演员 Acrobat", 29: "亡命徒 Desperado",
}

ACHIEVEMENTS = {
    0: "新手 Greenhorn", 1: "牛仔 Cowpoke", 2: "农场主 Homesteader", 3: "百万富翁 Millionaire",
    4: "传奇 Legend", 5: "完整收藏 A Complete Collection", 6: "新朋友 A New Friend",
    7: "最好的朋友 Best Friends", 9: "受人爱戴的农夫 The Beloved Farmer",
    11: "小圈子 Cliques", 12: "交际 Networking", 13: "人气 Popular",
    15: "厨师 Cook", 16: "副厨师长 Sous Chef", 17: "美食大厨 Gourmet Chef",
    18: "步步高升 Moving Up", 19: "富裕生活 Living Large", 20: "自己动手 D.I.Y.",
    21: "工匠 Artisan", 22: "制造大师 Craft Master", 24: "渔夫 Fisherman",
    25: "老海员 Ol' Mariner", 26: "垂钓大师 Master Angler", 27: "捕获大师 Mother Catch",
    28: "珍宝 Treasure Trove", 29: "杂工 Gofer", 30: "帮了大忙 A Big Help",
    31: "混合栽培 Polyculture", 32: "单一栽培 Monoculture", 34: "全部货物 Full Shipment",
    35: "博览群书 Well-read", 36: "好评如潮 Two Thumbs Up", 37: "蓝色缎带 Blue Ribbon",
    38: "难忘的汤 An Unforgettable Soup", 39: "好邻居 Good Neighbors", 40: "进步的象征 A Distant Shore",
    41: "深入地底 Danger In The Deep", 42: "无限力量 Infinite Power", 44: "完美 Perfection",
}

MONEY_MILESTONES = (
    (15_000, "新手 Greenhorn"), (50_000, "牛仔 Cowpoke"), (250_000, "农场主 Homesteader"),
    (1_000_000, "百万富翁 Millionaire"), (10_000_000, "传奇 Legend"),
)

STARDROPS = {
    "CF_Fair": "星露谷展览会：2,000 星星币购买",
    "CF_Mines": "矿井 100 层宝箱",
    "CF_Spouse": "配偶好感达到要求后赠送",
    "CF_Sewer": "下水道科罗布斯处 20,000g 购买",
    "CF_Statue": "秘密森林老坎诺利雕像",
    "CF_Fish": "完成垂钓大师后由威利寄送",
    "museumComplete": "完成博物馆收藏奖励",
}


def _pairs(block: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in block.strip().splitlines():
        key, value = line.split("|", 1)
        result[key] = value
    return result


FISH = _pairs("""
128|Pufferfish
129|Anchovy
130|Tuna
131|Sardine
132|Bream
136|Largemouth Bass
137|Smallmouth Bass
138|Rainbow Trout
139|Salmon
140|Walleye
141|Perch
142|Carp
143|Catfish
144|Pike
145|Sunfish
146|Red Mullet
147|Herring
148|Eel
149|Octopus
150|Red Snapper
151|Squid
152|Seaweed
153|Green Algae
154|Sea Cucumber
155|Super Cucumber
156|Ghostfish
157|White Algae
158|Stonefish
159|Crimsonfish
160|Angler
161|Ice Pip
162|Lava Eel
163|Legend
164|Sandfish
165|Scorpion Carp
269|Midnight Carp
267|Flounder
372|Clam
682|Mutant Carp
698|Sturgeon
699|Tiger Trout
700|Bullhead
701|Tilapia
702|Chub
704|Dorado
705|Albacore
706|Shad
707|Lingcod
708|Halibut
715|Lobster
716|Crayfish
717|Crab
718|Cockle
719|Mussel
720|Shrimp
721|Snail
722|Periwinkle
723|Oyster
734|Woodskip
775|Glacierfish
795|Void Salmon
796|Slimejack
798|Midnight Squid
799|Spook Fish
800|Blobfish
836|Stingray
837|Lionfish
838|Blue Discus
Goby|Goby
CaveJelly|Cave Jelly
RiverJelly|River Jelly
SeaJelly|Sea Jelly
""")

EXTENDED_FAMILY_FISH = _pairs("""
898|Son of Crimsonfish
899|Ms. Angler
900|Legend II
901|Radioactive Carp
902|Glacierfish Jr.
""")

COOKING_RECIPES = _pairs("""
194|Fried Egg
195|Omelet
196|Salad
197|Cheese Cauliflower
198|Baked Fish
199|Parsnip Soup
200|Vegetable Medley
201|Complete Breakfast
202|Fried Calamari
203|Strange Bun
204|Lucky Lunch
205|Fried Mushroom
206|Pizza
207|Bean Hotpot
208|Glazed Yams
209|Carp Surprise
210|Hashbrowns
211|Pancakes
212|Salmon Dinner
213|Fish Taco
214|Crispy Bass
215|Pepper Poppers
216|Bread
218|Tom Kha Soup
219|Trout Soup
220|Chocolate Cake
221|Pink Cake
222|Rhubarb Pie
223|Cookie
224|Spaghetti
225|Fried Eel
226|Spicy Eel
227|Sashimi
228|Maki Roll
229|Tortilla
230|Red Plate
231|Eggplant Parmesan
232|Rice Pudding
233|Ice Cream
234|Blueberry Tart
235|Autumn's Bounty
236|Pumpkin Soup
237|Super Meal
238|Cranberry Sauce
239|Stuffing
240|Farmer's Lunch
241|Survival Burger
242|Dish O' The Sea
243|Miner's Treat
244|Roots Platter
253|Triple Shot Espresso
265|Seafoam Pudding
456|Algae Soup
457|Pale Broth
604|Plum Pudding
605|Artichoke Dip
606|Stir Fry
607|Roasted Hazelnuts
608|Pumpkin Pie
609|Radish Salad
610|Fruit Salad
611|Blackberry Cobbler
612|Cranberry Candy
618|Bruschetta
648|Coleslaw
649|Fiddlehead Risotto
651|Poppyseed Muffin
727|Chowder
728|Fish Stew
729|Escargot
730|Lobster Bisque
731|Maple Bar
732|Crab Cakes
733|Shrimp Cocktail
903|Ginger Ale
904|Banana Pudding
905|Mango Sticky Rice
906|Poi
907|Tropical Curry
921|Squid Ink Ravioli
MossSoup|Moss Soup
""")

COOKING_ALIASES = {
    "Cheese Cauli.": "Cheese Cauliflower", "Cookies": "Cookie", "Cran. Sauce": "Cranberry Sauce",
    "Dish o' The Sea": "Dish O' The Sea", "Eggplant Parm.": "Eggplant Parmesan",
    "Vegetable Stew": "Vegetable Medley",
}

# Items counted by the base-game Shipping Collection/perfection check through
# 1.6. Keys use normalized (unqualified) object IDs.
BASIC_SHIPPING = _pairs("""
16|Wild Horseradish
18|Daffodil
20|Leek
22|Dandelion
24|Parsnip
78|Cave Carrot
88|Coconut
90|Cactus Fruit
91|Banana
92|Sap
174|Large Egg (White)
176|Egg (White)
180|Egg (Brown)
182|Large Egg (Brown)
184|Milk
186|Large Milk
188|Green Bean
190|Cauliflower
192|Potato
248|Garlic
250|Kale
252|Rhubarb
254|Melon
256|Tomato
257|Morel
258|Blueberry
259|Fiddlehead Fern
260|Hot Pepper
262|Wheat
264|Radish
266|Red Cabbage
268|Starfruit
270|Corn
271|Unmilled Rice
272|Eggplant
274|Artichoke
276|Pumpkin
278|Bok Choy
280|Yam
281|Chanterelle
282|Cranberries
283|Holly
284|Beet
289|Ostrich Egg
296|Salmonberry
300|Amaranth
303|Pale Ale
304|Hops
305|Void Egg
306|Mayonnaise
307|Duck Mayonnaise
308|Void Mayonnaise
330|Clay
334|Copper Bar
335|Iron Bar
336|Gold Bar
337|Iridium Bar
338|Refined Quartz
340|Honey
342|Pickles
344|Jelly
346|Beer
348|Wine
350|Juice
372|Clam
376|Poppy
378|Copper Ore
380|Iron Ore
382|Coal
384|Gold Ore
386|Iridium Ore
388|Wood
390|Stone
392|Nautilus Shell
393|Coral
394|Rainbow Shell
396|Spice Berry
397|Sea Urchin
398|Grape
399|Spring Onion
400|Strawberry
402|Sweet Pea
404|Common Mushroom
406|Wild Plum
408|Hazelnut
410|Blackberry
412|Winter Root
414|Crystal Fruit
416|Snow Yam
417|Sweet Gem Berry
418|Crocus
420|Red Mushroom
421|Sunflower
422|Purple Mushroom
424|Cheese
426|Goat Cheese
428|Cloth
430|Truffle
432|Truffle Oil
433|Coffee Bean
436|Goat Milk
438|Large Goat Milk
440|Wool
442|Duck Egg
444|Duck Feather
445|Caviar
446|Rabbit's Foot
447|Aged Roe
454|Ancient Fruit
459|Mead
591|Tulip
593|Summer Spangle
595|Fairy Rose
597|Blue Jazz
613|Apple
614|Green Tea
634|Apricot
635|Orange
636|Peach
637|Pomegranate
638|Cherry
684|Bug Meat
709|Hardwood
724|Maple Syrup
725|Oak Resin
726|Pine Tar
766|Slime
767|Bat Wing
768|Solar Essence
769|Void Essence
771|Fiber
787|Battery Pack
807|Dinosaur Mayonnaise
812|Roe
814|Squid Ink
815|Tea Leaves
829|Ginger
830|Taro Root
832|Pineapple
834|Mango
848|Cinder Shard
851|Magma Cap
881|Bone Fragment
909|Radioactive Ore
910|Radioactive Bar
Moss|Moss
MysticSyrup|Mystic Syrup
Raisins|Raisins
DriedFruit|Dried Fruit
DriedMushrooms|Dried Mushrooms
Carrot|Carrot
SummerSquash|Summer Squash
Broccoli|Broccoli
Powdermelon|Powdermelon
SmokedFish|Smoked Fish
""")

CRAFTING_RECIPES_12 = tuple(re.split(r"\s*\|\s*", """
Cherry Bomb|Bomb|Mega Bomb|Gate|Wood Fence|Stone Fence|Iron Fence|Hardwood Fence|Sprinkler|Quality Sprinkler|Iridium Sprinkler|Mayonnaise Machine|Bee House|Preserves Jar|Cheese Press|Loom|Keg|Oil Maker|Cask|Basic Fertilizer|Quality Fertilizer|Speed-Gro|Deluxe Speed-Gro|Basic Retaining Soil|Quality Retaining Soil|Wild Seeds (Sp)|Wild Seeds (Su)|Wild Seeds (Fa)|Wild Seeds (Wi)|Ancient Seeds|Wood Floor|Straw Floor|Weathered Floor|Crystal Floor|Stone Floor|Wood Path|Gravel Path|Cobblestone Path|Stepping Stone Path|Crystal Path|Spinner|Trap Bobber|Cork Bobber|Treasure Hunter|Dressed Spinner|Barbed Hook|Magnet|Bait|Wild Bait|Crab Pot|Sturdy Ring|Warrior Ring|Ring of Yoba|Iridium Band|Field Snack|Life Elixir|Oil of Garlic|Torch|Campfire|Wooden Brazier|Stone Brazier|Gold Brazier|Carved Brazier|Stump Brazier|Barrel Brazier|Skull Brazier|Marble Brazier|Wood Lamp-post|Iron Lamp-post|Jack-O-Lantern|Chest|Furnace|Scarecrow|Seed Maker|Staircase|Explosive Ammo|Transmute (Fe)|Transmute (Au)|Crystalarium|Charcoal Kiln|Lightning Rod|Recycling Machine|Tapper|Worm Bin|Slime Egg-Press|Slime Incubator|Warp Totem: Beach|Warp Totem: Mountains|Warp Totem: Farm|Rain Totem|Tub o' Flowers|Wicked Statue|Flute Block|Drum Block
""".strip()))

CRAFTING_ADDITIONS = {
    "1.3": ("Wood Sign", "Stone Sign", "Garden Pot"),
    "1.4": ("Brick Floor", "Grass Starter", "Deluxe Scarecrow", "Mini-Jukebox", "Tree Fertilizer", "Tea Sapling", "Warp Totem: Desert"),
    "1.5": ("Rustic Plank Floor", "Stone Walkway Floor", "Fairy Dust", "Bug Steak", "Dark Sign", "Quality Bobber", "Stone Chest", "Monster Musk", "Mini-Obelisk", "Farm Computer", "Ostrich Incubator", "Geode Crusher", "Fiber Seeds", "Solar Panel", "Bone Mill", "Warp Totem: Island", "Thorns Ring", "Glowstone Ring", "Heavy Tapper", "Hopper", "Magic Bait", "Hyper Speed-Gro", "Deluxe Fertilizer", "Deluxe Retaining Soil", "Cookout Kit"),
    "1.6": ("Anvil", "Bait Maker", "Big Chest", "Big Stone Chest", "Blue Grass Starter", "Challenge Bait", "Dehydrator", "Deluxe Bait", "Deluxe Worm Bin", "Fish Smoker", "Heavy Furnace", "Mini-Forge", "Mushroom Log", "Mystic Tree Seed", "Sonar Bobber", "Statue Of Blessings", "Statue Of The Dwarf King", "Tent Kit", "Text Sign", "Treasure Totem"),
}

MUSEUM_ARTIFACTS = _pairs("""
96|Dwarf Scroll I
97|Dwarf Scroll II
98|Dwarf Scroll III
99|Dwarf Scroll IV
100|Chipped Amphora
101|Arrowhead
103|Ancient Doll
104|Elvish Jewelry
105|Chewing Stick
106|Ornamental Fan
107|Dinosaur Egg
108|Rare Disc
109|Ancient Sword
110|Rusty Spoon
111|Rusty Spur
112|Rusty Cog
113|Chicken Statue
114|Ancient Seed
115|Prehistoric Tool
116|Dried Starfish
117|Anchor
118|Glass Shards
119|Bone Flute
120|Prehistoric Handaxe
121|Dwarvish Helm
122|Dwarf Gadget
123|Ancient Drum
124|Golden Mask
125|Golden Relic
126|Strange Doll (Green)
127|Strange Doll (Yellow)
579|Prehistoric Scapula
580|Prehistoric Tibia
581|Prehistoric Skull
582|Skeletal Hand
583|Prehistoric Rib
584|Prehistoric Vertebra
585|Skeletal Tail
586|Nautilus Fossil
587|Amphibian Fossil
588|Palm Fossil
589|Trilobite
""")

MUSEUM_MINERALS = _pairs("""
60|Emerald
62|Aquamarine
64|Ruby
66|Amethyst
68|Topaz
70|Jade
72|Diamond
74|Prismatic Shard
80|Quartz
82|Fire Quartz
84|Frozen Tear
86|Earth Crystal
538|Alamite
539|Bixite
540|Baryte
541|Aerinite
542|Calcite
543|Dolomite
544|Esperite
545|Fluorapatite
546|Geminite
547|Helvite
548|Jamborite
549|Jagoite
550|Kyanite
551|Lunarite
552|Malachite
553|Neptunite
554|Lemon Stone
555|Nekoite
556|Orpiment
557|Petrified Slime
558|Thunder Egg
559|Pyrite
560|Ocean Stone
561|Ghost Crystal
562|Tigerseye
563|Jasper
564|Opal
565|Fire Opal
566|Celestine
567|Marble
568|Sandstone
569|Granite
570|Basalt
571|Limestone
572|Soapstone
573|Hematite
574|Mudstone
575|Obsidian
576|Slate
577|Fairy Stone
578|Star Shards
""")

MONSTER_GOALS = {
    "Slimes": 1000, "Void Spirits": 150, "Bats": 200, "Skeletons": 50, "Cave Insects": 80,
    "Duggies": 30, "Dust Sprites": 500, "Rock Crabs": 60, "Mummies": 100, "Pepper Rex": 50,
    "Serpents": 250, "Flame Spirits": 150,
}

MONSTER_CATEGORIES = {
    "Green Slime": "Slimes", "Frost Jelly": "Slimes", "Sludge": "Slimes", "Tiger Slime": "Slimes",
    "Shadow Brute": "Void Spirits", "Shadow Shaman": "Void Spirits", "Shadow Sniper": "Void Spirits",
    "Bat": "Bats", "Frost Bat": "Bats", "Lava Bat": "Bats", "Iridium Bat": "Bats",
    "Skeleton": "Skeletons", "Skeleton Mage": "Skeletons", "Bug": "Cave Insects", "Fly": "Cave Insects",
    "Grub": "Cave Insects", "Duggy": "Duggies", "Magma Duggy": "Duggies", "Dust Spirit": "Dust Sprites",
    "Rock Crab": "Rock Crabs", "Lava Crab": "Rock Crabs", "Iridium Crab": "Rock Crabs",
    "Mummy": "Mummies", "Pepper Rex": "Pepper Rex", "Serpent": "Serpents", "Royal Serpent": "Serpents",
    "Magma Sprite": "Flame Spirits", "Magma Sparker": "Flame Spirits",
}

BOOK_POWERS = (
    "Book_AnimalCatalogue", "Book_Artifact", "Book_Bombs", "Book_Crabbing", "Book_Defense", "Book_Diamonds",
    "Book_Friendship", "Book_Grass", "Book_Horse", "Book_Marlon", "Book_Mystery", "Book_PriceCatalogue",
    "Book_Roe", "Book_Speed", "Book_Speed2", "Book_Trash", "Book_Void", "Book_WildSeeds", "Book_Woodcutting",
)

ISLAND_UPGRADES = {
    "Island_FirstParrot": ("喂食雷欧的朋友", 1), "Island_Turtle": ("移开乌龟", 10),
    "Island_UpgradeHouse": ("岛屿农舍", 20), "Island_Resort": ("度假村", 20),
    "Island_UpgradeTrader": ("岛屿商人", 10), "Island_UpgradeBridge": ("挖掘场桥梁", 10),
    "Island_UpgradeParrotPlatform": ("鹦鹉特快站台", 10), "Island_UpgradeHouse_Mailbox": ("邮箱", 5),
    "Island_W_Obelisk": ("返回山谷方尖碑", 20), "Island_VolcanoBridge": ("火山入口桥梁", 5),
    "Island_VolcanoShortcutOut": ("火山出口捷径", 5),
}

DATABLE_NPCS = {
    "Abigail", "Alex", "Elliott", "Emily", "Haley", "Harvey",
    "Leah", "Maru", "Penny", "Sam", "Sebastian", "Shane",
}

PERFECTION_NPCS_PRE_15 = DATABLE_NPCS | {
    "Caroline", "Clint", "Demetrius", "Dwarf", "Evelyn", "George", "Gus", "Jas", "Jodi", "Kent",
    "Krobus", "Lewis", "Linus", "Marnie", "Pam", "Pierre", "Robin", "Sandy", "Vincent", "Willy", "Wizard",
}


def version_tuple(value: str) -> tuple[int, int, int]:
    numbers = [int(part) for part in re.findall(r"\d+", value)[:3]]
    return tuple((numbers + [0, 0, 0])[:3])  # type: ignore[return-value]


def crafting_recipes(version: str) -> tuple[str, ...]:
    recipes = list(CRAFTING_RECIPES_12)
    current = version_tuple(version)
    for minimum, additions in CRAFTING_ADDITIONS.items():
        if current >= version_tuple(minimum):
            recipes.extend(additions)
    return tuple(recipes)


def recipe_items_for_version(version: str) -> dict[str, str]:
    current = version_tuple(version)
    result = {key: value for key, value in COOKING_RECIPES.items()}
    if current < (1, 4, 0):
        for key in ("733", "253", "265"):
            result.pop(key, None)
    if current < (1, 5, 0):
        for key in ("903", "904", "905", "906", "907", "921"):
            result.pop(key, None)
    if current < (1, 6, 0):
        result.pop("MossSoup", None)
    return result


def fish_for_version(version: str) -> dict[str, str]:
    current = version_tuple(version)
    result = dict(FISH)
    if current < (1, 3, 0):
        for key in ("798", "799", "800"):
            result.pop(key, None)
    if current < (1, 4, 0):
        for key in ("267", "269"):
            result.pop(key, None)
    if current < (1, 5, 0):
        for key in ("836", "837", "838"):
            result.pop(key, None)
    if current < (1, 6, 0):
        for key in ("Goby", "CaveJelly", "RiverJelly", "SeaJelly", "372"):
            result.pop(key, None)
    return result


def shipping_for_version(version: str) -> dict[str, str]:
    current = version_tuple(version)
    result = dict(BASIC_SHIPPING)
    if current < (1, 4, 0):
        for key in ("807", "812", "445", "814", "815", "447", "614", "271"):
            result.pop(key, None)
    if current < (1, 5, 0):
        for key in ("91", "289", "829", "830", "832", "834", "848", "851", "881", "909", "910"):
            result.pop(key, None)
    if current < (1, 6, 0):
        for key in ("Moss", "MysticSyrup", "Raisins", "DriedFruit", "DriedMushrooms", "Carrot", "SummerSquash", "Broccoli", "Powdermelon", "SmokedFish"):
            result.pop(key, None)
    return result


def perfection_npcs_for_version(version: str) -> set[str]:
    result = set(PERFECTION_NPCS_PRE_15)
    if version_tuple(version) >= (1, 5, 0):
        result.add("Leo")
    return result


# A few Community Center requirements (notably hay) are not shippable and so
# do not occur in the shipping-oriented lists above.
BUNDLE_ITEM_NAMES = _pairs("""
178|Hay
""")

ITEM_NAMES = {**BASIC_SHIPPING, **FISH, **EXTENDED_FAMILY_FISH, **COOKING_RECIPES, **MUSEUM_ARTIFACTS, **MUSEUM_MINERALS, **BUNDLE_ITEM_NAMES}


# Golden walnut source IDs and award limits used by Stardew Valley 1.5+.
GOLDEN_WALNUT_SOURCES = (
    ('Bush_IslandEast_17_37', 1, '姜岛东部：灌木 [17, 37]', 'tracker'),
    ('Bush_IslandShrine_23_34', 1, '宝石鸟祭坛：灌木 [23, 34]', 'tracker'),
    ('Bush_IslandSouth_31_5', 1, '姜岛南部：灌木 [31, 5]', 'tracker'),
    ('Bush_IslandNorth_9_84', 1, '姜岛北部：灌木 [9, 84]', 'tracker'),
    ('Bush_IslandNorth_20_26', 1, '姜岛北部：灌木 [20, 26]', 'tracker'),
    ('Bush_IslandNorth_56_27', 1, '姜岛北部：灌木 [56, 27]', 'tracker'),
    ('Bush_IslandNorth_4_42', 1, '姜岛北部：灌木 [4, 42]', 'tracker'),
    ('Bush_IslandNorth_45_38', 1, '姜岛北部：灌木 [45, 38]', 'tracker'),
    ('Bush_IslandNorth_47_40', 1, '姜岛北部：灌木 [47, 40]', 'tracker'),
    ('Bush_IslandNorth_13_33', 1, '姜岛北部：灌木 [13, 33]', 'tracker'),
    ('Bush_IslandNorth_5_30', 1, '姜岛北部：灌木 [5, 30]', 'tracker'),
    ('Bush_Caldera_28_36', 1, '火山顶层：灌木 [28, 36]', 'tracker'),
    ('Bush_Caldera_9_34', 1, '火山顶层：灌木 [9, 34]', 'tracker'),
    ('Bush_CaptainRoom_2_4', 1, '沉船船舱：灌木 [2, 4]', 'tracker'),
    ('TreeNut', 1, '雷欧小屋的树', 'tracker'),
    ('Buried_IslandNorth_19_39', 1, '姜岛北部：挖掘 [19, 39]', 'tracker'),
    ('Buried_IslandNorth_19_13', 1, '姜岛北部：挖掘 [19, 13]', 'tracker'),
    ('Buried_IslandNorth_57_79', 1, '姜岛北部：挖掘 [57, 79]', 'tracker'),
    ('Buried_IslandNorth_54_21', 1, '姜岛北部：挖掘 [54, 21]', 'tracker'),
    ('Buried_IslandNorth_42_77', 1, '姜岛北部：挖掘 [42, 77]', 'tracker'),
    ('Buried_IslandNorth_62_54', 1, '姜岛北部：挖掘 [62, 54]', 'tracker'),
    ('Buried_IslandNorth_26_81', 1, '姜岛北部：挖掘 [26, 81]', 'tracker'),
    ('IslandLeftPlantRestored', 1, '调查植物数量（22）', 'tracker'),
    ('IslandRightPlantRestored', 1, '调查海星数量（18）', 'tracker'),
    ('IslandBatRestored', 1, '捐赠蝙蝠化石', 'tracker'),
    ('IslandFrogRestored', 1, '捐赠青蛙化石', 'tracker'),
    ('IslandCenterSkeletonRestored', 6, '捐赠大型动物化石', 'tracker'),
    ('IslandSnakeRestored', 3, '捐赠蛇化石', 'tracker'),
    ('Bush_IslandWest_104_3', 1, '姜岛西部：灌木 [104, 3]', 'tracker'),
    ('Bush_IslandWest_31_24', 1, '姜岛西部：灌木 [31, 24]', 'tracker'),
    ('Bush_IslandWest_38_56', 1, '姜岛西部：灌木 [38, 56]', 'tracker'),
    ('Bush_IslandWest_75_29', 1, '姜岛西部：灌木 [75, 29]', 'tracker'),
    ('Bush_IslandWest_64_30', 1, '姜岛西部：灌木 [64, 30]', 'tracker'),
    ('Bush_IslandWest_54_18', 1, '姜岛西部：灌木 [54, 18]', 'tracker'),
    ('Bush_IslandWest_25_30', 1, '姜岛西部：灌木 [25, 30]', 'tracker'),
    ('Bush_IslandWest_15_3', 1, '姜岛西部：灌木 [15, 3]', 'tracker'),
    ('Buried_IslandWest_21_81', 1, '姜岛西部：挖掘 [21, 81]', 'tracker'),
    ('Buried_IslandWest_62_76', 1, '姜岛西部：挖掘 [62, 76]', 'tracker'),
    ('Buried_IslandWest_39_24', 1, '姜岛西部：挖掘 [39, 24]', 'tracker'),
    ('Buried_IslandWest_88_14', 1, '姜岛西部：挖掘 [88, 14]', 'tracker'),
    ('Buried_IslandWest_43_74', 1, '姜岛西部：挖掘 [43, 74]', 'tracker'),
    ('Buried_IslandWest_30_75', 1, '姜岛西部：挖掘 [30, 75]', 'tracker'),
    ('IslandWestCavePuzzle', 3, '姜岛西部水晶洞穴', 'tracker'),
    ('SandDuggy', 1, '沙滩打地鼠', 'tracker'),
    ('TreeNutShot', 1, '姜岛北部弹弓树', 'tracker'),
    ('Mermaid', 5, '人鱼解谜', 'tracker'),
    ('Buried_IslandSouthEastCave_36_26', 1, '海盗洞穴：挖掘 [36, 26]', 'tracker'),
    ('Buried_IslandSouthEast_25_17', 1, '海湾：挖掘 [25, 17]', 'tracker'),
    ('StardropPool', 1, '海湾星形水池钓鱼', 'tracker'),
    ('BananaShrine', 3, '香蕉祭坛', 'tracker'),
    ('IslandGourmand1', 5, '美食蛙：甜瓜', 'tracker'),
    ('IslandGourmand2', 5, '美食蛙：小麦', 'tracker'),
    ('IslandGourmand3', 5, '美食蛙：大蒜', 'tracker'),
    ('IslandShrinePuzzle', 5, '宝石鸟祭坛', 'tracker'),
    ('Birdie', 5, '海盗的妻子任务', 'limited'),
    ('Darts', 3, '海盗飞镖', 'limited'),
    ('TigerSlimeNut', 1, '击杀老虎史莱姆', 'limited'),
    ('VolcanoNormalChest', 1, '火山普通宝箱', 'limited'),
    ('VolcanoRareChest', 1, '火山稀有宝箱', 'limited'),
    ('VolcanoBarrel', 5, '火山木桶', 'limited'),
    ('VolcanoMining', 5, '火山采矿', 'limited'),
    ('VolcanoMonsterDrop', 5, '火山杀怪', 'limited'),
    ('IslandFarming', 5, '姜岛收获作物', 'limited'),
    ('MusselStone', 5, '沙滩贻贝矿石', 'limited'),
    ('IslandFishing', 5, '姜岛钓鱼', 'limited'),
    ('Island_N_BuriedTreasureNut', 1, '日记 #10 宝藏', 'limited'),
    ('Island_W_BuriedTreasureNut', 1, '日记 #4 宝藏', 'limited'),
    ('Island_W_BuriedTreasureNut2', 1, '日记 #6 宝藏', 'limited'),
    ('GoldenCoconut', 1, '敲开金色椰子', 'coconut'),
)
