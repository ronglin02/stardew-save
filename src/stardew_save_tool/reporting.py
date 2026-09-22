"""Render normalized save data as Markdown, JSON, or self-contained HTML."""

from __future__ import annotations

from collections import Counter
import html
import json
import re
from typing import Any

from .data import ITEM_NAMES, MONEY_MILESTONES, ACHIEVEMENTS, MUSEUM_ARTIFACTS, MUSEUM_MINERALS, version_tuple
from .localization import bilingual


FERTILIZER_NAMES = {
    "368": "基础肥料", "369": "高级肥料", "370": "基础保湿土壤", "371": "高级保湿土壤",
    "465": "生长激素", "466": "高级生长激素", "918": "顶级肥料",
    "919": "顶级生长激素", "920": "顶级保湿土壤",
}


def _fertilizer_name(value: Any) -> str:
    key = str(value).removeprefix("(O)")
    return FERTILIZER_NAMES.get(key, f"未知/模组肥料（{value}）")


def _cell(value: Any) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, bool):
        return "是" if value else "否"
    return str(value).replace("|", "\\|").replace("\n", "<br>")


def _pct(part: int | float, total: int | float) -> str:
    return f"{(100 * part / total):.1f}%" if total else "—"


def _duration(minutes: int) -> str:
    hours, minute = divmod(minutes, 60)
    return f"{hours:,} 小时 {minute} 分钟" if hours else f"{minute} 分钟"


def _compact(value: Any) -> str:
    if value in (None, "", [], {}):
        return ""
    if isinstance(value, dict):
        localized = {key: _localized_value(nested) for key, nested in value.items()}
        return json.dumps(localized, ensure_ascii=False, separators=(",", ":"))
    if isinstance(value, list):
        return json.dumps([_localized_value(nested) for nested in value], ensure_ascii=False, separators=(",", ":"))
    return str(bilingual(value))


def _localized_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _localized_value(nested) for key, nested in value.items()}
    if isinstance(value, list):
        return [_localized_value(nested) for nested in value]
    return bilingual(value)


def _bi(value: Any) -> Any:
    return bilingual(value)


def _item_name(item: dict[str, Any]) -> Any:
    return _bi(item.get("name", ""))


def _item_extra(item: dict[str, Any]) -> str:
    labels = {
        "price": "价格", "edibility": "可食性", "upgrade_level": "升级", "uses": "次数",
        "minimum_damage": "最低伤害", "maximum_damage": "最高伤害", "speed": "速度",
        "defense": "防御", "critical_chance": "暴击率", "clothes_type": "服装类型",
        "dyeable": "可染色", "chest_type": "箱型", "fridge": "冰箱", "player_chest": "玩家箱",
    }
    parts = [f"{label}={_compact(item[key])}" for key, label in labels.items() if key in item]
    if item.get("enchantments"):
        parts.append("附魔=" + "、".join(str(_bi(row.get("type", ""))) for row in item["enchantments"]))
    if item.get("attachments"):
        parts.append("附件=" + "、".join(str(_item_name(row)) for row in item["attachments"]))
    return "；".join(parts)


class MarkdownReport:
    def __init__(self, document: dict[str, Any], detail: str = "summary") -> None:
        self.doc = document
        self.detail = detail
        self.lines: list[str] = []

    def line(self, value: str = "") -> None:
        self.lines.append(value)

    def heading(self, level: int, title: str) -> None:
        self.line(f"{'#' * level} {title}")
        self.line()

    def table(self, headers: list[str], rows: list[list[Any]]) -> None:
        self.line("| " + " | ".join(_cell(value) for value in headers) + " |")
        self.line("| " + " | ".join("---" for _ in headers) + " |")
        if rows:
            for row in rows:
                self.line("| " + " | ".join(_cell(value) for value in row) + " |")
        else:
            self.line("| " + " | ".join(["—"] + [""] * (len(headers) - 1)) + " |")
        self.line()

    def bullets(self, values: list[str], empty: str = "无") -> None:
        if values:
            for value in values:
                self.line(f"- {value}")
        else:
            self.line(f"- {empty}")
        self.line()

    def render(self) -> str:
        if self.detail == "summary":
            return self._render_planning_report()

        save = self.doc["save"]
        meta = self.doc["metadata"]
        date = save["date"]
        report_label = "详细报告" if self.detail == "full" else "报告"
        self.heading(1, f"星露谷物语双语中文存档{report_label}：{save['farm_name']} 农场")
        self.line(f"> 生成时间：{self.doc['generated_at']}  ")
        self.line(f"> 数据结构版本：{self.doc['schema_version']}  ")
        self.line(f"> 报告级别：{'详细' if self.detail == 'full' else '摘要'}")
        self.line()
        self.line("本报告完全在本机离线读取存档；它不会修改存档。`—` 表示存档未提供该值或该字段不适用。")
        self.line()

        self.heading(2, "目录")
        self.bullets([
            "[存档总览](#存档总览)", "[玩家总览](#玩家总览)", "[完美度估算](#完美度估算)",
            "[里程碑与系统进度](#里程碑与系统进度)",
            "[玩家详细信息](#玩家详细信息)", "[农场与世界](#农场与世界)",
            "[特别订单与团队共享](#特别订单与团队共享)", "[世界参数与游戏设置](#世界参数与游戏设置)",
            "[博物馆与收集](#博物馆与收集)", "[XML 与兼容性诊断](#xml-与兼容性诊断)",
        ])

        self.heading(2, "存档总览")
        self.table(["项目", "值"], [
            ["农场", save["farm_name"]], ["农场类型", _bi(save["farm_type"])],
            ["游戏日期", f"第 {date['year']} 年 {date['season_zh']} 第 {date['day']} 日"],
            ["累计天数", f"{date['days_played']:,}"], ["游戏时间", f"{save['time_of_day']:04d}"],
            ["实际游玩时间", _duration(save["play_time_minutes"])],
            ["游戏版本", f"{save['game_version']} {save['game_version_label']}".strip()],
            ["玩家数", save["player_count"]], ["独立钱包", save["separate_wallets"]],
            ["当前天气", "雨" if save["weather"]["raining"] else "晴/其他"],
            ["每日运气", save["weather"]["daily_luck"]], ["存档压缩", meta["compression"]],
            ["原文件大小", f"{meta['source_bytes']:,} 字节"], ["XML 大小", f"{meta['xml_bytes']:,} 字节"],
            ["来源", meta["source"]], ["SHA-256", meta["sha256"]],
        ])
        if self.doc["warnings"]:
            self.heading(3, "警告")
            self.bullets([f"⚠️ {value}" for value in self.doc["warnings"]])

        self.heading(2, "玩家总览")
        overview = []
        for player in self.doc["players"]:
            identity, vitals = player["identity"], player["vitals"]
            overview.append([
                identity["name"], "主机" if identity["role"] == "host" else "联机农场工",
                f"{vitals['money']:,}g", f"{vitals['total_money_earned']:,}g",
                vitals["deepest_mine_level"], _bi(identity["spouse"]), player["inventory"]["used_slots"],
                len(player["achievements"]),
            ])
        self.table(["玩家", "身份", "当前金钱", "累计收入", "矿井最深层", "配偶", "背包已用", "成就数"], overview)

        self._perfection()
        self._progress()
        self.heading(2, "玩家详细信息")
        for index, player in enumerate(self.doc["players"], 1):
            self._player(index, player)
        self._world()
        self._team()
        self._world_parameters()
        self._museum()
        self._diagnostics()
        self.heading(2, "说明与限制")
        self.bullets([
            "工具按 Stardew Valley 原生 XML 字段解析；未知 ID、模组物品和模组统计不会被当作错误。",
            "基础游戏清单来自 Stardew Checkup 的 1.6 数据并重构为独立 Python 数据表；游戏后续更新可能增加项目。",
            "完美度为透明的离线估算，报告会明确标记非精确分项；请以齐先生核桃房内显示为最终依据。",
            "报告包含玩家名、农场名、路径、多人 ID 等隐私信息；分享前建议使用 `--redact` 重新生成。",
            "读取过程不会写入或修复存档。操作存档前仍建议备份整个存档目录。",
        ])
        return "\n".join(self.lines).rstrip() + "\n"

    def _render_planning_report(self) -> str:
        """Render the bounded default report used as planning context.

        The JSON document remains lossless and ``--full`` exposes the complete
        audit-style Markdown/HTML report.  The default report intentionally
        keeps only decision-relevant progress, inventories, farm state, crop
        status, and equipment placement.
        """

        save = self.doc["save"]
        date = save["date"]
        host = self.doc["players"][0] if self.doc["players"] else None
        self.heading(1, f"星露谷物语精简规划报告：{save['farm_name']} 农场")
        self.line(f"> 生成时间：{self.doc['generated_at']}  ")
        self.line(f"> 数据结构版本：{self.doc['schema_version']}；报告级别：精简（规划上下文）")
        self.line()
        self.line("此版保留日程与完美度规划需要的状态、当前作物状态和生产/灌溉设备坐标；`--full` 可导出完整审计数据。")
        self.line()
        self.heading(2, "目录")
        self.bullets([
            "[当前状态](#当前状态)", "[完美度估算](#完美度估算)", "[里程碑与系统进度](#里程碑与系统进度)",
            "[玩家规划信息](#玩家规划信息)", "[收集与配方目标](#收集与配方目标)",
            "[全收集与成就检查](#全收集与成就检查)", "[农场运营与库存](#农场运营与库存)", "[特别订单](#特别订单)",
        ])
        self.heading(2, "当前状态")
        status_rows: list[list[Any]] = [
            ["农场 / 类型", f"{save['farm_name']} / {_bi(save['farm_type'])}"],
            ["日期", f"第 {date['year']} 年 {date['season_zh']} 第 {date['day']} 日，{save['time_of_day']:04d}"],
            ["天气 / 每日运气", f"{'雨' if save['weather']['raining'] else '晴/其他'} / {save['weather']['daily_luck']}"],
            ["游戏版本", f"{save['game_version']} {save['game_version_label']}".strip()],
        ]
        if host:
            vitals = host["vitals"]
            status_rows.extend([
                ["当前 / 累计收入", f"{vitals['money']:,}g / {vitals['total_money_earned']:,}g"],
                ["体力 / 生命", f"{vitals['stamina']}/{vitals['max_stamina']}；{vitals['health']}/{vitals['max_health']}"],
                ["房屋 / 矿井", f"升级 {vitals['house_upgrade_level']} / 最深 {vitals['deepest_mine_level']}"],
            ])
        self.table(["项目", "值"], status_rows)
        self._perfection()
        self._progress()
        self._planning_players()
        self._planning_collections()
        self._planning_completion()
        self._planning_farm()
        self._planning_orders()
        self.heading(2, "使用边界")
        self.bullets([
            "已省略邮件、事件、原始统计、游戏设置、世界状态 ID、NPC 名册、装饰物的逐格坐标。",
            "如需程序级完整数据，请导出 `.json`；如需日程规划，直接把本报告作为上下文即可。",
        ])
        return "\n".join(self.lines).rstrip() + "\n"

    def _planning_players(self) -> None:
        self.heading(2, "玩家规划信息")
        for index, player in enumerate(self.doc["players"], 1):
            identity, vitals = player["identity"], player["vitals"]
            self.heading(3, f"{index}. {identity['name']}")
            self.table(["项目", "值"], [
                ["身份", "主机" if identity["role"] == "host" else "联机农场工"],
                ["配偶 / 房屋", f"{_bi(identity['spouse']) or '无'} / 升级 {vitals['house_upgrade_level']}"],
                ["齐钻 / 矿井", f"{vitals['qi_gems']} / {vitals['deepest_mine_level']}"],
                ["背包", f"{player['inventory']['used_slots']}/{player['inventory']['slot_count']} 槽"],
            ])
            self.heading(4, "技能、精通与装备")
            self.table(["技能", "等级", "经验", "距 10 级"], [
                [_bi(row["name"]), row["calculated_level"], f"{row['xp']:,}", f"{row['xp_to_level_10']:,}"]
                for row in player["skills"]
            ])
            self.line(f"精通经验：**{player['mastery']['xp']:,}**；已领精通：**{player['mastery']['perk_count']}/5**；职业：" +
                      ("、".join(str(_bi(row["name"])) for row in player["professions"]) or "无"))
            self.line()
            equipment_rows: list[list[Any]] = []
            for slot, value in player["equipment"].items():
                for item in value if isinstance(value, list) else [value]:
                    equipment_rows.append([slot, _item_name(item), _item_extra(item)])
            self.table(["装备栏", "物品", "关键属性"], equipment_rows)

            self.heading(4, "当前背包")
            self.table(["物品", "数量", "品质", "关键属性"], [
                [_item_name(item), item["stack"], item["quality"], _item_extra(item)]
                for item in player["inventory"]["items"]
            ])

            self.heading(4, "星之果实、钥匙与怪物目标")
            drops, powers, monsters = player["stardrops"], player["powers"], player["monsters"]
            self.table(["项目", "进度 / 状态"], [
                ["星之果实", f"{drops['marker_count']}/7；缺少：" + "、".join(row["description"] for row in drops["missing"])],
                ["关键能力", "、".join(name for name, owned in (
                    ("放大镜", powers["has_magnifying_glass"]), ("生锈钥匙", powers["has_rusty_key"]),
                    ("头骨钥匙", powers["has_skull_key"]), ("齐先生会员卡", powers["has_club_card"]),
                    ("黑暗护身符", powers["has_dark_talisman"]), ("魔法墨水", powers["has_magic_ink"]),
                ) if owned) or "无"],
            ])
            self.table(["怪物目标", "当前/目标", "还差"], [
                [_bi(row["name"]), f"{row['count']}/{row['target']}", row["remaining"]]
                for row in monsters["goals"] if not row["complete"]
            ])

            self.heading(4, "社交与当前任务")
            self.table(["NPC", "心数", "本周礼物", "今日交谈"], [
                [_bi(row["name"]), row["hearts"], row["gifts_this_week"], row["talked_today"]]
                for row in player["friendships"]
            ])
            self.table(["任务", "目标", "进度", "剩余天数", "奖励"], [
                [row["title"], _bi(row.get("target", "") or row.get("monster_name", "")),
                 f"{row.get('number_killed', row.get('requested_count', '—'))}/{row.get('number_to_kill', '—')}",
                 row["days_left"], row.get("reward_description", "") or f"{row['money_reward']}g"]
                for row in player["quests"] if not row["completed"]
            ])

    def _planning_collections(self) -> None:
        self.heading(2, "收集与配方目标")
        rows: list[list[Any]] = []
        for player in self.doc["players"]:
            recipes, collections = player["recipes"], player["collections"]
            cooking, crafting = recipes["cooking"], recipes["crafting"]
            fishing, shipping = collections["fishing_summary"], collections["shipping_summary"]
            player_name = player["identity"]["name"]
            rows.extend([
                [player_name, "烹饪", cooking["base_cooked_count"], cooking["base_total"], cooking["base_total"] - cooking["base_cooked_count"]],
                [player_name, "制作", crafting["base_crafted_count"], crafting["base_total"], crafting["base_total"] - crafting["base_crafted_count"]],
                [player_name, "基础钓鱼", fishing["base_caught"], fishing["base_total"], fishing["base_total"] - fishing["base_caught"]],
                [player_name, "基础出货", shipping["base_shipped"], shipping["base_total"], shipping["base_total"] - shipping["base_shipped"]],
            ])
        museum = self.doc["world"]["museum"]
        rows.append(["全局", "博物馆", museum["donated_count"], museum["base_total"], museum["base_total"] - museum["donated_count"]])
        self.table(["玩家", "目标", "当前", "总数", "未完成"], rows)

        self.heading(3, "未完成收集包")
        rows: list[list[Any]] = []
        for bundle in self.doc["world"]["bundles"]:
            if bundle["complete"]:
                continue
            remaining = max(0, bundle.get("required_slots", bundle["slots"]) - bundle["completed_slots"])
            missing = [item for item in bundle.get("items", []) if not item["donated"]]
            item_text = "、".join(self._planning_bundle_item(item) for item in missing)
            if len(missing) > remaining:
                item_text = f"还需任选 {remaining} 项：{item_text}"
            rows.append([
                _bi(bundle.get("room", "")), bundle.get("localized_name") or _bi(bundle.get("name", "")),
                f"{bundle['completed_slots']}/{bundle['required_slots']}", item_text or "存档未提供物品定义",
            ])
        self.table(["房间", "收集包", "进度", "待补物品"], rows)

    def _planning_completion(self) -> None:
        self.heading(2, "全收集与成就检查")
        world = self.doc["world"]
        walnuts = world["golden_walnuts"]
        self.heading(3, "金色核桃")
        self.table(["累计收集", "还差", "当前持有", "使用金色鹦鹉"], [[
            f"{walnuts['found']}/130", max(0, 130 - walnuts["found"]),
            walnuts["currently_held"], walnuts["joja_parrot_used"],
        ]])
        self.line("累计收集用于完美度；花费核桃不会降低此进度。")
        self.line()
        self.table(["尚未收齐的核桃来源", "已收集", "总数", "还差"], [
            [row["name"], row["found"], row["total"], row["remaining"]]
            for row in walnuts["sources"] if row["remaining"]
        ])
        if sum(row["found"] for row in walnuts["sources"]) != walnuts["found"]:
            self.line("核桃来源标记合计与累计计数不一致；完美度使用游戏累计计数，来源清单供逐项核对。")
            self.line()
        self.heading(3, "博物馆待捐赠")
        self.bullets([str(_bi(row["name"])) for row in world["museum"]["missing"]] or ["已全部捐赠"])
        for player in self.doc["players"]:
            self.heading(3, player["identity"]["name"] + "：收集检查")
            notes, powers = player["notes"], player["powers"]
            self.table(["项目", "进度", "尚缺内容"], [
                ["秘密纸条", f"{len(notes['secret_seen'])}/{notes['secret_total']}", "、".join(map(str, notes["secret_missing"])) or "无"],
                ["日记残页", f"{len(notes['journal_seen'])}/{notes['journal_total']}", "、".join(str(n - 1000) for n in notes["journal_missing"]) or "无"],
                ["能力书", f"{len(powers['books_read'])}/{powers['books_total']}", "、".join(str(_bi(n)) for n in powers["books_missing"]) or "无"],
            ])
            self.table(["特殊物品 / 能力", "已获得"], [[label, powers[key]] for key, label in (
                ("has_magnifying_glass", "放大镜"), ("has_rusty_key", "生锈钥匙"), ("has_skull_key", "头骨钥匙"),
                ("has_club_card", "会员卡"), ("has_dark_talisman", "黑暗护身符"),
                ("has_magic_ink", "魔法墨水"), ("has_special_charm", "特殊魅力"),
            )])
            self.heading(4, "配方、钓鱼与基础出货缺口")
            recipes, collections = player["recipes"], player["collections"]
            self.table(["目标", "缺少内容"], [
                ["尚未学会的菜谱", "、".join(str(_bi(n)) for n in recipes["cooking"]["missing_known"]) or "无"],
                ["尚未烹饪", "、".join(str(_bi(n)) for n in recipes["cooking"]["missing_cooked"]) or "无"],
                ["尚未学会的制造配方", "、".join(str(_bi(n)) for n in recipes["crafting"]["missing_known"]) or "无"],
                ["尚未制造", "、".join(str(_bi(n)) for n in recipes["crafting"]["missing_crafted"]) or "无"],
                ["尚未钓获", "、".join(str(_bi(n["name"])) for n in collections["fishing_summary"]["missing"]) or "无"],
                ["尚未出货的基本物品", "、".join(str(_bi(n["name"])) for n in collections["shipping_summary"]["missing"]) or "无"],
            ])
            self._planning_note_rewards(player)
            if version_tuple(self.doc["save"]["game_version"]) >= (1, 6, 0):
                varieties = sum(row["count"] > 0 for row in player["collections"]["fish_caught"].values())
                self.line(f"浮标样式：{min(39, 1 + varieties // 2)}/39；还需捕获 {max(0, 76 - varieties)} 种不同的钓获物。含鱼王二代等，不等同于完美度鱼类目录。")
                self.line()
            self.heading(4, "农作物运送")
            crops = player["collections"]["crop_shipping"]
            best = crops["monoculture_best"]
            self.line(f"混合栽培：{crops['polyculture_completed']}/{crops['polyculture_total']} 种达到 15 份；"
                      f"单一栽培：最多出货 {_bi(best['name'])} {best['count']} 份，还差 {max(0, 300 - best['count'])} 份达到 300。")
            self.line()
            self.table(["尚未达标的农作物", "已出货", "还需出货"], [
                [_bi(row["name"]), row["count"], row["remaining"]] for row in crops["crops"] if row["remaining"]
            ])
            for key, catalog, label in (("artifacts_found", MUSEUM_ARTIFACTS, "古物发现"), ("minerals_found", MUSEUM_MINERALS, "矿物发现")):
                found = {key for key, row in player["collections"][key].items() if row["count"] > 0}
                self.heading(4, label)
                self.line(f"{len(found & catalog.keys())}/{len(catalog)}；缺少：" + ("、".join(str(_bi(name)) for key, name in catalog.items() if key not in found) or "无"))
                self.line()
            self.heading(4, "收入与任务里程碑")
            earned_money = player["vitals"]["total_money_earned"]
            quests = player["stats"].get("questsCompleted", player["stats"].get("QuestsCompleted", 0))
            self.table(["目标", "当前", "还差"], [
                *[[_bi(name), f"{earned_money:,}/{target:,}g", max(0, target - earned_money)] for target, name in MONEY_MILESTONES],
                ["听差：10 个需要帮助任务", quests, max(0, 10 - quests)],
                ["帮了大忙：40 个需要帮助任务", quests, max(0, 40 - quests)],
            ])
            self.line("农场孩子：" + ("、".join(row["name"] for row in world["children"]) or "无") + "；浪漫满屋要求该玩家结婚并养育两个孩子（多人存档请按家庭核对）。")
            self.line()
            self.heading(4, "成就记录与街机")
            earned = {row["id"] for row in player["achievements"]}
            catalog = {key: name for key, name in ACHIEVEMENTS.items()
                       if key < 35 or version_tuple(self.doc["save"]["game_version"]) >= (1, 6, 0)}
            self.line(f"存档成就记录：{len(earned & catalog.keys())}/{len(catalog)}。未记录不等于当前条件未达成；平台成就以平台为准。")
            self.line()
            self.bullets([str(_bi(name)) + "：未记录" for key, name in catalog.items() if key not in earned] or ["存档内成就均已记录"])
            arcade = player["arcade"]
            self.table(["街机", "通关", "当前关卡"], [
                ["草原之王", arcade["prairie_king_beaten"], arcade["jotpk_stage"] or "无存档"],
                ["祝尼魔矿车", arcade["junimo_kart_beaten"], "—"],
            ])

    def _planning_note_rewards(self, player: dict[str, Any]) -> None:
        self.heading(4, "纸条与日记奖励（与阅读进度分别统计）")
        mail, events = set(player["mail_received"]), set(player["events_seen"])
        flags = {13: ("junimoPlush", "祝尼魔毛绒玩具"), 15: ("gotPearl", "美人鱼珍珠"),
                 16: ("SecretNote16_done", "铁路宝藏"), 17: ("SecretNote17_done", "河边宝藏"),
                 18: ("SecretNote18_done", "沙漠宝藏"), 19: ("SecretNote19_done", "刘易斯雕像"),
                 20: ("SecretNote20_done", "特殊魅力"), 21: ("secretNote21_done", "灌木秘密"),
                 22: ("TH_Tunnel", "神秘的齐先生任务已开启"), 25: ("carolinesNecklace", "华丽的项链")}
        rows = [[f"秘密纸条 #{n}", label, "已记录" if flag in mail else "未记录"]
                for n, (flag, label) in flags.items() if n <= player["notes"]["secret_total"]]
        rows.append(["秘密纸条 #23", "熊的知识", "已记录" if "2120303" in events else "未记录"])
        rows.append(["秘密纸条 #14", "石祝尼魔", "需核对实物（无永久领取标记）" if "JojaMember" not in mail else "Joja 路线不适用"])
        for n, flag in ((4, "Island_W_BuriedTreasure"), (6, "Island_W_BuriedTreasure2"), (10, "Island_N_BuriedTreasure")):
            rows.append([f"日记残页 #{n}", "埋藏宝藏", "已记录" if flag in mail else "未记录"])
        rows.append(["日记残页 #9", "美人鱼解谜", "已记录" if "Mermaid" in self.doc["world"]["golden_walnuts"]["tracker_markers"] else "未记录"])
        self.table(["来源", "奖励 / 目标", "领取状态"], rows)

    def _planning_bundle_item(self, item: dict[str, Any]) -> str:
        if item.get("id") == "-1":
            return f"{item.get('amount', 0):,}g"
        quality = {1: "银星", 2: "金星", 4: "铱星"}.get(item.get("quality", 0), "")
        suffix = f"（{quality}）" if quality else ""
        return f"{_bi(item.get('name', ''))} ×{item.get('amount', 1)}{suffix}"

    def _planning_farm(self) -> None:
        world = self.doc["world"]
        self.heading(2, "农场运营与库存")
        self.heading(3, "建筑与动物")
        self.table(["建筑", "坐标", "入住/容量", "施工/升级", "专属状态"], [
            [_bi(row["type"]), row["tile"], f"{row['current_occupants']}/{row['max_occupants']}",
             f"{row['construction_days_left']}/{row.get('upgrade_days_left', 0)}", self._planning_building_special(row)]
            for row in world["buildings"]
        ])
        unique_animals = list({row["id"]: row for row in world["animals"] + world["pets"] if row.get("id")}.values())
        self.table(["名称", "类型", "好感", "快乐", "饱食", "当前产物"], [
            [row["name"], _bi(row["type"]), row["friendship"], row["happiness"], row["fullness"],
             _bi(ITEM_NAMES.get(str(row["current_produce"]), row["current_produce"]))]
            for row in unique_animals
        ])

        relevant_locations = world["locations"]
        self.heading(3, "作物、果树与生产机器")
        crop_rows: list[list[Any]] = []
        machine_rows: list[list[Any]] = []
        for location in relevant_locations:
            grouped_crops: dict[str, list[dict[str, Any]]] = {}
            for crop in location.get("crops", []):
                grouped_crops.setdefault(crop["harvest_name"], []).append(crop)
            crop_rows.extend([
                [_bi(location.get("display_name", location["name"])), _bi(name), len(rows), sum(bool(row.get("fully_grown")) for row in rows), sum(bool(row.get("dead")) for row in rows)]
                for name, rows in sorted(grouped_crops.items())
            ])
            grouped_machines = Counter(_item_name(row) for row in location.get("machines", []))
            for name, count in sorted(grouped_machines.items(), key=lambda row: str(row[0])):
                machines = [row for row in location.get("machines", []) if _item_name(row) == name]
                machine_rows.append([
                    _bi(location.get("display_name", location["name"])), name, count,
                    sum(bool(row.get("ready_for_harvest")) for row in machines),
                    sum(bool(row.get("held_object")) and not row.get("ready_for_harvest") for row in machines),
                ])
        self.table(["地点", "作物", "数量", "成熟", "死亡"], crop_rows)
        self.table(["地点", "机器", "数量", "可收取", "加工中"], machine_rows)

        self.heading(3, "当前作物状态")
        self.table(["地点", "作物", "数量", "生长状态", "土壤 / 肥料", "种植区域"], self._planning_crop_rows(relevant_locations))

        self.heading(3, "已施肥耕地")
        fertilized_rows: list[list[Any]] = []
        for location in relevant_locations:
            patches = [row for row in location.get("soil_patches", [])
                       if row.get("fertilizer") not in (None, "", "0", "(O)0")]
            if not patches:
                continue
            crop_tiles = {tuple(row["tile"]): row["harvest_name"] for row in location.get("crops", [])}
            grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
            for patch in patches:
                key = (str(patch.get("fertilizer")), crop_tiles.get(tuple(patch["tile"]), "空耕地"))
                grouped.setdefault(key, []).append(patch)
            for (fertilizer, crop), rows in sorted(grouped.items()):
                fertilized_rows.append([
                    _bi(location.get("display_name", location["name"])), _fertilizer_name(fertilizer),
                    _bi(crop), len(rows), "、".join(str(row["tile"]) for row in rows),
                ])
        self.table(["地点", "肥料", "种植情况", "格数", "坐标"], fertilized_rows or [["—", "未发现已记录的肥料", "—", 0, "—"]])

        self.heading(3, "设备放置情况")
        self.line("含生产机器、洒水器、避雷针、乌鸦稻草人和采集器；箱子位置与内容见下一节。坐标为游戏地图格坐标。")
        self.line()
        equipment_locations = world["locations"]
        self.table(["地点", "设备", "数量", "坐标", "状态"], self._planning_equipment_rows(equipment_locations))

        self.heading(3, "各地点箱子与库存")
        chest_rows: list[list[Any]] = []
        for location in relevant_locations:
            for chest in location.get("chests", []):
                chest_rows.append([
                    _bi(location.get("display_name", location["name"])), chest.get("tile", ""), chest["item_count"], self._planning_chest_contents(chest["items"]),
                ])
        self.table(["地点", "坐标", "物品种类", "内容（已合并同类堆叠）"], chest_rows)

    def _planning_crop_rows(self, locations: list[dict[str, Any]]) -> list[list[Any]]:
        """Group same-state crops so the default report remains usable as LLM context."""

        groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
        for location in locations:
            for crop in location.get("crops", []):
                key = (
                    location.get("display_name", location["name"]), crop.get("harvest_name", ""), crop.get("current_phase"),
                    crop.get("day_of_current_phase"), crop.get("fully_grown", False),
                    crop.get("dead", False), crop.get("soil_state"), crop.get("fertilizer", ""),
                    tuple(crop.get("phase_days", [])),
                )
                groups.setdefault(key, []).append(crop)

        rows: list[list[Any]] = []
        for key, crops in sorted(groups.items(), key=lambda row: (str(row[0][0]), str(row[0][1]), row[0][2] or -1)):
            location, name, phase, day, fully_grown, dead, soil_state, fertilizer, phase_days = key
            rows.append([
                _bi(location), _bi(name), len(crops),
                self._planning_crop_status(phase, day, fully_grown, dead, list(phase_days)),
                self._planning_soil_status(soil_state, fertilizer), self._planning_tile_span(crops),
            ])
        return rows

    @staticmethod
    def _planning_crop_status(
        phase: Any, day: Any, fully_grown: bool, dead: bool, phase_days: list[Any],
    ) -> str:
        if dead:
            return "已枯死"
        if fully_grown:
            return "可收获"
        if phase is None:
            return "生长中（阶段信息未记录）"
        phase_total = len(phase_days)
        phase_length = phase_days[phase] if isinstance(phase, int) and 0 <= phase < phase_total else None
        phase_text = f"第 {phase + 1}/{phase_total} 阶段" if isinstance(phase, int) and phase_total else f"阶段 {phase}"
        if isinstance(day, int) and isinstance(phase_length, int) and phase_length > 0:
            phase_text += f"，阶段内第 {day + 1}/{phase_length} 天"
        elif isinstance(day, int):
            phase_text += f"，阶段内第 {day + 1} 天"
        return "生长中（" + phase_text + "）"

    @staticmethod
    def _planning_soil_status(soil_state: Any, fertilizer: Any) -> str:
        parts = [f"土壤状态 {soil_state}" if soil_state not in (None, "") else "土壤状态未记录"]
        if fertilizer not in (None, "", "0", "(O)0"):
            parts.append(_fertilizer_name(fertilizer))
        return "；".join(parts)

    @staticmethod
    def _planning_tile_span(rows: list[dict[str, Any]]) -> str:
        tiles = [row.get("tile", []) for row in rows]
        valid = [tile for tile in tiles if isinstance(tile, list) and len(tile) >= 2]
        if not valid:
            return "—"
        xs, ys = [tile[0] for tile in valid], [tile[1] for tile in valid]
        sample = "、".join(f"[{tile[0]}, {tile[1]}]" for tile in valid[:4])
        suffix = "等" if len(valid) > 4 else ""
        return f"x={min(xs)}–{max(xs)}，y={min(ys)}–{max(ys)}；示例 {sample}{suffix}"

    def _planning_equipment_rows(self, locations: list[dict[str, Any]]) -> list[list[Any]]:
        """List placed operational equipment, including non-big-craftable sprinklers."""

        sprinkler_names = {"Sprinkler", "Quality Sprinkler", "Iridium Sprinkler"}
        groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for location in locations:
            for item in location.get("objects", []):
                if item.get("name") == "Chest":
                    continue
                if not item.get("big_craftable") and item.get("name") not in sprinkler_names:
                    continue
                groups.setdefault((location.get("display_name", location["name"]), item.get("name", "")), []).append(item)

        rows: list[list[Any]] = []
        for (location, name), items in sorted(groups.items(), key=lambda row: (str(row[0][0]), str(row[0][1]))):
            ordered = sorted(items, key=lambda item: tuple(reversed(item.get("tile", []))))
            coordinates = "、".join(
                f"[{item['tile'][0]}, {item['tile'][1]}]"
                for item in ordered if len(item.get("tile", [])) >= 2
            ) or "—"
            ready = sum(bool(item.get("ready_for_harvest")) for item in items)
            processing = [item for item in items if item.get("held_object") and not item.get("ready_for_harvest")]
            states: list[str] = []
            if ready:
                states.append(f"可收取 {ready}")
            if processing:
                products = Counter(str(_item_name(item["held_object"])) for item in processing)
                states.append("加工中 " + "、".join(f"{product} ×{count}" for product, count in sorted(products.items())))
            rows.append([_bi(location), _bi(name), len(items), coordinates, "；".join(states) or "空闲/无产物"])
        return rows

    def _planning_building_special(self, building: dict[str, Any]) -> str:
        special = building.get("special") or {}
        if not special:
            return ""
        if building.get("type") == "Fish Pond":
            fish = _bi(special.get("fish_name", ""))
            needed = _item_name(special.get("needed_item", {}))
            output = _item_name(special.get("output", {}))
            parts = [f"鱼种={fish}" if fish else ""]
            if needed:
                parts.append(f"需求={needed}")
            if output:
                parts.append(f"产物={output}")
            return "；".join(parts)
        if "watered" in special:
            return f"已加水={_cell(special['watered'])}"
        return "；".join(f"{key}={_compact(value)}" for key, value in special.items() if key not in {"pet_guid", "horse_id"})

    def _planning_chest_contents(self, items: list[dict[str, Any]]) -> str:
        grouped: dict[tuple[str, int], int] = {}
        for item in items:
            key = (str(_item_name(item)), item.get("quality", 0))
            grouped[key] = grouped.get(key, 0) + item.get("stack", 0)
        parts = []
        quality_labels = {1: "银", 2: "金", 4: "铱"}
        for (name, quality), count in sorted(grouped.items(), key=lambda row: row[0][0]):
            label = f"{name} ×{count}"
            if quality in quality_labels:
                label += f"（{quality_labels[quality]}）"
            parts.append(label)
        return "、".join(parts)

    def _planning_orders(self) -> None:
        world = self.doc["world"]
        team = world.get("team", {})
        self.heading(2, "特别订单")
        rows: list[list[Any]] = []
        for category, orders in (("进行中", team.get("active_special_orders", [])), ("可接取", team.get("available_special_orders", []))):
            for order in orders:
                objectives = "；".join(
                    f"{row.get('current_count', 0)}/{row.get('max_count', 0)} {_bi(row.get('drop_box_location', ''))}".strip()
                    for row in order.get("objectives", [])
                )
                rewards = "；".join(
                    str(row.get("amount") or row.get("gem_amount") or row.get("friendship_amount") or row.get("mail") or "")
                    for row in order.get("rewards", [])
                )
                rows.append([
                    category, order.get("name") or order.get("key", ""), _bi(order.get("requester", "")),
                    _bi(order.get("duration", "")), order.get("due_date", ""), objectives, rewards,
                ])
        self.table(["类别", "订单", "委托人", "期限", "截止日值", "目标", "奖励"], rows)

    def _perfection(self) -> None:
        self.heading(2, "完美度估算")
        perfection = self.doc["perfection"]
        if not perfection["available"]:
            self.line(perfection["reason"])
            self.line()
            return
        self.line(f"**估算总完美度：{perfection['estimated_percent']:.2f}%**（豁免书 +{perfection['waivers']}%）")
        self.line()
        self.line(f"> {perfection['caveat']}")
        self.line()
        self.table(["分项", "满分权重", "当前比例", "贡献点数", "最佳来源", "备注"], [
            [row["name"], row["weight"], f"{row['ratio'] * 100:.1f}%", row["points"], row["best_player"], row["note"]]
            for row in perfection["components"]
        ])

    def _progress(self) -> None:
        progress = self.doc["progress"]
        self.heading(2, "里程碑与系统进度")
        community = progress["community_center"]
        route = "Joja" if community["joja_member"] else "社区中心"
        bundle_summary = (
            f"；社区中心收集包：**{community['bundles_complete']}/{community['bundles_total']}**"
            if community["bundles_total"] else ""
        )
        self.line(f"当前路线：**{route}**；社区中心房间：**{community['rooms_complete']}/6**{bundle_summary}；已观看重开庆典：**{_cell(community['reopening_seen'])}**。")
        self.line()
        self.table(["房间", "收集包", "完成", "读取来源"], [
            [row["name"], f"{row['bundles_complete']}/{row['bundle_count']}" if row["bundle_count"] else "—", row["complete"], "收集包状态" if row["completion_source"] == "bundle_state" else "邮件标记"]
            for row in community["rooms"]
        ])

        grandpa = progress["grandpa"]
        self.heading(3, "爷爷的评估")
        if grandpa["available"]:
            current = "存档未记录" if grandpa["current_candles"] < 0 else grandpa["current_candles"]
            self.line(f"计算得分：**{grandpa['points']}/{grandpa['maximum_points']}**；下次预计点亮 **{grandpa['predicted_candles']}** 根蜡烛；神龛当前记录：**{current}**。")
            self.line()
            self.table(["项目", "得分", "上限", "依据"], [[row["name"], row["points"], row["maximum"], row["detail"]] for row in grandpa["components"]])

        island = progress["island_upgrades"]
        self.heading(3, "姜岛升级")
        self.line(f"已购买：**{island['purchased']}/{island['total']}**；剩余标价合计：**{island['remaining_walnut_cost']} 个金色核桃**。")
        self.line()
        self.table(["升级", "标记", "费用", "已购买"], [[row["name"], row["flag"], row["cost"], row["purchased"]] for row in island["items"]])

    def _player(self, index: int, player: dict[str, Any]) -> None:
        identity, vitals = player["identity"], player["vitals"]
        self.heading(3, f"{index}. {identity['name']}")
        self.table(["项目", "值"], [
            ["多人 ID", identity["id"]], ["身份", _bi(identity["role"])], ["性别标记", _bi(identity["gender"])],
            ["最喜欢的东西", identity["favorite_thing"]], ["配偶/室友", _bi(identity["spouse"])],
            ["住宅位置", _bi(identity["home_location"])], ["马名", identity["horse_name"]],
            ["生命", f"{vitals['health']}/{vitals['max_health']}"], ["体力", f"{vitals['stamina']}/{vitals['max_stamina']}"],
            ["房屋升级", vitals["house_upgrade_level"]], ["齐钻", vitals["qi_gems"]], ["赌场币", vitals["club_coins"]],
        ])

        profile = player.get("profile", {})
        appearance, realtime = profile.get("appearance", {}), profile.get("realtime", {})
        self.heading(4, "外观与存档时刻状态")
        self.table(["项目", "值"], [
            ["性别", _bi(appearance.get("gender", identity["gender"]))],
            ["外观已自定义", appearance.get("customized", "")],
            ["发型 / 皮肤 / 上衣 / 裤子", " / ".join(str(appearance.get(key, "—")) for key in ("hair", "skin", "shirt", "pants"))],
            ["鞋 / 饰品 / 胡须", " / ".join(str(appearance.get(key, "—")) for key in ("shoes", "accessory", "facial_hair"))],
            ["宠物类型 / 品种", f"{_bi(appearance.get('pet_type', '—'))} / {appearance.get('pet_breed', '—')}"] ,
            ["发色", _compact(appearance.get("hair_color"))], ["裤色", _compact(appearance.get("pants_color"))],
            ["眼睛颜色", _compact(appearance.get("eye_color"))], ["当前位置（像素）", realtime.get("position", "")],
            ["朝向 / 速度", f"{realtime.get('facing_direction', '—')} / {realtime.get('speed', '—')}"] ,
            ["表情", f"{realtime.get('current_emote', '—')}（正在播放：{_cell(realtime.get('is_emoting', ''))}）"],
        ])

        self.heading(4, "金钱里程碑")
        earned = vitals["total_money_earned"]
        self.table(["里程碑", "目标", "状态", "还差"], [
            [_bi(name), f"{target:,}g", "✅ 已达成" if earned >= target else "⬜ 未达成", f"{max(0, target - earned):,}g"]
            for target, name in MONEY_MILESTONES
        ])

        self.heading(4, "技能与精通")
        self.table(["技能", "等级", "XML 等级", "经验", "距下级", "距 10 级"], [
            [_bi(skill["name"]), skill["calculated_level"], skill["level"], f"{skill['xp']:,}", f"{skill['xp_to_next']:,}", f"{skill['xp_to_level_10']:,}"]
            for skill in player["skills"]
        ])
        self.line(f"精通经验：**{player['mastery']['xp']:,}**；已领取精通能力：**{player['mastery']['perk_count']}/5**。")
        self.line()
        self.line("职业：" + ("、".join(f"{_bi(row['name'])} (`{row['id']}`)" for row in player["professions"]) or "无"))
        self.line()

        self.heading(4, "星之果实")
        drops = player["stardrops"]
        self.line(f"标记：**{drops['marker_count']}/7**；最大体力覆盖标记：**{_cell(drops['max_stamina_override'])}**；判定完成：**{_cell(drops['complete'])}**。")
        self.line()
        self.table(["状态", "内部标记", "来源"], [
            ["✅" if row in drops["found"] else "⬜", row["flag"], row["description"]]
            for row in drops["found"] + drops["missing"]
        ])

        self.heading(4, "怪物讨伐")
        monsters = player["monsters"]
        self.line(f"总击杀：**{monsters['total_killed']:,}**；讨伐目标完成：**{monsters['completed_goals']}/{len(monsters['goals'])}**。")
        self.line()
        self.table(["目标组", "当前", "目标", "还差", "状态"], [
            [_bi(row["name"]), row["count"], row["target"], row["remaining"], "✅" if row["complete"] else "⬜"]
            for row in monsters["goals"]
        ])

        self.heading(4, "成就")
        self.table(["ID", "名称"], [[row["id"], _bi(row["name"])] for row in player["achievements"]])

        self.heading(4, "秘密纸条、书籍与特殊能力")
        notes, powers = player["notes"], player["powers"]
        self.table(["项目", "进度", "缺少"], [
            ["秘密纸条", f"{len(notes['secret_seen'])}/{notes['secret_total']}", "、".join(map(str, notes["secret_missing"]))],
            ["姜岛日记残页", f"{len(notes['journal_seen'])}/{notes['journal_total']}", "、".join(str(value - 1000) for value in notes["journal_missing"])],
            ["能力书", f"{len(powers['books_read'])}/{powers['books_total']}", "、".join(powers["books_missing"])],
        ])
        self.table(["特殊能力/物品", "拥有"], [
            ["放大镜", powers["has_magnifying_glass"]], ["生锈的钥匙", powers["has_rusty_key"]],
            ["头骨钥匙", powers["has_skull_key"]], ["齐先生会员卡", powers["has_club_card"]],
            ["黑暗护身符", powers["has_dark_talisman"]], ["魔法墨水", powers["has_magic_ink"]],
            ["特殊魅力", powers["has_special_charm"]],
        ])
        arcade = player["arcade"]
        self.line(f"街机：草原之王 **{'已通关' if arcade['prairie_king_beaten'] else '未通关'}**；祝尼魔赛车进度模式 **{'已通关' if arcade['junimo_kart_beaten'] else '未通关'}**；草原之王存档关卡：**{arcade['jotpk_stage'] or '无'}**。")
        self.line()

        self.heading(4, "社交关系")
        self.table(["NPC", "好感点", "心数", "状态", "本周礼物", "今日交谈", "室友婚姻"], [
            [_bi(row["name"]), row["points"], row["hearts"], _bi(row["status"]), row["gifts_this_week"], row["talked_today"], row["roommate_marriage"]]
            for row in player["friendships"]
        ])

        self._recipes(player)
        self._collections(player)
        self._inventory(player)
        self.heading(4, "任务")
        self.table(["ID", "类型", "标题", "当前目标", "目标 NPC/怪物", "数量进度", "完成", "已接受", "可取消", "日常", "剩余天数", "奖励"], [
            [row["id"], _bi(row["type"]), row["title"], row["objective"], _bi(row.get("target", "") or row.get("monster_name", "")),
             f"{row.get('number_killed', row.get('requested_count', '—'))}/{row.get('number_to_kill', '—')}",
             row["completed"], row.get("accepted", ""), row.get("can_be_cancelled", ""), row["daily"], row["days_left"],
             row.get("reward_description", "") or f"{row['money_reward']}g"]
            for row in player["quests"]
        ])

        if self.detail == "full":
            self._player_history(player)
            self.heading(4, "邮件、事件与原始统计")
            self.line(f"邮件标记 **{len(player['mail_received'])}** 个；已见事件 **{len(player['events_seen'])}** 个；秘密纸条 **{len(player['secret_notes_seen'])}** 张。")
            self.line()
            self.heading(5, "邮件标记（完整）")
            self.bullets([f"`{value}`" for value in player["mail_received"]])
            self.heading(5, "已见事件 ID（完整）")
            self.bullets([f"`{value}`" for value in player["events_seen"]])
            self.heading(5, "Stats（完整）")
            self.table(["键", "值"], [[key, value] for key, value in sorted(player["stats"].items())])
            if player["mod_data"]:
                self.heading(5, "玩家 ModData")
                self.table(["键", "值"], [[key, value] for key, value in sorted(player["mod_data"].items())])

    def _player_history(self, player: dict[str, Any]) -> None:
        history = player.get("history", {})
        self.heading(4, "生活、升级与游历历史")
        self.table(["项目", "值"], [
            ["上次睡眠地点", _bi(history.get("last_sleep_location", ""))],
            ["上次睡眠格", history.get("last_sleep_point", "")],
            ["上床时间", history.get("time_went_to_bed", "")],
            ["结婚天数", history.get("days_married", "")], ["农场洞穴选择", history.get("cave_choice", "")],
            ["背包容量字段", history.get("max_items", "")], ["垃圾桶等级", history.get("trash_can_level", "")],
            ["工具升级剩余天数", history.get("tool_upgrade_days_left", "")],
            ["房屋升级剩余天数", history.get("house_upgrade_days_left", "")],
            ["难度倍率", history.get("difficulty_modifier", "")],
            ["到达矿井底次数", history.get("mine_bottom_reaches", "")],
            ["电影院建成日期值", history.get("theater_build_date", "")],
            ["上次观影周", history.get("last_seen_movie_week", "")],
            ["听过曲目", len(history.get("songs_heard", []))],
            ["到访地点", len(history.get("locations_visited", []))],
            ["待收邮件 / 邮箱", f"{len(history.get('mail_for_tomorrow', []))} / {len(history.get('mailbox', []))}"],
            ["上次死亡遗失物", len(history.get("items_lost_last_death", []))],
        ])
        for title, key in (
            ("到访地点（完整）", "locations_visited"), ("听过的音乐（完整）", "songs_heard"),
            ("已运行触发动作", "trigger_actions_run"), ("邮箱内容", "mailbox"),
            ("明日邮件", "mail_for_tomorrow"), ("接听电话", "calls_received"),
        ):
            self.heading(5, title)
            self.bullets([f"`{_bi(value)}`" for value in history.get(key, [])])
        self.heading(5, "对话事件状态")
        rows = []
        for state, key in (("当前", "active_dialogue_events"), ("此前", "previous_dialogue_events")):
            rows.extend([state, name, _compact(value)] for name, value in history.get(key, {}).items())
        self.table(["集合", "事件键", "值"], rows)
        if history.get("items_lost_last_death"):
            self.heading(5, "上次死亡遗失物品")
            self.table(["名称", "ID", "数量", "品质", "扩展属性"], [
                [_item_name(row), row["qualified_id"], row["stack"], row["quality"], _item_extra(row)]
                for row in history["items_lost_last_death"]
            ])

    def _recipes(self, player: dict[str, Any]) -> None:
        self.heading(4, "烹饪与制作")
        cooking, crafting = player["recipes"]["cooking"], player["recipes"]["crafting"]
        self.table(["类别", "基础总数", "已知", "已完成", "完成率", "未识别/模组"], [
            ["烹饪", cooking["base_total"], cooking["base_known_count"], cooking["base_cooked_count"], _pct(cooking["base_cooked_count"], cooking["base_total"]), len(cooking["unrecognized_known"])],
            ["制作", crafting["base_total"], crafting["base_known_count"], crafting["base_crafted_count"], _pct(crafting["base_crafted_count"], crafting["base_total"]), len(crafting["unrecognized_known"])],
        ])
        if self.detail == "full":
            self.heading(5, "尚未烹饪")
            self.bullets([str(_bi(value)) for value in cooking["missing_cooked"]])
            self.heading(5, "尚未制作")
            self.bullets([str(_bi(value)) for value in crafting["missing_crafted"]])
            self.heading(5, "制作次数（完整）")
            self.table(["配方", "制作次数"], [[_bi(key), value] for key, value in sorted(crafting["known"].items())])

    def _collections(self, player: dict[str, Any]) -> None:
        collections = player["collections"]
        fish = collections["fishing_summary"]
        self.heading(4, "钓鱼与个人收藏")
        self.line(f"基础鱼种：**{fish['base_caught']}/{fish['base_total']}**（{_pct(fish['base_caught'], fish['base_total'])}）；计入基础清单的总捕获：**{fish['total_catches']:,}**。")
        self.line()
        if self.detail == "full":
            self.table(["ID", "名称", "数量", "原始值"], [
                [key, _bi(row["name"]) if row["name"] else "未知/模组", row["count"], row.get("values", "")]
                for key, row in sorted(collections["fish_caught"].items(), key=lambda item: (item[1]["name"] or item[0]))
            ])
            self.heading(5, "尚未钓到的基础鱼种")
            self.bullets([f"{_bi(row['name'])} (`{row['id']}`)" for row in fish["missing"]])
            self.heading(5, "基础出货记录（完整）")
            shipping = collections["shipping_summary"]
            self.line(f"基础出货：**{shipping['base_shipped']}/{shipping['base_total']}**（{_pct(shipping['base_shipped'], shipping['base_total'])}）。")
            self.line()
            self.table(["ID", "名称", "累计出货"], [
                [key, _bi(row["name"]) if row["name"] else "未知/模组", row["count"]]
                for key, row in sorted(collections["basic_shipped"].items(), key=lambda item: (item[1]["name"] or item[0]))
            ])
            self.heading(5, "尚未完成的基础出货")
            self.bullets([f"{_bi(row['name'])} (`{row['id']}`)" for row in shipping["missing"]])
            self.heading(5, "发现的古物与矿物")
            found_rows = []
            for kind, key in (("古物", "artifacts_found"), ("矿物", "minerals_found")):
                found_rows.extend([kind, item_id, _bi(row["name"]) if row["name"] else "未知/模组", row["count"]] for item_id, row in collections[key].items())
            self.table(["类别", "ID", "名称", "次数"], found_rows)

    def _inventory(self, player: dict[str, Any]) -> None:
        self.heading(4, "背包与装备")
        inventory = player["inventory"]
        self.line(f"背包槽位：**{inventory['used_slots']}/{inventory['slot_count']}**。品质代码通常为 0 普通、1 银、2 金、4 铱。")
        self.line()
        self.table(["槽位", "名称", "ID", "类型", "堆叠", "品质", "分类", "扩展属性"], [
            [row["slot"], _item_name(row), row["qualified_id"], _bi(row["type"]), row["stack"], row["quality"], row["category"], _item_extra(row)]
            for row in inventory["items"]
        ])
        equipment_rows = []
        for slot, value in player["equipment"].items():
            items = value if isinstance(value, list) else [value]
            equipment_rows.extend([slot, _item_name(item), item["qualified_id"], _bi(item["type"]), _item_extra(item)] for item in items)
        self.table(["位置", "名称", "ID", "类型", "扩展属性"], equipment_rows)

    def _world(self) -> None:
        world = self.doc["world"]
        self.heading(2, "农场与世界")
        walnuts = world["golden_walnuts"]
        self.table(["项目", "值"], [
            ["地点数", world["location_count"]], ["建筑数", world["building_count"]],
            ["农场动物数", world["animal_count"]], ["宠物数", len(world["pets"])], ["孩子数", len(world["children"])],
            ["存档中基础村民", len(world["base_villagers_present"])],
            ["累计金色核桃", walnuts["found"]], ["当前持有核桃", walnuts["currently_held"]],
            ["核桃追踪标记", len(walnuts["tracker_markers"])], ["完美度豁免书", world["perfection_waivers"]],
            ["帮助浣熊次数", world["raccoons_helped"]], ["已完成特别订单", len(world["completed_special_orders"])],
            ["进行中特别订单", len(world.get("team", {}).get("active_special_orders", []))],
            ["公告板候选订单", len(world.get("team", {}).get("available_special_orders", []))],
        ])
        self.heading(3, "地点摘要")
        locations = world["locations"]
        if self.detail != "full":
            locations = [
                row for row in locations
                if row["object_count"] or row["terrain_feature_count"] or row["building_count"]
                or row["character_count"] or row.get("furniture") or row.get("resource_clumps")
            ]
        self.table(["地点", "类型", "户外", "放置物", "机器", "箱子", "地形", "作物", "果树", "普通树", "资源块", "家具", "建筑", "NPC"], [
            [_bi(row["name"]), _bi(row["type"]), row["is_outdoors"], row["object_count"], len(row.get("machines", [])),
             len(row["chests"]), row["terrain_feature_count"], row["crop_count"], row["fruit_tree_count"],
             row.get("tree_count", 0), len(row.get("resource_clumps", [])), len(row.get("furniture", [])),
             row["building_count"], row["character_count"]]
            for row in locations
        ])
        self.heading(3, "建筑")
        if self.detail == "full":
            self.table(["类型", "运行时类型", "ID", "皮肤", "坐标", "尺寸", "施工/升级剩余", "入住/容量", "干草容量", "门状态", "室内地点", "专属状态", "动物名"], [
                [_bi(row["type"]), _bi(row.get("runtime_type", "")), row.get("id", ""), row.get("skin_id", ""), row["tile"], row.get("size", ""),
                 f"{row['construction_days_left']} / {row.get('upgrade_days_left', 0)}", f"{row['current_occupants']} / {row['max_occupants']}",
                 row.get("hay_capacity", ""), row.get("animal_door_open", ""), _compact(row.get("indoors")),
                 _compact(row.get("special")), "、".join(row["animal_names"])]
                for row in world["buildings"]
            ])
        else:
            self.table(["类型", "坐标", "入住/容量", "施工剩余", "动物名"], [
                [_bi(row["type"]), row["tile"], f"{row['current_occupants']} / {row['max_occupants']}",
                 row["construction_days_left"], "、".join(dict.fromkeys(row["animal_names"]))]
                for row in world["buildings"]
            ])
        self.heading(3, "动物、宠物与孩子")
        animals = world["animals"] + world["pets"]
        if self.detail == "full":
            self.table(["名称", "类型", "年龄", "好感", "快乐", "饱食", "位置", "产物", "抚摸", "自动抚摸", "繁殖", "售价", "金色饼干"], [
                [row["name"], _bi(row["type"]), row["age"], row["friendship"], row["happiness"], row["fullness"], row.get("position", ""),
                 row["current_produce"], row.get("was_pet", ""), row.get("was_auto_pet", ""), row.get("allow_reproduction", ""),
                 row.get("sell_price", ""), row["has_animal_cracker"]]
                for row in animals
            ])
        else:
            self.table(["名称", "类型", "年龄", "好感", "快乐", "当前产物"], [
                [row["name"], _bi(row["type"]), row["age"], row["friendship"], row["happiness"], row["current_produce"]]
                for row in animals
            ])
        if self.detail == "full":
            self.heading(3, "NPC 名册（完整）")
            self.table(["名称", "运行时类型", "可约会"], [[_bi(row["name"]), _bi(row["type"]), row["datable"]] for row in world["npc_roster"]])
            for location in world["locations"]:
                if not any((location["objects_by_name"], location["chests"], location.get("crops"), location.get("trees"),
                            location.get("fruit_trees"), location.get("resource_clumps"), location.get("large_terrain_features"),
                            location.get("furniture"), location.get("debris"))):
                    continue
                self.heading(3, f"地点明细：{_bi(location['name'])}")
                if location.get("details"):
                    self.table(["地点专属字段", "值"], [[key, _compact(value)] for key, value in location["details"].items()])
                if location["crops_by_harvest"]:
                    self.heading(4, "种植作物")
                    self.table(["收获物", "ID", "格坐标", "阶段", "阶段内天数", "已成熟", "死亡", "土壤状态", "肥料", "阶段天数"], [
                        [_bi(row["harvest_name"]), row["qualified_harvest_id"], row["tile"], row.get("current_phase", ""),
                         row.get("day_of_current_phase", ""), row.get("fully_grown", ""), row.get("dead", ""),
                         row.get("soil_state", ""), row.get("fertilizer", ""), row.get("phase_days", "")]
                        for row in location.get("crops", [])
                    ])
                if location.get("machines"):
                    self.heading(4, "生产机器状态")
                    self.table(["坐标", "机器", "ID", "就绪", "剩余分钟", "开机", "当前产物", "扩展属性"], [
                        [row.get("tile", ""), _item_name(row), row["qualified_id"], row.get("ready_for_harvest", ""),
                         row.get("minutes_until_ready", ""), row.get("is_on", ""), _item_name(row.get("held_object", {})), _item_extra(row)]
                        for row in location["machines"]
                    ])
                if location.get("trees") or location.get("fruit_trees"):
                    self.heading(4, "树木状态")
                    self.table(["类别", "树种", "坐标", "生长阶段", "成熟剩余", "果实数", "树桩", "被雷击剩余", "已施肥", "生命"], [
                        ["果树" if row.get("type") == "FruitTree" else "普通树", _bi(row.get("tree_type", "")), row.get("tile", ""),
                         row.get("growth_stage", ""), row.get("days_until_mature", ""), row.get("fruits_on_tree", ""),
                         row.get("stump", ""), row.get("struck_by_lightning_days", ""), row.get("fertilized", ""), row.get("health", "")]
                        for row in location.get("fruit_trees", []) + location.get("trees", [])
                    ])
                if location.get("resource_clumps") or location.get("large_terrain_features") or location.get("debris"):
                    self.heading(4, "资源块、大型地形与碎片")
                    rows = []
                    for category, key in (("资源块", "resource_clumps"), ("大型地形", "large_terrain_features"), ("碎片", "debris")):
                        rows.extend([category, _bi(row.get("type", "")), row.get("id", ""), row.get("tile", ""), row.get("health", ""),
                                     f"{row.get('width', '')}×{row.get('height', '')}"] for row in location.get(key, []))
                    self.table(["类别", "类型", "ID", "坐标", "生命", "尺寸"], rows)
                self.heading(4, "放置物坐标（完整）")
                self.table(["坐标", "名称", "ID", "类型", "数量", "品质", "扩展属性"], [
                    [row.get("tile", ""), _item_name(row), row["qualified_id"], _bi(row["type"]), row["stack"], row["quality"], _item_extra(row)]
                    for row in location.get("objects", [])
                ])
                self.table(["放置物", "类型", "数量"], [[_bi(row["name"]), _bi(row["type"]), row["count"]] for row in location["objects_by_name"]])
                if location.get("furniture"):
                    self.heading(4, "家具")
                    self.table(["坐标", "名称", "ID", "类型", "旋转", "边界框", "数量", "扩展属性"], [
                        [row.get("tile", ""), _item_name(row), row["qualified_id"], _bi(row["type"]), row.get("current_rotation", ""),
                         _compact(row.get("bounding_box")), row["stack"], _item_extra(row)] for row in location["furniture"]
                    ])
                for index, chest in enumerate(location["chests"], 1):
                    self.heading(4, f"箱子 {index}（{_bi(chest['type'])}，坐标 {chest.get('tile', '—')}，{chest['item_count']} 种堆叠）")
                    self.table(["名称", "ID", "数量", "品质"], [[_item_name(row), row["qualified_id"], row["stack"], row["quality"]] for row in chest["items"]])
            self.heading(3, "世界状态 ID（完整）")
            self.bullets([f"`{value}`" for value in world["world_state_ids"]])

    def _team(self) -> None:
        world = self.doc["world"]
        team = world.get("team", {})
        self.heading(2, "特别订单与团队共享")
        self.table(["项目", "数量/值"], [
            ["已完成订单 ID", len(world.get("completed_special_orders", []))],
            ["当前进行中", len(team.get("active_special_orders", []))],
            ["公告板候选", len(team.get("available_special_orders", []))],
            ["已接受订单类型", "、".join(str(value) for value in team.get("accepted_special_order_types", []))],
            ["全局库存", len(team.get("global_inventories", {}))],
            ["玩家间关系记录", len(team.get("farmer_friendships", {}))],
            ["地窖分配", len(team.get("cellar_assignments", {}))],
        ])
        if self.detail != "full":
            orders = [
                ("进行中", order) for order in team.get("active_special_orders", [])
            ] + [
                ("公告板候选", order) for order in team.get("available_special_orders", [])
            ]
            self.heading(3, "订单概览")
            self.table(["类别", "订单", "委托人", "状态", "期限", "目标进度"], [
                [category, order.get("name") or order.get("key", ""), _bi(order.get("requester", "")),
                 _bi(order.get("state", "")), _bi(order.get("duration", "")),
                 "；".join(f"{row.get('current_count', 0)}/{row.get('max_count', 0)}" for row in order.get("objectives", []))]
                for category, order in orders
            ])
            return
        self.heading(3, "已完成特别订单")
        self.bullets([f"`{value}`" for value in world.get("completed_special_orders", [])])
        for category, orders in (
            ("进行中特别订单", team.get("active_special_orders", [])),
            ("公告板候选订单", team.get("available_special_orders", [])),
        ):
            self.heading(3, category)
            if not orders:
                self.line("无")
                self.line()
                continue
            for index, order in enumerate(orders, 1):
                label = order.get("name") or order.get("key") or f"订单 {index}"
                self.heading(4, f"{index}. {label}")
                self.table(["项目", "值"], [
                    ["内部键", order.get("key", "")], ["委托人", _bi(order.get("requester", ""))],
                    ["类型", _bi(order.get("order_type", ""))], ["特殊规则", order.get("special_rule", "")],
                    ["状态", _bi(order.get("state", ""))], ["持续时间", _bi(order.get("duration", ""))],
                    ["截止日期值", order.get("due_date", "")], ["可移除", order.get("ready_for_removal", "")],
                    ["参与者", len(order.get("participant_ids", []))], ["未领取奖励", len(order.get("unclaimed_reward_ids", []))],
                    ["描述", order.get("description", "")],
                ])
                self.table(["目标类型", "说明", "当前", "目标", "投递箱", "地点", "坐标", "已确认", "接受标签"], [
                    [_bi(row.get("type", "")), row.get("description", ""), row.get("current_count", ""), row.get("max_count", ""),
                     row.get("drop_box", ""), _bi(row.get("drop_box_location", "")), row.get("drop_box_tile", ""),
                     row.get("confirmed", ""), _compact(row.get("acceptable_context_tag_sets"))]
                    for row in order.get("objectives", [])
                ])
                self.table(["奖励类型", "金额", "倍率", "友谊", "齐钻", "目标", "邮件"], [
                    [_bi(row.get("type", "")), row.get("amount", ""), row.get("multiplier", ""), row.get("friendship_amount", ""),
                     row.get("gem_amount", ""), _bi(row.get("target_name", "")), "、".join(str(v) for v in row.get("granted_mails", [])) or row.get("mail", "")]
                    for row in order.get("rewards", [])
                ])
        if self.detail == "full":
            for inventory_name, items in team.get("global_inventories", {}).items():
                self.heading(3, f"全局库存：{inventory_name}")
                self.table(["名称", "ID", "数量", "品质", "类型", "扩展属性"], [
                    [_item_name(row), row["qualified_id"], row["stack"], row["quality"], _bi(row["type"]), _item_extra(row)] for row in items
                ])
            self.heading(3, "玩家间关系原始数据")
            self.table(["玩家键", "值"], [[key, _compact(value)] for key, value in team.get("farmer_friendships", {}).items()])
            self.heading(3, "地窖分配原始数据")
            self.table(["地窖键", "值"], [[key, _compact(value)] for key, value in team.get("cellar_assignments", {}).items()])

    def _world_parameters(self) -> None:
        world = self.doc["world"]
        params = world.get("parameters", {})
        self.heading(2, "世界参数与游戏设置")
        custom = world.get("custom_text", {})
        dish = world.get("dish_of_the_day") or {}
        self.table(["项目", "值"], [
            ["山姆乐队名", custom.get("sam_band_name", "")],
            ["艾利欧特书名", custom.get("elliott_book_name", "")],
            ["今日特餐", _item_name(dish)], ["今日特餐 ID", dish.get("qualified_id", "")],
            ["遗失之书", params.get("lost_books_found", "")],
            ["迷你出货箱", params.get("mini_shipping_bins_obtained", "")],
            ["矿井危险神龛", params.get("mine_shrine_activated", "")],
            ["头骨山洞危险神龛", params.get("skull_shrine_activated", "")],
            ["已敲开金色椰子", params.get("golden_coconut_cracked", "")],
            ["鹦鹉平台解锁", params.get("parrot_platforms_unlocked", "")],
            ["农场完美标记", params.get("farm_perfect", "")],
            ["矿井最深层（世界）", params.get("lowest_mine_level", "")],
            ["矿井 / 头骨山洞难度", f"{params.get('mines_difficulty', '—')} / {params.get('skull_cavern_difficulty', '—')}"] ,
            ["宝藏图腾使用次数", params.get("treasure_totems_used", "")],
            ["最后应用存档修复", params.get("last_applied_save_fix", "")],
            ["最高玩家上限", params.get("highest_player_limit", "")],
            ["旧随机算法", params.get("use_legacy_random", "")],
        ])
        self.heading(3, "分区域天气")
        self.table(["区域", "下雨", "下雪", "雷暴", "飞扬物", "明日代码", "天气 ID"], [
            [_bi(name), row.get("raining", ""), row.get("snowing", ""), row.get("lightning", ""),
             row.get("debris_weather", ""), row.get("tomorrow_code", ""), row.get("weather_id", "")]
            for name, row in world.get("location_weather", {}).items()
        ])
        if self.detail == "full":
            self.heading(3, "世界参数（完整）")
            self.table(["字段", "值"], [[key, _compact(value)] for key, value in params.items()])
            self.heading(3, "游戏 Options（完整）")
            self.table(["设置", "值"], [[key, _compact(value)] for key, value in world.get("options", {}).items()])
            self.heading(3, "矿井永久变化")
            self.table(["字段", "值"], [[key, _compact(value)] for key, value in world.get("mine_permanent_changes", {}).items()])
            self.heading(3, "祝尼魔赛车排行榜")
            self.table(["字段", "值"], [[key, _compact(value)] for key, value in world.get("junimo_kart_leaderboards", {}).items()])
            self.heading(3, "浣熊收集包原始状态")
            self.table(["字段", "值"], [[key, _compact(value)] for key, value in world.get("raccoon_bundles", {}).items()])

    def _museum(self) -> None:
        world = self.doc["world"]
        museum = world["museum"]
        self.heading(2, "博物馆与收集")
        self.line(f"博物馆已捐赠基础藏品：**{museum['donated_count']}/{museum['base_total']}**（{_pct(museum['donated_count'], museum['base_total'])}）。")
        self.line()
        if self.detail == "full":
            self.heading(3, "尚未捐赠")
            self.table(["ID", "名称"], [[row["id"], _bi(row["name"])] for row in museum["missing"]])
            self.heading(3, "已捐赠（完整）")
            self.table(["ID", "名称"], [[row["id"], _bi(row["name"])] for row in museum["donated"]])
        self.heading(3, "社区中心收集包原始进度")
        self.table(["房间", "收集包", "ID", "已填项目", "需要项目", "完成", "奖励已领"], [
            [row.get("room", ""), row.get("localized_name") or _bi(row.get("name", "")), row["id"],
             f"{row['completed_slots']}/{row['slots']}", row.get("required_slots", row["slots"]), row["complete"], row.get("reward_collected", False)]
            for row in world["bundles"]
        ])

    def _diagnostics(self) -> None:
        diag = self.doc["diagnostics"]
        self.heading(2, "XML 与兼容性诊断")
        self.table(["项目", "值"], [
            ["XML 元素总数", f"{diag['element_count']:,}"], ["不同标签数", diag["unique_tag_count"]],
            ["最大嵌套深度", diag["max_depth"]], ["命名空间", "、".join(diag["namespaces"])],
        ])
        if self.detail == "full":
            self.table(["常见标签", "出现次数"], [[row["tag"], row["count"]] for row in diag["most_common_tags"]])


def render_markdown(document: dict[str, Any], detail: str = "summary") -> str:
    return MarkdownReport(document, detail=detail).render()


def render_json(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2, sort_keys=False) + "\n"


def _inline_html(value: str) -> str:
    escaped = html.escape(value, quote=False)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"\[([^]]+)]\((#[^)]+)\)", r'<a href="\2">\1</a>', escaped)
    return escaped


def _split_markdown_row(line: str) -> list[str]:
    content = line.strip()
    if content.startswith("|"):
        content = content[1:]
    if content.endswith("|"):
        content = content[:-1]
    return [part.strip().replace("\\|", "|") for part in re.split(r"(?<!\\)\|", content)]


def markdown_to_html(markdown: str, title: str) -> str:
    """Convert the deliberately limited report Markdown subset to portable HTML."""

    source = markdown.splitlines()
    body: list[str] = []
    index = 0
    in_list = False
    while index < len(source):
        line = source[index]
        if line.startswith("|") and index + 1 < len(source) and re.match(r"^\|(?:\s*:?-+:?\s*\|)+$", source[index + 1]):
            if in_list:
                body.append("</ul>")
                in_list = False
            headers = _split_markdown_row(line)
            body.append("<div class=table-wrap><table><thead><tr>" + "".join(f"<th>{_inline_html(part)}</th>" for part in headers) + "</tr></thead><tbody>")
            index += 2
            while index < len(source) and source[index].startswith("|"):
                cells = _split_markdown_row(source[index])
                body.append("<tr>" + "".join(f"<td>{_inline_html(part)}</td>" for part in cells) + "</tr>")
                index += 1
            body.append("</tbody></table></div>")
            continue
        heading = re.match(r"^(#{1,6})\s+(.+)$", line)
        if heading:
            if in_list:
                body.append("</ul>")
                in_list = False
            level = len(heading.group(1))
            label = heading.group(2)
            anchor = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", label.lower()).strip("-")
            body.append(f'<h{level} id="{html.escape(anchor)}">{_inline_html(label)}</h{level}>')
        elif line.startswith("- "):
            if not in_list:
                body.append("<ul>")
                in_list = True
            body.append(f"<li>{_inline_html(line[2:])}</li>")
        else:
            if in_list:
                body.append("</ul>")
                in_list = False
            if line.startswith("> "):
                body.append(f"<blockquote>{_inline_html(line[2:].rstrip())}</blockquote>")
            elif line.strip():
                body.append(f"<p>{_inline_html(line.rstrip())}</p>")
        index += 1
    if in_list:
        body.append("</ul>")
    css = """
:root{color-scheme:light dark;--bg:#fffdf7;--fg:#25221d;--muted:#6f675d;--line:#d7cdbf;--accent:#3b7a57;--head:#f2eadc}
@media(prefers-color-scheme:dark){:root{--bg:#181714;--fg:#ece7df;--muted:#b4aa9d;--line:#4a443c;--accent:#78c898;--head:#28241f}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.65 system-ui,-apple-system,"Segoe UI","Noto Sans SC",sans-serif}
article{max-width:1180px;margin:auto;padding:32px 28px 80px}h1,h2,h3,h4,h5{line-height:1.3;margin-top:1.8em;scroll-margin-top:1em}h1{color:var(--accent)}h2{border-bottom:1px solid var(--line);padding-bottom:.3em}
a{color:var(--accent)}blockquote{margin:8px 0;padding:4px 14px;border-left:4px solid var(--accent);color:var(--muted)}code{background:var(--head);padding:1px 4px;border-radius:4px;overflow-wrap:anywhere}
.table-wrap{overflow:auto;margin:12px 0 22px}table{border-collapse:collapse;width:100%;min-width:520px}th,td{border:1px solid var(--line);padding:7px 9px;text-align:left;vertical-align:top}th{background:var(--head);position:sticky;top:0}tr:nth-child(even){background:color-mix(in srgb,var(--head) 45%,transparent)}
"""
    return "<!doctype html>\n<html lang=zh-CN><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>" + f"<title>{html.escape(title)}</title><style>{css}</style></head><body><article>" + "\n".join(body) + "</article></body></html>\n"


def render_html(document: dict[str, Any], detail: str = "summary") -> str:
    markdown = render_markdown(document, detail=detail)
    return markdown_to_html(markdown, f"星露谷双语中文存档报告：{document['save']['farm_name']}")


def render(document: dict[str, Any], output_format: str, detail: str = "summary") -> str:
    if output_format == "md":
        return render_markdown(document, detail=detail)
    if output_format == "json":
        return render_json(document)
    if output_format == "html":
        return render_html(document, detail=detail)
    raise ValueError(f"不支持的报告格式：{output_format}")
