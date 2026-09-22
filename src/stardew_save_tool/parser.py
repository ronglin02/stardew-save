"""Convert Stardew's deeply nested XML into a stable, JSON-ready document."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from . import data
from .loader import DEFAULT_MAX_BYTES, load_save
from .models import LoadedSave
from .xmlutil import (
    as_bool,
    as_float,
    as_int,
    attribute,
    child,
    child_text,
    children,
    descendants,
    dictionary_items,
    first_descendant,
    first_leaf_text,
    leaf_values,
    local_name,
    normalize_item_id,
    text,
    type_name,
)

JSONDict = dict[str, Any]


def _number(value: str) -> int | float:
    """Return an integer where possible, otherwise a floating-point number."""

    parsed = as_float(value)
    return int(parsed) if parsed.is_integer() else parsed


def _first_child(element: Any, names: str | tuple[str, ...]) -> Any:
    for name in (names,) if isinstance(names, str) else names:
        node = child(element, name)
        if node is not None:
            return node
    return None


def _optional_scalar_fields(
    element: Any,
    fields: dict[str, tuple[str | tuple[str, ...], str]],
) -> JSONDict:
    """Read direct scalar children, preserving false/zero but omitting absent tags."""

    result: JSONDict = {}
    for output_name, (source_names, value_type) in fields.items():
        node = _first_child(element, source_names)
        if node is None:
            continue
        raw = text(node)
        if value_type == "int":
            result[output_name] = as_int(raw)
        elif value_type == "float":
            result[output_name] = as_float(raw)
        elif value_type == "bool":
            result[output_name] = as_bool(raw)
        else:
            result[output_name] = raw
    return result


def _parse_vector(element: Any) -> list[int | float]:
    """Read a Vector2/Point regardless of whether a serializer wrapper surrounds it."""

    if element is None:
        return []
    vector = element
    if child(vector, "X") is None and child(vector, "x") is None:
        nested = first_descendant(element, "Vector2")
        if nested is None:
            nested = first_descendant(element, "Point")
        vector = nested if nested is not None else element
    x_node = _first_child(vector, ("X", "x"))
    y_node = _first_child(vector, ("Y", "y"))
    if x_node is None or y_node is None:
        return []
    return [_number(text(x_node)), _number(text(y_node))]


def _parse_color(element: Any) -> JSONDict:
    if element is None:
        return {}
    color = _optional_scalar_fields(element, {
        "r": (("R", "r"), "int"), "g": (("G", "g"), "int"),
        "b": (("B", "b"), "int"), "a": (("A", "a"), "int"),
        "packed_value": (("PackedValue", "packedValue"), "int"),
    })
    if not color:
        nested = first_descendant(element, "Color")
        if nested is not None:
            return _parse_color(nested)
    return color


def _element_to_json(element: Any, depth: int = 0) -> Any:
    """Normalize a small unknown serializer subtree without leaking Element objects."""

    if element is None or as_bool(attribute(element, "nil")):
        return None
    nodes = children(element)
    if not nodes:
        return _coerce(text(element)) if text(element) else ""
    if depth >= 12:
        return first_leaf_text(element)
    grouped: dict[str, list[Any]] = defaultdict(list)
    for node in nodes:
        grouped[local_name(node.tag)].append(_element_to_json(node, depth + 1))
    result: JSONDict = {
        key: values[0] if len(values) == 1 else values
        for key, values in grouped.items()
    }
    runtime_type = type_name(element)
    if runtime_type and runtime_type != local_name(element.tag):
        result["_type"] = runtime_type
    return result


def _parse_scalar_list(element: Any, leaf_names: set[str] | None = None) -> list[Any]:
    return [_coerce(value) for value in leaf_values(element, leaf_names)]


def _parse_enchantments(element: Any) -> list[JSONDict]:
    result: list[JSONDict] = []
    for wrapper in children(element, "enchantments"):
        candidates = [wrapper] if type_name(wrapper) != local_name(wrapper.tag) else children(wrapper)
        for node in candidates:
            if as_bool(attribute(node, "nil")):
                continue
            row: JSONDict = {"type": type_name(node)}
            row.update(_optional_scalar_fields(node, {
                "level": (("level", "Level"), "int"),
                "name": (("name", "Name"), "str"),
            }))
            result.append(row)
    return result


def _coerce(value: str) -> str | int | float | bool:
    normalized = value.strip()
    if normalized.lower() in {"true", "false"}:
        return normalized.lower() == "true"
    try:
        return int(normalized)
    except ValueError:
        try:
            return float(normalized)
        except ValueError:
            return normalized


def _version(root: Any) -> tuple[str, str]:
    version = child_text(root, "gameVersion")
    label = child_text(root, "gameVersionLabel")
    if not version:
        version = "1.4" if as_bool(child_text(root, "hasApplied1_4_UpdateChanges")) else (
            "1.3" if as_bool(child_text(root, "hasApplied1_3_UpdateChanges")) else "1.2"
        )
    return version, label


def _dictionary_counts(container: Any, arrays: bool = False) -> dict[str, JSONDict]:
    result: dict[str, JSONDict] = {}
    for raw_key, value_node in dictionary_items(container):
        key = normalize_item_id(raw_key)
        values = leaf_values(value_node)
        number = as_int(values[0]) if values else as_int(first_leaf_text(value_node))
        result[key] = {
            "raw_id": raw_key,
            "name": data.ITEM_NAMES.get(key, ""),
            "count": number,
        }
        if arrays and len(values) > 1:
            result[key]["values"] = [_coerce(value) for value in values]
    return result


def _parse_stats(player: Any, root: Any, modern: bool) -> tuple[JSONDict, dict[str, int]]:
    stats_node = child(player, "stats")
    if stats_node is None and not modern:
        stats_node = child(root, "stats")
    stats: JSONDict = {}
    specific: dict[str, int] = {}
    values_node = child(stats_node, "Values")
    if values_node is not None:
        for key, value in dictionary_items(values_node):
            stats[key] = _coerce(first_leaf_text(value))
    elif stats_node is not None:
        for node in children(stats_node):
            name = local_name(node.tag)
            if name == "specificMonstersKilled":
                continue
            if not list(node):
                stats[name] = _coerce(text(node))
    monsters_node = child(stats_node, "specificMonstersKilled")
    for key, value in dictionary_items(monsters_node):
        specific[key] = as_int(first_leaf_text(value))
    return stats, specific


def _parse_item(element: Any, depth: int = 0) -> JSONDict | None:
    if element is None or as_bool(attribute(element, "nil")):
        return None
    raw_id = child_text(element, "QualifiedItemId") or child_text(element, "qualifiedItemId")
    raw_id = raw_id or child_text(element, "itemId") or child_text(element, "ItemId") or child_text(element, "parentSheetIndex")
    item_id = normalize_item_id(raw_id) if raw_id else ""
    name = (
        child_text(element, "displayName")
        or child_text(element, "DisplayName")
        or child_text(element, "Name")
        or child_text(element, "name")
        or data.ITEM_NAMES.get(item_id, "")
    )
    if not raw_id and not name and local_name(element.tag) in {"Item", "Object"} and not list(element):
        return None
    mod_data = {key: first_leaf_text(value) for key, value in dictionary_items(child(element, "modData"))}
    result: JSONDict = {
        "id": item_id,
        "qualified_id": raw_id,
        "name": name or f"未知物品 {raw_id or type_name(element)}",
        "type": type_name(element),
        "stack": as_int(child_text(element, "Stack") or child_text(element, "stack"), 1),
        "quality": as_int(child_text(element, "quality")),
        "category": as_int(child_text(element, "category")),
    }
    if mod_data:
        result["mod_data"] = mod_data
    preserve = as_int(child_text(element, "preservedParentSheetIndex"), -1)
    if preserve >= 0:
        result["preserved_parent_id"] = str(preserve)
    result.update(_optional_scalar_fields(element, {
        "price": (("price", "Price"), "int"),
        "edibility": (("edibility", "Edibility"), "int"),
        "big_craftable": (("bigCraftable", "BigCraftable"), "bool"),
        "special_item": (("specialItem", "SpecialItem"), "bool"),
        "is_recipe": (("isRecipe", "IsRecipe"), "bool"),
        "has_been_in_inventory": (("hasBeenInInventory", "HasBeenInInventory"), "bool"),
        "owner_id": (("owner", "Owner"), "str"),
        "uses": (("uses", "Uses"), "int"),
        "ready_for_harvest": (("readyForHarvest", "ReadyForHarvest"), "bool"),
        "minutes_until_ready": (("minutesUntilReady", "MinutesUntilReady"), "int"),
        "is_on": (("isOn", "IsOn"), "bool"),
        "show_next_index": (("showNextIndex", "ShowNextIndex"), "bool"),
        "upgrade_level": (("upgradeLevel", "UpgradeLevel"), "int"),
        "attachment_slots": (("numAttachmentSlots", "attachmentSlots"), "int"),
        "minimum_damage": (("minDamage", "minimumDamage"), "int"),
        "maximum_damage": (("maxDamage", "maximumDamage"), "int"),
        "speed": (("speed", "Speed"), "int"),
        "precision": (("addedPrecision", "precision"), "int"),
        "defense": (("addedDefense", "defense"), "int"),
        "area_of_effect": (("addedAreaOfEffect", "areaOfEffect"), "int"),
        "knockback": (("knockback", "Knockback"), "float"),
        "critical_chance": (("critChance", "criticalChance"), "float"),
        "critical_multiplier": (("critMultiplier", "criticalMultiplier"), "float"),
        "appearance": (("appearance", "Appearance"), "int"),
        "clothes_type": (("clothesType", "ClothesType"), "str"),
        "dyeable": (("dyeable", "Dyeable"), "bool"),
        "is_prismatic": (("isPrismatic", "IsPrismatic"), "bool"),
        "chest_type": (("chestType", "ChestType", "SpecialChestType"), "str"),
        "fridge": (("fridge", "Fridge"), "bool"),
        "player_chest": (("playerChest", "PlayerChest"), "bool"),
        "can_be_set_down": ("canBeSetDown", "bool"),
        "can_be_grabbed": ("canBeGrabbed", "bool"),
        "spawned_object": ("isSpawnedObject", "bool"),
        "quest_item": ("questItem", "bool"),
        "fragility": ("fragility", "int"),
        "destroy_overnight": ("destroyOvernight", "bool"),
        "furniture_type": ("furniture_type", "int"),
        "rotations": ("rotations", "int"),
        "current_rotation": ("currentRotation", "int"),
        "flipped": ("flipped", "bool"),
        "is_lamp": ("isLamp", "bool"),
    }))
    tile_location = _parse_vector(_first_child(element, ("tileLocation", "TileLocation")))
    if tile_location:
        result["tile"] = tile_location
    bounding_box = _first_child(element, ("boundingBox", "BoundingBox"))
    if bounding_box is not None:
        box = _optional_scalar_fields(bounding_box, {
            "x": (("X", "x"), "int"), "y": (("Y", "y"), "int"),
            "width": (("Width", "width"), "int"), "height": (("Height", "height"), "int"),
        })
        if box:
            result["bounding_box"] = box
    clothes_color = _parse_color(_first_child(element, ("clothesColor", "ClothesColor")))
    if clothes_color:
        result["clothes_color"] = clothes_color
    tint = _parse_color(_first_child(element, ("color", "Color", "Tint")))
    if tint:
        result["color"] = tint
    held = _first_child(element, ("heldObject", "HeldObject"))
    if held is not None and depth < 8:
        parsed_held = _parse_item(held, depth + 1)
        if parsed_held:
            result["held_object"] = parsed_held
    attachment_nodes: list[Any] = []
    for wrapper in children(element, "attachments") + children(element, "Attachments"):
        attachment_nodes.extend([wrapper] if type_name(wrapper) != local_name(wrapper.tag) else children(wrapper))
    if attachment_nodes and depth < 8:
        parsed_attachments = [item for item in (_parse_item(node, depth + 1) for node in attachment_nodes) if item]
        if parsed_attachments:
            result["attachments"] = parsed_attachments
    enchantments = _parse_enchantments(element)
    if enchantments:
        result["enchantments"] = enchantments
    contents_node = _first_child(element, ("items", "Items"))
    if contents_node is not None and depth < 8:
        contents = [item for item in (_parse_item(node, depth + 1) for node in children(contents_node)) if item]
        if contents:
            result["contents"] = contents
    return result


def _parse_inventory(player: Any) -> tuple[int, list[JSONDict]]:
    inventory = child(player, "items")
    parsed: list[JSONDict] = []
    slots = children(inventory)
    for index, node in enumerate(slots):
        item = _parse_item(node)
        if item is not None:
            item["slot"] = index
            parsed.append(item)
    return len(slots), parsed


def _parse_equipment(player: Any) -> JSONDict:
    result: JSONDict = {}
    fields = {
        "hat": "hat", "boots": "boots", "left_ring": "leftRing", "right_ring": "rightRing",
        "shirt": "shirtItem", "pants": "pantsItem", "trinket": "trinketItems",
    }
    for label, tag in fields.items():
        node = child(player, tag)
        if node is None:
            continue
        if tag == "trinketItems":
            items = [item for item in (_parse_item(n) for n in children(node)) if item]
            if items:
                result[label] = items
        else:
            item = _parse_item(node)
            if item:
                result[label] = item
    return result


def _parse_friendships(player: Any) -> list[JSONDict]:
    result: list[JSONDict] = []
    container = child(player, "friendshipData")
    if container is None:
        container = child(player, "friendships")
    for name, wrapper in dictionary_items(container):
        friendship = first_descendant(wrapper, "Friendship")
        if friendship is None:
            friendship = wrapper
        points = as_int(child_text(friendship, "Points"))
        if not points:
            ints = leaf_values(wrapper, {"int"})
            points = as_int(ints[0]) if ints else 0
        status = child_text(friendship, "Status")
        result.append({
            "name": name,
            "points": points,
            "hearts": round(points / 250, 2),
            "status": status or "Unknown",
            "gifts_this_week": as_int(child_text(friendship, "GiftsThisWeek")),
            "talked_today": as_bool(child_text(friendship, "TalkedToToday")),
            "roommate_marriage": as_bool(child_text(friendship, "RoommateMarriage")),
            "proposal_rejected": as_bool(child_text(friendship, "ProposalRejected")),
        })
    return sorted(result, key=lambda row: (-row["points"], row["name"].lower()))


def _parse_quests(player: Any) -> list[JSONDict]:
    result: list[JSONDict] = []
    for quest in children(child(player, "questLog")):
        if as_bool(attribute(quest, "nil")):
            continue
        row: JSONDict = {
            "id": child_text(quest, "id"),
            "type": type_name(quest),
            "title": child_text(quest, "questTitle") or child_text(quest, "Title"),
            "description": child_text(quest, "questDescription"),
            "objective": child_text(quest, "currentObjective"),
            "completed": as_bool(child_text(quest, "completed")),
            "daily": as_bool(child_text(quest, "dailyQuest")),
            "days_left": as_int(child_text(quest, "daysLeft"), -1),
            "money_reward": as_int(child_text(quest, "moneyReward")),
        }
        row.update(_optional_scalar_fields(quest, {
            "accepted": ("accepted", "bool"), "show_new": ("showNew", "bool"),
            "can_be_cancelled": ("canBeCancelled", "bool"), "destroy": ("destroy", "bool"),
            "quest_type_code": ("questType", "int"), "target": ("target", "str"),
            "target_message": ("targetMessage", "str"), "requested_count": ("number", "int"),
            "monster_name": ("monsterName", "str"), "number_to_kill": ("numberToKill", "int"),
            "number_killed": ("numberKilled", "int"), "reward_description": ("rewardDescription", "str"),
            "item_id": (("itemId", "ItemId"), "str"), "item_location": ("locationOfItem", "str"),
        }))
        row["next_quests"] = _parse_scalar_list(child(quest, "nextQuests"))
        parts = _element_to_json(child(quest, "parts"))
        if parts not in (None, {}, ""):
            row["parts"] = parts
        quest_item = _parse_item(_first_child(quest, ("deliveryItem", "requestedItem")))
        if quest_item:
            row["requested_item"] = quest_item
        result.append(row)
    return result


def _level_from_xp(xp: int) -> int:
    level = 0
    for threshold in data.SKILL_XP_THRESHOLDS[1:]:
        if xp < threshold:
            break
        level += 1
    return min(level, 10)


def _parse_skills(player: Any) -> list[JSONDict]:
    experience = [as_int(value) for value in leaf_values(child(player, "experiencePoints"), {"int"})]
    result: list[JSONDict] = []
    for index, (label, key) in enumerate(zip(data.SKILLS, data.SKILL_KEYS)):
        xp = experience[index] if index < len(experience) else 0
        calculated = _level_from_xp(xp)
        reported = as_int(child_text(player, f"{key}Level"), calculated)
        next_xp = data.SKILL_XP_THRESHOLDS[calculated + 1] if calculated < 10 else None
        result.append({
            "key": key, "name": label, "xp": xp, "level": reported, "calculated_level": calculated,
            "xp_to_next": max(0, next_xp - xp) if next_xp is not None else 0,
            "xp_to_level_10": max(0, 15_000 - xp),
        })
    return result


def _parse_recipes(player: Any, version: str) -> JSONDict:
    cooking_known_raw = {key: as_int(first_leaf_text(value)) for key, value in dictionary_items(child(player, "cookingRecipes"))}
    cooking_known = {data.COOKING_ALIASES.get(key, key): count for key, count in cooking_known_raw.items()}
    cooked = _dictionary_counts(child(player, "recipesCooked"))
    crafting = {key: as_int(first_leaf_text(value)) for key, value in dictionary_items(child(player, "craftingRecipes"))}
    if "Oil Of Garlic" in crafting:
        crafting["Oil of Garlic"] = crafting.pop("Oil Of Garlic")

    cooking_base = data.recipe_items_for_version(version)
    cooked_names = {cooking_base[key] for key, row in cooked.items() if key in cooking_base and row["count"] > 0}
    cooking_missing_known = sorted(set(cooking_base.values()) - set(cooking_known))
    cooking_missing_cooked = sorted(set(cooking_base.values()) - cooked_names)
    crafting_base = set(data.crafting_recipes(version))
    crafted_names = {name for name, count in crafting.items() if count > 0 and name != "Wedding Ring"}
    return {
        "cooking": {
            "known": cooking_known,
            "cooked_by_id": cooked,
            "base_total": len(cooking_base),
            "base_known_count": len(set(cooking_known) & set(cooking_base.values())),
            "base_cooked_count": len(cooked_names),
            "missing_known": cooking_missing_known,
            "missing_cooked": cooking_missing_cooked,
            "unrecognized_known": sorted(set(cooking_known) - set(cooking_base.values())),
        },
        "crafting": {
            "known": crafting,
            "base_total": len(crafting_base),
            "base_known_count": len(set(crafting) & crafting_base),
            "base_crafted_count": len(crafted_names & crafting_base),
            "missing_known": sorted(crafting_base - set(crafting)),
            "missing_crafted": sorted(crafting_base - crafted_names),
            "unrecognized_known": sorted(set(crafting) - crafting_base - {"Wedding Ring"}),
        },
    }


def _parse_collections(player: Any, version: str) -> JSONDict:
    shipped = _dictionary_counts(child(player, "basicShipped"))
    fish = _dictionary_counts(child(player, "fishCaught"), arrays=True)
    artifacts = _dictionary_counts(child(player, "archaeologyFound"), arrays=True)
    minerals = _dictionary_counts(child(player, "mineralsFound"))
    base_fish = data.fish_for_version(version)
    caught_base = {key for key, row in fish.items() if key in base_fish and row["count"] > 0}
    total_catches = sum(row["count"] for key, row in fish.items() if key in base_fish)
    base_shipping = data.shipping_for_version(version)
    shipped_base = {key for key, row in shipped.items() if key in base_shipping and row["count"] > 0}
    poly_ids = "24 188 190 192 248 250 256 262 264 266 270 272 274 276 278 280 284 300 304 252 254 258 260 268 282 398 400 433".split()
    mono_ids = poly_ids + "454 591 593 595 597".split()
    crop_rows = [{"id": key, "name": data.ITEM_NAMES.get(key, key),
                  "count": shipped.get(key, {}).get("count", 0),
                  "remaining": max(0, 15 - shipped.get(key, {}).get("count", 0))} for key in poly_ids]
    best_crop = max(mono_ids, key=lambda key: shipped.get(key, {}).get("count", 0))
    return {
        "crop_shipping": {
            "polyculture_completed": sum(row["remaining"] == 0 for row in crop_rows),
            "polyculture_total": len(poly_ids), "crops": crop_rows,
            "monoculture_best": {"id": best_crop, "name": data.ITEM_NAMES.get(best_crop, best_crop),
                                 "count": shipped.get(best_crop, {}).get("count", 0)},
        },
        "basic_shipped": shipped,
        "fish_caught": fish,
        "artifacts_found": artifacts,
        "minerals_found": minerals,
        "fishing_summary": {
            "total_catches": total_catches,
            "base_caught": len(caught_base),
            "base_total": len(base_fish),
            "missing": [{"id": key, "name": base_fish[key]} for key in sorted(set(base_fish) - caught_base, key=lambda x: base_fish[x])],
            "unrecognized": sorted(key for key in fish if key not in base_fish and key not in data.EXTENDED_FAMILY_FISH),
        },
        "shipping_summary": {
            "base_shipped": len(shipped_base),
            "base_total": len(base_shipping),
            "missing": [{"id": key, "name": base_shipping[key]} for key in sorted(set(base_shipping) - shipped_base, key=lambda x: base_shipping[x])],
            "unrecognized": sorted(key for key in shipped if key not in base_shipping),
        },
    }


def _parse_monsters(stats: JSONDict, specific: dict[str, int], version: str) -> JSONDict:
    categories: defaultdict[str, int] = defaultdict(int)
    unknown: dict[str, int] = {}
    for monster, count in specific.items():
        category = data.MONSTER_CATEGORIES.get(monster)
        if category:
            categories[category] += count
        else:
            unknown[monster] = count
    goals = dict(data.MONSTER_GOALS)
    if data.version_tuple(version) < (1, 4, 0):
        for key in ("Rock Crabs", "Mummies", "Pepper Rex", "Serpents"):
            goals.pop(key)
    if data.version_tuple(version) < (1, 5, 0):
        goals.pop("Flame Spirits", None)
    if data.version_tuple(version) < (1, 6, 0):
        goals["Cave Insects"] = 125
    rows = []
    for name, target in goals.items():
        count = categories[name]
        rows.append({"name": name, "count": count, "target": target, "complete": count >= target, "remaining": max(0, target - count)})
    return {
        "total_killed": as_int(stats.get("monstersKilled", stats.get("MonstersKilled", sum(specific.values())))),
        "goals": rows,
        "completed_goals": sum(row["complete"] for row in rows),
        "all_goals_complete": all(row["complete"] for row in rows),
        "raw_kills": specific,
        "unrecognized_monsters": unknown,
    }


def _parse_generic_dictionary(container: Any, *, redact_keys: bool = False) -> JSONDict:
    result: JSONDict = {}
    for index, (key, value) in enumerate(dictionary_items(container), 1):
        output_key = f"<已隐藏 {index}>" if redact_keys else key
        result[output_key] = _element_to_json(value)
    return result


def _parse_player_profile(player: Any) -> JSONDict:
    appearance = _optional_scalar_fields(player, {
        "gender": (("Gender", "gender"), "str"),
        "shirt": ("shirt", "int"), "hair": ("hair", "int"), "skin": ("skin", "int"),
        "shoes": ("shoes", "int"), "accessory": ("accessory", "int"),
        "facial_hair": ("facialHair", "int"), "pants": ("pants", "int"),
        "pet_type": ("whichPetType", "str"), "pet_breed": ("whichPetBreed", "int"),
        "customized": ("isCustomized", "bool"),
    })
    for output_name, tags in {
        "hair_color": ("hairstyleColor", "hairColor"),
        "pants_color": ("pantsColor",),
        "eye_color": ("newEyeColor", "eyeColor"),
    }.items():
        color = _parse_color(_first_child(player, tags))
        if color:
            appearance[output_name] = color
    position = _parse_vector(child(player, "Position"))
    realtime = _optional_scalar_fields(player, {
        "facing_direction": ("FacingDirection", "int"),
        "speed": ("Speed", "int"),
        "current_emote": ("CurrentEmote", "int"),
        "is_emoting": ("isEmoting", "bool"),
        "current_tool_index": ("currentToolIndex", "int"),
    })
    if position:
        realtime["position"] = position
    return {"appearance": appearance, "realtime": realtime}


def _parse_player_history(player: Any, redact: bool) -> JSONDict:
    history = _optional_scalar_fields(player, {
        "most_recent_bed": ("mostRecentBed", "str"),
        "last_sleep_location": ("lastSleepLocation", "str"),
        "time_went_to_bed": ("timeWentToBed", "int"),
        "days_married": ("daysMarried", "int"),
        "cave_choice": ("caveChoice", "int"),
        "max_items": ("maxItems", "int"),
        "trash_can_level": ("trashCanLevel", "int"),
        "tool_upgrade_days_left": ("daysLeftForToolUpgrade", "int"),
        "house_upgrade_days_left": ("daysUntilHouseUpgrade", "int"),
        "difficulty_modifier": ("difficultyModifier", "float"),
        "mine_bottom_reaches": ("timesReachedMineBottom", "int"),
        "theater_build_date": ("theaterBuildDate", "int"),
        "last_seen_movie_week": ("lastSeenMovieWeek", "int"),
    })
    for output_name, tag in {
        "most_recent_bed_position": "mostRecentBed",
        "last_sleep_point": "lastSleepPoint",
    }.items():
        value = _parse_vector(child(player, tag))
        if value:
            history[output_name] = value
    list_fields = {
        "dialogue_questions_answered": "dialogueQuestionsAnswered",
        "trigger_actions_run": "triggerActionsRun",
        "songs_heard": "songsHeard",
        "special_items": "specialItems",
        "special_big_craftables": "specialBigCraftables",
        "mail_for_tomorrow": "mailForTomorrow",
        "mailbox": "mailbox",
        "locations_visited": "locationsVisited",
        "calls_received": "callsReceived",
        "tailored_items": "tailoredItems",
    }
    for output_name, tag in list_fields.items():
        history[output_name] = _parse_scalar_list(child(player, tag))
    history["active_dialogue_events"] = _parse_generic_dictionary(child(player, "activeDialogueEvents"))
    history["previous_dialogue_events"] = _parse_generic_dictionary(child(player, "previousActiveDialogueEvents"))
    history["gifted_items"] = _parse_generic_dictionary(child(player, "giftedItems"))
    lost_items = [item for item in (_parse_item(node) for node in children(child(player, "itemsLostLastDeath"))) if item]
    history["items_lost_last_death"] = lost_items
    tool = _parse_item(child(player, "toolBeingUpgraded"))
    if tool:
        if redact and tool.get("owner_id"):
            tool["owner_id"] = "<已隐藏>"
        history["tool_being_upgraded"] = tool
    return history


def _parse_player(player: Any, root: Any, role: str, version: str, index: int, redact: bool) -> JSONDict:
    modern = data.version_tuple(version) >= (1, 6, 0)
    stats, specific = _parse_stats(player, root, modern)
    player_id = child_text(player, "UniqueMultiplayerID") or ("0" if role == "host" else f"farmhand-{index}")
    raw_name = child_text(player, "name") or child_text(player, "Name") or f"Player {index + 1}"
    name = f"玩家 {index + 1}" if redact else raw_name
    mail = sorted(set(leaf_values(child(player, "mailReceived"), {"string"})))
    events = sorted(set(leaf_values(child(player, "eventsSeen"), {"int", "string"})))
    achievements = sorted({as_int(value) for value in leaf_values(child(player, "achievements"), {"int"})})
    professions = sorted({as_int(value) for value in leaf_values(child(player, "professions"), {"int"})})
    slots, inventory = _parse_inventory(player)
    max_stamina = as_int(child_text(player, "maxStamina"), 270)
    stardrops_found = []
    stardrops_missing = []
    chest_levels = {as_int(key): as_bool(first_leaf_text(value)) for key, value in dictionary_items(child(player, "chestConsumedLevels"))}
    for flag, description in data.STARDROPS.items():
        found = flag in mail or (flag == "CF_Mines" and chest_levels.get(100, False))
        (stardrops_found if found else stardrops_missing).append({"flag": flag, "description": description})

    mastery_xp = as_int(stats.get("MasteryExp", 0))
    mastery_perks = [key for key in (f"mastery_{i}" for i in range(5)) if key in stats]
    notes_seen = sorted({as_int(v) for v in leaf_values(child(player, "secretNotesSeen"), {"int"})})
    secret_note_total = 27 if data.version_tuple(version) >= (1, 6, 0) else (25 if data.version_tuple(version) >= (1, 4, 0) else 23)
    secret_seen = sorted(value for value in notes_seen if 1 <= value <= secret_note_total)
    journal_seen = sorted(value for value in notes_seen if 1001 <= value <= 1011)
    other_notes = sorted(set(notes_seen) - set(secret_seen) - set(journal_seen))
    book_found = sorted(key for key in data.BOOK_POWERS if as_int(stats.get(key, 0)) >= 1)
    island_upgrades = [
        {"flag": flag, "name": name, "cost": cost, "purchased": flag in mail}
        for flag, (name, cost) in data.ISLAND_UPGRADES.items()
    ]
    jotpk = child(player, "JOTPKProgress")
    round_value = as_int(first_leaf_text(first_descendant(jotpk, "whichRound"))) if jotpk is not None else -1
    wave_value = as_int(first_leaf_text(first_descendant(jotpk, "whichWave"))) if jotpk is not None else -1
    gender = child_text(player, "Gender") or child_text(player, "gender")
    if not gender:
        gender = "Male" if as_bool(child_text(player, "isMale")) else "Female"
    return {
        "identity": {
            "name": name,
            "id": "<已隐藏>" if redact else player_id,
            "role": role,
            "gender": gender.lower(),
            "favorite_thing": "<已隐藏>" if redact else child_text(player, "favoriteThing"),
            "spouse": "<已隐藏>" if redact and child_text(player, "spouse") else child_text(player, "spouse"),
            "home_location": child_text(player, "homeLocation"),
            "horse_name": "<已隐藏>" if redact and child_text(player, "horseName") else child_text(player, "horseName"),
        },
        "vitals": {
            "money": as_int(child_text(player, "money")),
            "total_money_earned": as_int(child_text(player, "totalMoneyEarned")),
            "health": as_int(child_text(player, "health")),
            "max_health": as_int(child_text(player, "maxHealth")),
            "stamina": round(as_float(child_text(player, "stamina")), 2),
            "max_stamina": max_stamina,
            "deepest_mine_level": as_int(child_text(player, "deepestMineLevel")),
            "house_upgrade_level": as_int(child_text(player, "houseUpgradeLevel")),
            "club_coins": as_int(child_text(player, "clubCoins")),
            "qi_gems": as_int(child_text(player, "qiGems")),
        },
        "skills": _parse_skills(player),
        "professions": [{"id": item, "name": data.PROFESSIONS.get(item, "未知/模组职业")} for item in professions],
        "mastery": {"xp": mastery_xp, "perks": mastery_perks, "perk_count": len(mastery_perks)},
        "inventory": {"slot_count": slots, "used_slots": len(inventory), "items": inventory},
        "equipment": _parse_equipment(player),
        "profile": _parse_player_profile(player),
        "history": _parse_player_history(player, redact),
        "friendships": _parse_friendships(player),
        "recipes": _parse_recipes(player, version),
        "collections": _parse_collections(player, version),
        "quests": _parse_quests(player),
        "achievements": [{"id": item, "name": data.ACHIEVEMENTS.get(item, "未知/模组成就")} for item in achievements],
        "stardrops": {
            "found": stardrops_found, "missing": stardrops_missing, "marker_count": len(stardrops_found),
            "max_stamina_override": "gotMaxStamina" in mail, "complete": "gotMaxStamina" in mail or len(stardrops_found) == len(data.STARDROPS),
        },
        "monsters": _parse_monsters(stats, specific, version),
        "mail_received": mail,
        "events_seen": events,
        "secret_notes_seen": notes_seen,
        "notes": {
            "secret_seen": secret_seen, "secret_total": secret_note_total,
            "secret_missing": sorted(set(range(1, secret_note_total + 1)) - set(secret_seen)),
            "journal_seen": journal_seen, "journal_total": 11,
            "journal_missing": sorted(set(range(1001, 1012)) - set(journal_seen)),
            "unrecognized": other_notes,
        },
        "powers": {
            "books_read": book_found, "books_total": len(data.BOOK_POWERS),
            "books_missing": sorted(set(data.BOOK_POWERS) - set(book_found)),
            "has_magnifying_glass": "HasMagnifyingGlass" in mail or as_bool(child_text(player, "hasMagnifyingGlass")),
            "has_rusty_key": "HasRustyKey" in mail or as_bool(child_text(player, "hasRustyKey")),
            "has_skull_key": "HasSkullKey" in mail or as_bool(child_text(player, "hasSkullKey")),
            "has_club_card": "HasClubCard" in mail,
            "has_dark_talisman": "HasDarkTalisman" in mail,
            "has_magic_ink": "HasMagicInk" in mail,
            "has_special_charm": "HasSpecialCharm" in mail,
            "island_upgrades": island_upgrades,
        },
        "arcade": {
            "prairie_king_beaten": "Beat_PK" in mail,
            "junimo_kart_beaten": "JunimoKart" in mail,
            "jotpk_saved": jotpk is not None,
            "jotpk_stage": [round_value + 1, wave_value + 1] if jotpk is not None else [],
        },
        "stats": stats,
        "mod_data": {key: first_leaf_text(value) for key, value in dictionary_items(child(player, "modData"))},
    }


def _player_elements(root: Any) -> list[tuple[str, Any]]:
    result: list[tuple[str, Any]] = []
    host = child(root, "player")
    if host is not None:
        result.append(("host", host))
    seen = {child_text(host, "UniqueMultiplayerID")} if host is not None else set()
    farmhands = child(root, "farmhands")
    candidates = children(farmhands, "Farmer") if farmhands is not None else []
    if not candidates:
        for wrapper in descendants(root, "farmhand"):
            farmer = child(wrapper, "Farmer")
            candidates.append(farmer if farmer is not None else wrapper)
    for candidate in candidates:
        player_id = child_text(candidate, "UniqueMultiplayerID")
        name = child_text(candidate, "name")
        user_id = child_text(candidate, "userID")
        signature = player_id or f"{name}|{user_id}"
        if (not name and not user_id) or signature in seen:
            continue
        seen.add(signature)
        result.append(("farmhand", candidate))
    return result


def _unwrap_serialized_value(value: Any) -> Any:
    """Unwrap ``value/Object`` while leaving ``value xsi:type=Object`` intact."""

    if value is None:
        return None
    if type_name(value) != local_name(value.tag):
        return value
    nodes = children(value)
    if len(nodes) == 1:
        return nodes[0]
    for node in nodes:
        if local_name(node.tag) in {"Item", "Object", "TerrainFeature", "LargeTerrainFeature", "ResourceClump", "Furniture"}:
            return node
    return value


def _parse_building_chests(building: Any) -> list[JSONDict]:
    result: list[JSONDict] = []
    for wrapper in children(building, "buildingChests") + children(building, "BuildingChests"):
        candidates = [wrapper] if type_name(wrapper) != local_name(wrapper.tag) else children(wrapper)
        for node in candidates:
            parsed = _parse_item(_unwrap_serialized_value(node))
            if parsed:
                result.append(parsed)
    return result


def _parse_building(building: Any, redact: bool) -> JSONDict:
    indoors = child(building, "indoors")
    animals = [node for node in descendants(indoors, "FarmAnimal")]
    building_id = first_leaf_text(_first_child(building, ("id", "ID")))
    owner_id = child_text(building, "owner")
    result: JSONDict = {
        "id": "<已隐藏>" if redact and building_id else building_id,
        "type": child_text(building, "buildingType") or type_name(building),
        "runtime_type": type_name(building),
        "upgrade_name": child_text(building, "upgradeName"),
        "tile": [as_int(child_text(building, "tileX")), as_int(child_text(building, "tileY"))],
        "size": [as_int(child_text(building, "tilesWide")), as_int(child_text(building, "tilesHigh"))],
        "construction_days_left": as_int(child_text(building, "daysOfConstructionLeft")),
        "upgrade_days_left": as_int(child_text(building, "daysUntilUpgrade")),
        "current_occupants": as_int(child_text(building, "currentOccupants"), len(animals)),
        "max_occupants": as_int(child_text(building, "maxOccupants")),
        "owner_id": "<已隐藏>" if redact and owner_id else owner_id,
        "animal_names": [("<已隐藏>" if redact else child_text(node, "name")) for node in animals],
    }
    result.update(_optional_scalar_fields(building, {
        "hay_capacity": ("hayCapacity", "int"),
        "animal_door_open": ("animalDoorOpen", "bool"),
        "magical": ("magical", "bool"),
        "is_moving": ("isMoving", "bool"),
    }))
    for output_name, tags in {
        "skin_id": ("skinId",), "non_instanced_indoors_name": ("nonInstancedIndoorsName",),
    }.items():
        node = _first_child(building, tags)
        if node is not None:
            result[output_name] = first_leaf_text(node)
    for output_name, tag in {"human_door": "humanDoor", "animal_door": "animalDoor"}.items():
        point = _parse_vector(child(building, tag))
        if point:
            result[output_name] = point
    paint = _element_to_json(child(building, "buildingPaintColor"))
    if paint not in (None, {}, ""):
        result["paint"] = paint
    if indoors is not None and not as_bool(attribute(indoors, "nil")):
        result["indoors"] = {
            "name": child_text(indoors, "name") or child_text(indoors, "Name"),
            "type": type_name(indoors),
        }
    building_chests = _parse_building_chests(building)
    if building_chests:
        result["building_chests"] = building_chests

    special: JSONDict = {}
    if _first_child(building, ("watered", "petGuid")) is not None:
        special.update(_optional_scalar_fields(building, {
            "watered": ("watered", "bool"), "pet_guid": ("petGuid", "str"),
        }))
        if redact and special.get("pet_guid"):
            special["pet_guid"] = "<已隐藏>"
    special.update(_optional_scalar_fields(building, {
        "last_unlocked_population_gate": ("lastUnlockedPopulationGate", "int"),
        "has_completed_request": ("hasCompletedRequest", "bool"),
    }))
    for output_name, tags in {"fish_type": ("fishType", "FishType"), "horse_id": ("horseId", "HorseId")}.items():
        node = _first_child(building, tags)
        if node is not None:
            special[output_name] = first_leaf_text(node)
    if special.get("fish_type"):
        raw_fish_type = special["fish_type"]
        fish_type = normalize_item_id(raw_fish_type)
        special["fish_type"] = fish_type
        special["qualified_fish_type"] = raw_fish_type
        special["fish_name"] = data.ITEM_NAMES.get(fish_type, "未知/模组鱼种")
    if redact and special.get("horse_id"):
        special["horse_id"] = "<已隐藏>"
    for output_name, tags in {
        "needed_item": ("neededItem", "NeededItem"),
        "output": ("output", "Output"),
        "sign": ("sign", "Sign"),
    }.items():
        parsed = _parse_item(_first_child(building, tags))
        if parsed:
            special[output_name] = parsed
    if special:
        result["special"] = special
    return result


def _parse_animal(node: Any, redact: bool) -> JSONDict:
    animal_id = first_leaf_text(_first_child(node, ("myID", "id", "ID")))
    owner_id = first_leaf_text(_first_child(node, ("ownerID", "ownerId", "owner")))
    result: JSONDict = {
        "id": "<已隐藏>" if redact and animal_id else animal_id,
        "owner_id": "<已隐藏>" if redact and owner_id else owner_id,
        "name": "<已隐藏>" if redact else child_text(node, "name"),
        "type": child_text(node, "type") or child_text(node, "petType") or type_name(node),
        "runtime_type": type_name(node),
        "age": as_int(child_text(node, "age")),
        "friendship": as_int(child_text(node, "friendshipTowardFarmer")),
        "happiness": as_int(child_text(node, "happiness")),
        "fullness": as_int(child_text(node, "fullness")),
        "produce_quality": as_int(child_text(node, "produceQuality")),
        "current_produce": normalize_item_id(child_text(node, "currentProduce")),
        "has_animal_cracker": as_bool(child_text(node, "hasEatenAnimalCracker")),
    }
    result.update(_optional_scalar_fields(node, {
        "gender": (("isMale", "IsMale"), "bool"),
        "days_to_lay": ("daysToLay", "int"),
        "age_when_mature": ("ageWhenMature", "int"),
        "allow_reproduction": ("allowReproduction", "bool"),
        "was_pet": ("wasPet", "bool"),
        "was_auto_pet": ("wasAutoPet", "bool"),
        "is_eating": ("isEating", "bool"),
        "mood_message": ("moodMessage", "int"),
        "pause_timer": ("pauseTimer", "int"),
        "sell_price": ("price", "int"),
    }))
    position = _parse_vector(_first_child(node, ("Position", "position")))
    if position:
        result["position"] = position
    home = _first_child(node, ("home", "Home"))
    if home is not None:
        result["home_id"] = "<已隐藏>" if redact else first_leaf_text(home)
    return result


def _parse_crop(crop: Any, dirt: Any, tile: list[int | float]) -> JSONDict:
    raw_id = child_text(crop, "indexOfHarvest") or child_text(crop, "harvestItem")
    crop_id = normalize_item_id(raw_id)
    result: JSONDict = {
        "tile": tile,
        "harvest_id": crop_id,
        "qualified_harvest_id": raw_id,
        "harvest_name": data.ITEM_NAMES.get(crop_id, "未知/模组作物"),
        "phase_days": [as_int(value) for value in leaf_values(child(crop, "phaseDays"), {"int"})],
    }
    result.update(_optional_scalar_fields(crop, {
        "current_phase": ("currentPhase", "int"),
        "day_of_current_phase": ("dayOfCurrentPhase", "int"),
        "fully_grown": ("fullyGrown", "bool"),
        "dead": ("dead", "bool"),
        "raised_seeds": ("raisedSeeds", "bool"),
        "forage_crop": ("forageCrop", "bool"),
        "which_forage_crop": ("whichForageCrop", "int"),
        "regrow_after_harvest": ("regrowAfterHarvest", "int"),
        "program_colored": ("programColored", "bool"),
    }))
    result.update(_optional_scalar_fields(dirt, {
        "soil_state": ("state", "int"), "fertilizer": ("fertilizer", "str"),
    }))
    tint = _parse_color(child(crop, "tintColor"))
    if tint:
        result["tint_color"] = tint
    return result


def _parse_tree(node: Any, tile: list[int | float]) -> JSONDict:
    result: JSONDict = {"tile": tile, "type": type_name(node)}
    result.update(_optional_scalar_fields(node, {
        "tree_type": (("treeType", "TreeType"), "str"),
        "growth_stage": ("growthStage", "int"),
        "days_until_mature": ("daysUntilMature", "int"),
        "fruits_on_tree": ("fruitsOnTree", "int"),
        "struck_by_lightning_days": ("struckByLightningCountdown", "int"),
        "has_seed": ("hasSeed", "bool"), "stump": ("stump", "bool"),
        "tapped": ("tapped", "bool"), "health": ("health", "float"),
        "fertilized": ("fertilized", "bool"),
    }))
    return result


def _parse_world_feature(node: Any) -> JSONDict:
    result: JSONDict = {"type": type_name(node)}
    result.update(_optional_scalar_fields(node, {
        "id": (("parentSheetIndex", "itemId", "resourceClumpId"), "str"),
        "width": ("width", "int"), "height": ("height", "int"),
        "health": ("health", "float"), "number_of_chunks": ("numberOfChunks", "int"),
        "size": ("size", "int"), "date_planted": ("datePlanted", "int"),
        "destroyed_by_npc_trample": ("isDestroyedByNPCTrample", "bool"),
        "town_bush": ("townBush", "bool"), "tile_sheet_offset": ("tileSheetOffset", "int"),
        "in_bloom": ("inBloom", "bool"), "berry_count": ("numberOfBerries", "int"),
        "flipped": ("flipped", "bool"), "alpha": ("alpha", "float"),
    }))
    tile = _parse_vector(_first_child(node, ("tile", "tilePosition", "Position", "position")))
    if tile:
        result["tile"] = tile
    return result


def _parse_location(location: Any, redact: bool) -> JSONDict:
    objects = child(location, "objects")
    if objects is None:
        objects = child(location, "Objects")
    object_rows: list[JSONDict] = []
    chests: list[JSONDict] = []
    machines: list[JSONDict] = []
    for entry in children(objects, "item"):
        key_node = child(entry, "key")
        wrapper = child(entry, "value")
        if wrapper is None:
            continue
        actual = _unwrap_serialized_value(wrapper)
        item = _parse_item(actual)
        if item:
            tile = _parse_vector(key_node)
            if tile:
                item["tile"] = tile
            object_rows.append(item)
            if item.get("big_craftable") or item.get("held_object") or item.get("ready_for_harvest"):
                machines.append(item)
        if "Chest" in type_name(actual):
            chest_items = item.get("contents", []) if item else []
            chests.append({
                "type": child_text(actual, "chestType") or type_name(actual),
                "tile": item.get("tile", []) if item else [],
                "item_count": len(chest_items), "items": chest_items,
                "fridge": bool(item and item.get("fridge")),
                "player_chest": bool(item and item.get("player_chest")),
                "color": item.get("color", {}) if item else {},
            })
    grouped = Counter((item["name"], item["type"]) for item in object_rows)
    terrain = child(location, "terrainFeatures")
    terrain_rows: list[JSONDict] = []
    crops: list[JSONDict] = []
    soil_patches: list[JSONDict] = []
    fruit_trees: list[JSONDict] = []
    trees: list[JSONDict] = []
    for entry in children(terrain, "item"):
        key_node = child(entry, "key")
        wrapper = child(entry, "value")
        if wrapper is None:
            continue
        actual = _unwrap_serialized_value(wrapper)
        tile = _parse_vector(key_node)
        kind = type_name(actual)
        terrain_rows.append({"type": kind, "tile": tile})
        if kind in {"HoeDirt", "hoeDirt"}:
            fertilizer = child_text(actual, "fertilizer")
            state = child_text(actual, "state")
            if fertilizer not in (None, "", "0", "(O)0") or state not in (None, "", "0"):
                soil_patches.append({"tile": tile, "fertilizer": fertilizer or "0", "soil_state": as_int(state)})
        crop = _first_child(actual, ("crop", "Crop"))
        if crop is not None and not as_bool(attribute(crop, "nil")):
            crops.append(_parse_crop(crop, actual, tile))
        if kind == "FruitTree":
            fruit_trees.append(_parse_tree(actual, tile))
        elif kind == "Tree":
            trees.append(_parse_tree(actual, tile))
    crop_ids = [row["harvest_id"] for row in crops]
    crop_groups = Counter(crop_id for crop_id in crop_ids if crop_id)
    buildings_node = child(location, "buildings")
    if buildings_node is None:
        buildings_node = child(location, "Buildings")
    buildings = [_parse_building(node, redact) for node in descendants(buildings_node, "Building")]
    location_type = type_name(location)
    resource_clumps = [_parse_world_feature(node) for node in children(child(location, "resourceClumps"))]
    large_features = [_parse_world_feature(node) for node in children(child(location, "largeTerrainFeatures"))]
    furniture = [item for item in (_parse_item(node) for node in children(child(location, "furniture"))) if item]
    debris = [_parse_world_feature(node) for node in children(_first_child(location, ("debris", "Debris")))]
    terrain_groups = Counter(row["type"] for row in terrain_rows)
    details = _optional_scalar_fields(location, {
        "pieces_of_hay": ("piecesOfHay", "int"),
        "spawned_object_count": ("numberOfSpawnedObjectsOnMap", "int"),
        "mini_jukebox_count": ("miniJukeboxCount", "int"),
        "mini_jukebox_track": ("miniJukeboxTrack", "str"),
        "is_greenhouse": (("IsGreenhouse", "isGreenhouse"), "bool"),
        "grandpa_score": ("grandpaScore", "int"),
        "farm_cave_ready": ("farmCaveReady", "bool"),
        "seen_grandpa_note": ("hasSeenGrandpaNote", "bool"),
        "greenhouse_unlocked": ("greenhouseUnlocked", "bool"),
        "greenhouse_moved": ("greenhouseMoved", "bool"),
    })
    spouse_patio = _parse_vector(child(location, "spousePatioSpot"))
    if spouse_patio:
        details["spouse_patio_tile"] = spouse_patio
    house_paint = _element_to_json(child(location, "housePaintColor"))
    if house_paint not in (None, {}, ""):
        details["house_paint"] = house_paint
    return {
        "name": child_text(location, "name") or child_text(location, "Name") or location_type,
        "type": location_type,
        "is_outdoors": as_bool(child_text(location, "isOutdoors")),
        "details": details,
        "object_count": len(object_rows),
        "objects": object_rows,
        "objects_by_name": [{"name": name, "type": kind, "count": count} for (name, kind), count in sorted(grouped.items())],
        "machines": machines,
        "chests": chests,
        "terrain_feature_count": len(terrain_rows),
        "terrain_features_by_type": [{"type": kind, "count": count} for kind, count in sorted(terrain_groups.items())],
        "crop_count": len(crops),
        "crops": crops,
        "soil_patches": soil_patches,
        "fertilized_patch_count": sum(bool(row.get("fertilizer") not in ("", "0", "(O)0")) for row in soil_patches),
        "crops_by_harvest": [
            {"id": crop_id, "name": data.ITEM_NAMES.get(crop_id, "未知/模组作物"), "count": count}
            for crop_id, count in sorted(crop_groups.items(), key=lambda item: data.ITEM_NAMES.get(item[0], item[0]))
        ],
        "fruit_tree_count": len(fruit_trees),
        "fruit_trees": fruit_trees,
        "tree_count": len(trees),
        "trees": trees,
        "resource_clumps": resource_clumps,
        "large_terrain_features": large_features,
        "furniture": furniture,
        "debris": debris,
        "building_count": len(buildings),
        "buildings": buildings,
        "character_count": _character_count(location),
        "grandpa_score": as_int(child_text(location, "grandpaScore"), -1),
    }


def _character_count(location: Any) -> int:
    characters_node = child(location, "characters")
    if characters_node is None:
        characters_node = child(location, "Characters")
    return len(list(descendants(characters_node, "NPC")))


def _parse_special_order(order: Any, redact: bool) -> JSONDict:
    result: JSONDict = {
        "type": type_name(order),
        **_optional_scalar_fields(order, {
            "key": ("questKey", "str"), "name": ("questName", "str"),
            "description": ("questDescription", "str"), "requester": ("requester", "str"),
            "order_type": ("orderType", "str"), "special_rule": ("specialRule", "str"),
            "due_date": ("dueDate", "int"), "duration": ("duration", "str"),
            "state": ("questState", "str"), "ready_for_removal": ("readyForRemoval", "bool"),
        }),
    }
    participant_ids = _parse_scalar_list(child(order, "participantsIDs"))
    unclaimed_ids = _parse_scalar_list(child(order, "unclaimedRewardsIDs"))
    result["participant_ids"] = ["<已隐藏>" for _ in participant_ids] if redact else participant_ids
    result["unclaimed_reward_ids"] = ["<已隐藏>" for _ in unclaimed_ids] if redact else unclaimed_ids

    objectives: list[JSONDict] = []
    for objective in children(order, "objectives"):
        if as_bool(attribute(objective, "nil")):
            continue
        row: JSONDict = {
            "type": type_name(objective),
            **_optional_scalar_fields(objective, {
                "current_count": ("currentCount", "int"), "max_count": ("maxCount", "int"),
                "description": ("description", "str"), "fail_on_completion": ("failOnCompletion", "bool"),
                "drop_box": ("dropBox", "str"), "drop_box_location": ("dropBoxGameLocation", "str"),
                "minimum_capacity": ("minimumCapacity", "int"), "confirmed": ("confirmed", "bool"),
                "use_shipment_value": ("useShipmentValue", "bool"),
            }),
        }
        tags = _element_to_json(child(objective, "acceptableContextTagSets"))
        if tags not in (None, {}, ""):
            row["acceptable_context_tag_sets"] = tags
        drop_box_tile = _parse_vector(child(objective, "dropBoxTileLocation"))
        if drop_box_tile:
            row["drop_box_tile"] = drop_box_tile
        objectives.append(row)
    result["objectives"] = objectives

    rewards: list[JSONDict] = []
    for reward in children(order, "rewards"):
        if as_bool(attribute(reward, "nil")):
            continue
        row: JSONDict = {"type": type_name(reward)}
        for output_name, tags, converter in (
            ("amount", ("amount", "Amount"), as_int),
            ("multiplier", ("multiplier", "Multiplier"), as_float),
            ("friendship_amount", ("friendshipAmount", "FriendshipAmount"), as_int),
            ("gem_amount", ("gemAmount", "gems", "Gems"), as_int),
        ):
            node = _first_child(reward, tags)
            if node is not None:
                row[output_name] = converter(first_leaf_text(node))
        row.update(_optional_scalar_fields(reward, {
            "target_name": (("targetName", "TargetName"), "str"),
            "mail": (("mail", "mailToSend", "Mail"), "str"),
            "no_letter": ("noLetter", "bool"), "host_only": ("host", "bool"),
        }))
        granted_mails = _parse_scalar_list(child(reward, "grantedMails"))
        if granted_mails:
            row["granted_mails"] = granted_mails
        if row["type"] == "FriendshipReward" and "amount" in row:
            row["friendship_amount"] = row.pop("amount")
        elif row["type"] == "GemsReward" and "amount" in row:
            row["gem_amount"] = row.pop("amount")
        rewards.append(row)
    result["rewards"] = rewards
    donated = [item for item in (_parse_item(node) for node in children(child(order, "donatedItems"))) if item]
    if donated:
        result["donated_items"] = donated
    mod_data = _parse_generic_dictionary(child(order, "modData"))
    if mod_data:
        result["mod_data"] = mod_data
    return result


def _parse_special_orders(container: Any, redact: bool) -> list[JSONDict]:
    return [
        _parse_special_order(node, redact)
        for node in children(container)
        if not as_bool(attribute(node, "nil"))
    ]


def _parse_location_weather(root: Any) -> JSONDict:
    result: JSONDict = {}
    for key, wrapper in dictionary_items(child(root, "locationWeather")):
        weather = _unwrap_serialized_value(wrapper)
        row = _optional_scalar_fields(weather, {
            "raining": (("isRaining", "IsRaining"), "bool"),
            "snowing": (("isSnowing", "IsSnowing"), "bool"),
            "lightning": (("isLightning", "IsLightning"), "bool"),
            "debris_weather": (("isDebrisWeather", "IsDebrisWeather"), "bool"),
            "tomorrow_code": (("weatherForTomorrow", "WeatherForTomorrow"), "int"),
            "weather_id": (("weather", "Weather"), "str"),
        })
        result[key] = row
    return result


def _parse_global_inventories(root: Any) -> JSONDict:
    result: JSONDict = {}
    for key, value in dictionary_items(child(root, "globalInventories")):
        candidates = [
            node for node in descendants(value)
            if local_name(node.tag) in {"Item", "Object"}
        ]
        result[key] = [item for item in (_parse_item(node) for node in candidates) if item]
    return result


def _parse_team_state(root: Any, redact: bool) -> JSONDict:
    farmer_friendships = _parse_generic_dictionary(child(root, "farmerFriendships"), redact_keys=redact)
    cellar_assignments = _parse_generic_dictionary(child(root, "cellarAssignments"), redact_keys=redact)
    if redact:
        farmer_friendships = {key: "<已隐藏>" for key in farmer_friendships}
        cellar_assignments = {key: "<已隐藏>" for key in cellar_assignments}
    return {
        "active_special_orders": _parse_special_orders(child(root, "specialOrders"), redact),
        "available_special_orders": _parse_special_orders(child(root, "availableSpecialOrders"), redact),
        "accepted_special_order_types": _parse_scalar_list(child(root, "acceptedSpecialOrderTypes")),
        "global_inventories": _parse_global_inventories(root),
        "farmer_friendships": farmer_friendships,
        "cellar_assignments": cellar_assignments,
    }


def _parse_world_parameters(root: Any) -> JSONDict:
    result = _optional_scalar_fields(root, {
        "lost_books_found": ("lostBooksFound", "int"),
        "mini_shipping_bins_obtained": ("miniShippingBinsObtained", "int"),
        "mine_shrine_activated": ("mineShrineActivated", "bool"),
        "skull_shrine_activated": ("skullShrineActivated", "bool"),
        "golden_coconut_cracked": ("goldenCoconutCracked", "bool"),
        "parrot_platforms_unlocked": ("parrotPlatformsUnlocked", "bool"),
        "farm_perfect": ("farmPerfect", "bool"),
        "visits_until_year_one_guarantee": ("visitsUntilY1Guarantee", "int"),
        "shuffle_mine_chests": ("shuffleMineChests", "str"),
        "highest_player_limit": ("highestPlayerLimit", "int"),
        "move_building_permission_mode": ("moveBuildingPermissionMode", "int"),
        "use_legacy_random": ("useLegacyRandom", "bool"),
        "latest_id": ("latestID", "str"),
        "lowest_mine_level": ("mine_lowestLevelReached", "int"),
        "lowest_mine_level_for_order": ("mine_lowestLevelReachedForOrder", "int"),
        "skull_cavern_difficulty": ("skullCavesDifficulty", "int"),
        "mines_difficulty": ("minesDifficulty", "int"),
        "current_gem_bird_index": ("currentGemBirdIndex", "int"),
        "treasure_totems_used": ("treasureTotemsUsed", "int"),
        "raccoon_bundle_season": ("seasonOfCurrentRaccoonBundle", "int"),
        "days_at_last_raccoon_bundle": ("daysPlayedWhenLastRaccoonBundleWasFinished", "int"),
        "last_applied_save_fix": ("lastAppliedSaveFix", "int"),
    })
    result["broadcasted_mail"] = _parse_scalar_list(child(root, "broadcastedMail"))
    result["constructed_buildings"] = _parse_scalar_list(child(root, "constructedBuildings"))
    result["found_buried_nuts"] = _parse_generic_dictionary(child(root, "foundBuriedNuts"))
    result["checked_garbage"] = _parse_generic_dictionary(child(root, "checkedGarbage"))
    return result


def _parse_bundles(root: Any, locations_node: Any) -> list[JSONDict]:
    """Read Community Center bundle state and join it to ``bundleData``.

    Save layouts differ here: older saves can put ``bundles`` directly under
    ``SaveGame``, while current 1.6 saves keep it on the ``CommunityCenter``
    location.  The latter was the reason a valid current save could produce an
    empty bundle table.

    Some 1.6 serializers retain one boolean for each token in the bundle's
    ``item quantity quality`` triples.  ``bundleData`` is the authoritative
    shape of an ingredient list, so use its first boolean per triple instead
    of presenting three storage booleans as three donated items.
    """

    state_container = child(root, "bundles")
    state_parent = root if state_container is not None else None
    if state_container is None:
        # Location nodes are usually named GameLocation, but examining direct
        # children rather than relying on the runtime XML tag also covers
        # serializer variants and modded subclasses.
        for location in children(locations_node):
            candidate = child(location, "bundles")
            if candidate is None:
                continue
            state_container, state_parent = candidate, location
            if child_text(location, "name") == "CommunityCenter":
                break
    if state_container is None:
        return []

    definitions: dict[str, tuple[str, str]] = {}
    for source_key, value in dictionary_items(child(root, "bundleData")):
        bundle_id = source_key.rsplit("/", 1)[-1]
        definitions[bundle_id] = (source_key, first_leaf_text(value))
    rewards = {
        key: as_bool(first_leaf_text(value))
        for key, value in dictionary_items(child(state_parent, "bundleRewards"))
    }

    bundles: list[JSONDict] = []
    for bundle_id, value in dictionary_items(state_container):
        raw_states = [as_bool(item) for item in leaf_values(value, {"boolean"})]
        source_key, definition = definitions.get(bundle_id, ("", ""))
        fields = definition.split("/") if definition else []
        ingredient_tokens = fields[2].split() if len(fields) > 2 else []
        ingredient_count = len(ingredient_tokens) // 3 if len(ingredient_tokens) % 3 == 0 else 0

        # Without a bundle definition (old saves/custom data unavailable),
        # raw storage slots remain the best available representation.
        states = raw_states[:ingredient_count] if ingredient_count and len(raw_states) >= ingredient_count else raw_states
        required_slots = ingredient_count or len(states)
        if len(fields) > 4 and fields[4]:
            required_slots = as_int(fields[4], required_slots)
        required_slots = min(max(0, required_slots), len(states))
        completed_slots = sum(states)
        room = source_key.rsplit("/", 1)[0] if "/" in source_key else ""
        name = fields[0] if fields else ""
        localized_name = fields[6] if len(fields) > 6 and fields[6] else ""
        ingredients: list[JSONDict] = []
        for index in range(ingredient_count):
            raw_id, amount, quality = ingredient_tokens[index * 3 : index * 3 + 3]
            item_id = normalize_item_id(raw_id)
            ingredients.append({
                "id": item_id,
                "raw_id": raw_id,
                "name": data.ITEM_NAMES.get(item_id, raw_id),
                "amount": as_int(amount, 1),
                "quality": as_int(quality),
                "donated": states[index] if index < len(states) else False,
            })
        bundles.append({
            "id": bundle_id,
            "room": room,
            "name": name,
            "localized_name": localized_name,
            "slots": len(states),
            "completed_slots": completed_slots,
            "required_slots": required_slots,
            "complete": bool(states) and completed_slots >= required_slots,
            "reward_collected": rewards.get(bundle_id, False),
            "raw_slots": len(raw_states),
            "items": ingredients,
        })
    return sorted(bundles, key=lambda row: (0, int(row["id"])) if row["id"].lstrip("-").isdigit() else (1, row["id"]))


def _parse_world(root: Any, version: str, redact: bool) -> JSONDict:
    locations_node = child(root, "locations")
    location_nodes = children(locations_node, "GameLocation")
    locations = []

    def visit_location(node: Any, parent: str = "", building: str = "") -> None:
        row = _parse_location(node, redact)
        row["parent_location"] = parent
        row["display_name"] = f"{parent} / {building} / {row['name']}" if parent else row["name"]
        locations.append(row)
        for structure in children(child(node, "buildings")):
            interior = child(structure, "indoors")
            if interior is None or as_bool(attribute(interior, "nil")):
                continue
            if not len(interior):
                continue
            label = child_text(structure, "buildingType") or type_name(structure)
            label += f" [{child_text(structure, 'tileX')}, {child_text(structure, 'tileY')}]"
            visit_location(interior, row["display_name"], label)

    for node in location_nodes:
        visit_location(node)

    buildings: list[JSONDict] = []
    for location in locations:
        buildings.extend(location["buildings"])
    animals_seen: set[int] = set()
    animals: list[JSONDict] = []
    for node in descendants(locations_node, "FarmAnimal"):
        if id(node) not in animals_seen:
            animals_seen.add(id(node))
            animals.append(_parse_animal(node, redact))
    pets = []
    children_npcs = []
    npc_roster: list[JSONDict] = []
    for node in descendants(locations_node, "NPC"):
        kind = type_name(node)
        npc_name = child_text(node, "name")
        if npc_name:
            npc_roster.append({
                "name": "<已隐藏>" if redact and kind == "Child" else npc_name,
                "type": kind,
                "datable": as_bool(child_text(node, "datable")),
            })
        if kind in {"Pet", "Cat", "Dog"}:
            pets.append(_parse_animal(node, redact))
        elif kind == "Child":
            children_npcs.append({"name": "<已隐藏>" if redact else child_text(node, "name"), "age": as_int(child_text(node, "Age"))})

    museum_ids: set[str] = set()
    for location in location_nodes:
        if type_name(location) == "LibraryMuseum":
            for _, value in dictionary_items(child(location, "museumPieces")):
                museum_ids.add(normalize_item_id(first_leaf_text(value)))
    museum_catalog = {**data.MUSEUM_ARTIFACTS, **data.MUSEUM_MINERALS}
    missing_museum = sorted(set(museum_catalog) - museum_ids, key=lambda item: museum_catalog[item])

    bundles = _parse_bundles(root, locations_node)

    completed_orders = sorted(set(leaf_values(first_descendant(root, "completedSpecialOrders"), {"string"})))
    world_state_ids = sorted(set(leaf_values(child(root, "worldStateIDs"), {"string"})))
    nut_tracker = sorted(set(leaf_values(child(root, "collectedNutTracker"), {"string"})))
    limited_nuts = {key: as_int(first_leaf_text(value)) for key, value in dictionary_items(child(root, "limitedNutDrops"))}
    walnut_sources = []
    for key, total, name, kind in data.GOLDEN_WALNUT_SOURCES:
        if kind == "tracker":
            found = total if key in nut_tracker else 0
        elif kind == "limited":
            found = min(total, max(0, limited_nuts.get(key, 0)))
        else:
            found = int(as_bool(child_text(root, "goldenCoconutCracked")))
        walnut_sources.append({"id": key, "name": name, "found": found, "total": total, "remaining": total - found})
    custom_text = {
        "sam_band_name": "<已隐藏>" if redact and child_text(root, "samBandName") else child_text(root, "samBandName"),
        "elliott_book_name": "<已隐藏>" if redact and child_text(root, "elliottBookName") else child_text(root, "elliottBookName"),
    }
    dish = _parse_item(child(root, "dishOfTheDay"))
    return {
        "locations": locations,
        "location_count": len(locations),
        "buildings": buildings,
        "building_count": len(buildings),
        "animals": animals,
        "animal_count": len(animals),
        "pets": pets,
        "children": children_npcs,
        "npc_roster": npc_roster,
        "base_villagers_present": sorted({
            child_text(node, "name") for node in descendants(locations_node, "NPC")
            if child_text(node, "name") in data.perfection_npcs_for_version(version)
        }),
        "museum": {
            "donated_count": len(museum_ids & set(museum_catalog)), "base_total": len(museum_catalog),
            "donated": [{"id": key, "name": museum_catalog.get(key, "未知/模组藏品")} for key in sorted(museum_ids)],
            "missing": [{"id": key, "name": museum_catalog[key]} for key in missing_museum],
        },
        "bundles": bundles,
        "completed_special_orders": completed_orders,
        "team": _parse_team_state(root, redact),
        "world_state_ids": world_state_ids,
        "custom_text": custom_text,
        "dish_of_the_day": dish,
        "location_weather": _parse_location_weather(root),
        "parameters": _parse_world_parameters(root),
        "options": _element_to_json(child(root, "options")) or {},
        "mine_permanent_changes": _element_to_json(child(root, "mine_permanentMineChanges")) or {},
        "junimo_kart_leaderboards": _element_to_json(child(root, "junimoKartLeaderboards")) or {},
        "raccoon_bundles": _element_to_json(child(root, "raccoonBundles")) or {},
        "golden_walnuts": {
            "found": as_int(child_text(root, "goldenWalnutsFound")),
            "currently_held": as_int(child_text(root, "goldenWalnuts")),
            "tracker_markers": nut_tracker,
            "sources": walnut_sources,
            "joja_parrot_used": as_bool(child_text(root, "activatedGoldenParrot")),
        },
        "perfection_waivers": as_int(child_text(root, "perfectionWaivers")),
        "raccoons_helped": as_int(child_text(root, "timesFedRaccoons")),
    }


def _diagnostics(root: Any) -> JSONDict:
    counter: Counter[str] = Counter()
    max_depth = 0
    namespaces: set[str] = set()
    stack = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        counter[local_name(node.tag)] += 1
        max_depth = max(max_depth, depth)
        if node.tag.startswith("{"):
            namespaces.add(node.tag[1:].split("}", 1)[0])
        stack.extend((child_node, depth + 1) for child_node in children(node))
    return {
        "element_count": sum(counter.values()),
        "unique_tag_count": len(counter),
        "max_depth": max_depth,
        "namespaces": sorted(namespaces),
        "most_common_tags": [{"tag": tag, "count": count} for tag, count in counter.most_common(30)],
    }


def _redact_embedded_owner_ids(value: Any) -> None:
    """Hide owner/home identifiers introduced by detailed nested item parsing."""

    if isinstance(value, dict):
        for key, nested in value.items():
            if key in {"owner_id", "home_id", "pet_guid", "horse_id"} and nested not in (None, ""):
                value[key] = "<已隐藏>"
            else:
                _redact_embedded_owner_ids(nested)
    elif isinstance(value, list):
        for nested in value:
            _redact_embedded_owner_ids(nested)


def _perfection(players: list[JSONDict], world: JSONDict, version: str) -> JSONDict:
    if data.version_tuple(version) < (1, 5, 0):
        return {"available": False, "reason": "完美度系统从游戏 1.5 开始提供"}

    building_types = {building["type"] for building in world["buildings"]}
    obelisk_names = {"Earth Obelisk", "Water Obelisk", "Desert Obelisk", "Island Obelisk"}
    obelisks = len(building_types & obelisk_names)
    gold_clock = "Gold Clock" in building_types

    def best_ratio(path: tuple[str, ...], numerator: str, denominator: str) -> tuple[float, str]:
        best, who = 0.0, ""
        for player in players:
            node: Any = player
            for key in path:
                node = node[key]
            total = node.get(denominator, 0)
            ratio = min(1.0, node.get(numerator, 0) / total) if total else 0.0
            if ratio > best:
                best, who = ratio, player["identity"]["name"]
        return best, who

    shipping_best = best_ratio(("collections", "shipping_summary"), "base_shipped", "base_total")
    cooking_best = best_ratio(("recipes", "cooking"), "base_cooked_count", "base_total")
    crafting_best = best_ratio(("recipes", "crafting"), "base_crafted_count", "base_total")
    fishing_best = best_ratio(("collections", "fishing_summary"), "base_caught", "base_total")
    skill_best = (0.0, "")
    social_best = (0.0, "")
    monster_complete = any(player["monsters"]["all_goals_complete"] for player in players)
    stardrops_complete = any(player["stardrops"]["complete"] for player in players)
    for player in players:
        farmer_level = sum(min(10, skill["level"]) for skill in player["skills"]) // 2
        skill_ratio = min(1.0, farmer_level / 25)
        if skill_ratio > skill_best[0]:
            skill_best = (skill_ratio, player["identity"]["name"])
        friendship_points = {row["name"]: row["points"] for row in player["friendships"]}
        required_npcs = set(world["base_villagers_present"]) or data.perfection_npcs_for_version(version)
        maxed = sum(
            friendship_points.get(name, 0) >= (2000 if name in data.DATABLE_NPCS else 2500)
            for name in required_npcs
        )
        social_ratio = maxed / len(required_npcs)
        if social_ratio > social_best[0]:
            social_best = (social_ratio, player["identity"]["name"])
    walnut_ratio = min(1.0, world["golden_walnuts"]["found"] / 130)
    raw = (
        obelisks + (10 if gold_clock else 0) + (10 if monster_complete else 0) + (10 if stardrops_complete else 0)
        + 15 * shipping_best[0] + 11 * social_best[0] + 10 * cooking_best[0] + 10 * crafting_best[0]
        + 10 * fishing_best[0] + 5 * walnut_ratio + 5 * skill_best[0]
    )
    waivers = world["perfection_waivers"]
    components = [
        ("基础出货", 15, shipping_best[0], shipping_best[1], ""),
        ("农场方尖碑", 4, obelisks / 4, "全局", ""),
        ("黄金时钟", 10, 1.0 if gold_clock else 0.0, "全局", ""),
        ("怪物讨伐目标", 10, 1.0 if monster_complete else 0.0, "多人最佳", ""),
        ("挚友", 11, social_best[0], social_best[1], "可约会 NPC 按 8 心，其余按 10 心"),
        ("技能", 5, skill_best[0], skill_best[1], ""),
        ("星之果实", 10, 1.0 if stardrops_complete else 0.0, "多人最佳", ""),
        ("烹饪", 10, cooking_best[0], cooking_best[1], ""),
        ("制作", 10, crafting_best[0], crafting_best[1], ""),
        ("钓鱼", 10, fishing_best[0], fishing_best[1], ""),
        ("金色核桃", 5, walnut_ratio, "全局", ""),
    ]
    return {
        "available": True,
        "estimated_percent": round(min(100.0, raw + waivers), 2),
        "raw_estimated_percent": round(raw, 2),
        "waivers": waivers,
        "is_exact": False,
        "caveat": "这是基于 1.6 基础内容清单的离线估算；模组与后续游戏更新可能改变参与计算的内容。",
        "components": [
            {"name": name, "weight": weight, "ratio": round(ratio, 4), "points": round(weight * ratio, 2), "best_player": who, "note": note}
            for name, weight, ratio, who, note in components
        ],
    }


def _grandpa_evaluation(host: JSONDict | None, world: JSONDict) -> JSONDict:
    """Reproduce the transparent point calculation used by Grandpa's shrine."""

    if host is None:
        return {"available": False}
    money = host["vitals"]["total_money_earned"]
    if money >= 1_000_000:
        money_points = 7
    elif money >= 500_000:
        money_points = 5
    elif money >= 300_000:
        money_points = 4
    elif money >= 200_000:
        money_points = 3
    elif money >= 100_000:
        money_points = 2
    elif money >= 50_000:
        money_points = 1
    else:
        money_points = 0

    achievement_ids = {row["id"] for row in host["achievements"]}
    relevant = {5: "完整收藏", 26: "垂钓大师", 34: "全部货物"}
    achievement_points = sum(item in achievement_ids for item in relevant)
    mail = set(host["mail_received"])
    events = set(host["events_seen"])
    cc_rooms = {"ccBoilerRoom", "ccCraftsRoom", "ccPantry", "ccFishTank", "ccVault", "ccBulletin"}
    cc_rooms_done = len(cc_rooms & mail)
    cc_ceremony = "191393" in events
    cc_points = 3 if cc_ceremony else (1 if cc_rooms_done == 6 else 0)
    skill_total = sum(row["level"] for row in host["skills"])
    skill_points = 2 if skill_total >= 50 else (1 if skill_total >= 30 else 0)
    high_friendships = sum(row["points"] >= 1975 for row in host["friendships"])
    friendship_points = 2 if high_friendships >= 10 else (1 if high_friendships >= 5 else 0)
    pet_love = max((pet["friendship"] for pet in world["pets"]), default=0)
    if "petLoveMessage" in mail:
        pet_love = max(1000, pet_love)
    pet_points = 1 if pet_love >= 999 else 0
    marriage_points = 1 if host["identity"]["spouse"] and host["vitals"]["house_upgrade_level"] >= 2 else 0
    rusty_key = host["powers"]["has_rusty_key"]
    skull_key = host["powers"]["has_skull_key"]
    key_points = int(rusty_key) + int(skull_key)
    total = money_points + achievement_points + cc_points + skill_points + friendship_points + pet_points + marriage_points + key_points
    predicted_candles = 4 if total >= 12 else (3 if total >= 8 else (2 if total >= 4 else 1))
    current_candles = next((row["grandpa_score"] for row in world["locations"] if row["type"] == "Farm" and row["grandpa_score"] >= 0), -1)
    return {
        "available": True,
        "points": total,
        "maximum_points": 21,
        "predicted_candles": predicted_candles,
        "current_candles": current_candles,
        "components": [
            {"name": "累计收入", "points": money_points, "maximum": 7, "detail": f"{money:,}g"},
            {"name": "相关成就", "points": achievement_points, "maximum": 3, "detail": "、".join(name for item, name in relevant.items() if item in achievement_ids)},
            {"name": "社区中心", "points": cc_points, "maximum": 3, "detail": f"房间 {cc_rooms_done}/6；庆典 {'是' if cc_ceremony else '否'}"},
            {"name": "技能", "points": skill_points, "maximum": 2, "detail": f"总等级 {skill_total}"},
            {"name": "关系", "points": friendship_points, "maximum": 2, "detail": f"约 8 心关系 {high_friendships}"},
            {"name": "宠物", "points": pet_points, "maximum": 1, "detail": f"最高好感 {pet_love}"},
            {"name": "婚姻与房屋", "points": marriage_points, "maximum": 1, "detail": f"升级 {host['vitals']['house_upgrade_level']}"},
            {"name": "生锈钥匙", "points": int(rusty_key), "maximum": 1, "detail": ""},
            {"name": "头骨钥匙", "points": int(skull_key), "maximum": 1, "detail": ""},
        ],
    }


def _system_progress(players: list[JSONDict], world: JSONDict) -> JSONDict:
    host = players[0] if players else None
    mail = set(host["mail_received"]) if host else set()
    events = set(host["events_seen"]) if host else set()
    cc_rooms = (
        ("ccBoilerRoom", "锅炉房", "Boiler Room"),
        ("ccCraftsRoom", "工艺室", "Crafts Room"),
        ("ccPantry", "茶水间", "Pantry"),
        ("ccFishTank", "鱼缸", "Fish Tank"),
        ("ccVault", "金库", "Vault"),
        ("ccBulletin", "布告栏", "Bulletin Board"),
    )
    rooms: list[JSONDict] = []
    community_bundles: list[JSONDict] = []
    for flag, name, room_key in cc_rooms:
        bundle_rows = [row for row in world["bundles"] if row.get("room") == room_key]
        community_bundles.extend(bundle_rows)
        from_bundle_data = bool(bundle_rows)
        bundles_complete = sum(row["complete"] for row in bundle_rows)
        rooms.append({
            "flag": flag,
            "name": name,
            "complete": bundles_complete == len(bundle_rows) if from_bundle_data else flag in mail,
            "bundle_count": len(bundle_rows),
            "bundles_complete": bundles_complete,
            "completion_source": "bundle_state" if from_bundle_data else "mail_flag",
        })
    island = host["powers"]["island_upgrades"] if host else []
    return {
        "community_center": {
            "joja_member": "JojaMember" in mail,
            "rooms": rooms,
            "rooms_complete": sum(row["complete"] for row in rooms),
            "bundles_complete": sum(row["complete"] for row in community_bundles),
            "bundles_total": len(community_bundles),
            "reopening_seen": "191393" in events,
            "route_complete": "191393" in events or all(row["complete"] for row in rooms),
        },
        "island_upgrades": {
            "purchased": sum(row["purchased"] for row in island), "total": len(island),
            "remaining_walnut_cost": sum(row["cost"] for row in island if not row["purchased"]), "items": island,
        },
        "special_orders": {
            "completed_count": len(world["completed_special_orders"]),
            "active_count": len(world.get("team", {}).get("active_special_orders", [])),
            "available_count": len(world.get("team", {}).get("available_special_orders", [])),
            "ids": world["completed_special_orders"],
        },
        "grandpa": _grandpa_evaluation(host, world),
    }


def parse_loaded_save(loaded: LoadedSave, *, redact: bool = False) -> JSONDict:
    """Parse a loaded XML tree into the public normalized schema."""

    root = loaded.root
    version, version_label = _version(root)
    player_nodes = _player_elements(root)
    players = [_parse_player(node, root, role, version, index, redact) for index, (role, node) in enumerate(player_nodes)]
    host = players[0] if players else None
    world = _parse_world(root, version, redact)
    milliseconds = as_int(child_text(player_nodes[0][1], "millisecondsPlayed")) if player_nodes else 0
    farm_name_raw = child_text(player_nodes[0][1], "farmName") if player_nodes else ""
    unique_id = child_text(root, "uniqueIDForThisGame")
    save = {
        "game_version": version,
        "game_version_label": version_label,
        "farm_name": "<已隐藏>" if redact else farm_name_raw,
        "farm_type_id": child_text(root, "whichFarm"),
        "farm_type": data.FARM_TYPES.get(child_text(root, "whichFarm"), f"未知/模组农场 ({child_text(root, 'whichFarm')})"),
        "date": {
            "year": as_int(child_text(root, "year")), "season": child_text(root, "currentSeason"),
            "season_zh": data.SEASONS.get(child_text(root, "currentSeason"), child_text(root, "currentSeason")),
            "day": as_int(child_text(root, "dayOfMonth")), "days_played": as_int((host or {}).get("stats", {}).get("daysPlayed", 0)),
        },
        "time_of_day": as_int(child_text(root, "timeOfDay")),
        "play_time_ms": milliseconds,
        "play_time_minutes": milliseconds // 60_000,
        "unique_game_id": "<已隐藏>" if redact and unique_id else unique_id,
        "player_count": len(players),
        "separate_wallets": as_bool(child_text(player_nodes[0][1], "useSeparateWallets")) if player_nodes else False,
        "weather": {
            "raining": as_bool(child_text(root, "isRaining")), "lightning": as_bool(child_text(root, "isLightning")),
            "snowing": as_bool(child_text(root, "isSnowing")), "debris_weather": as_bool(child_text(root, "isDebrisWeather")),
            "tomorrow_code": as_int(child_text(root, "weatherForTomorrow")), "daily_luck": as_float(child_text(root, "dailyLuck")),
        },
    }
    source_display = "<已隐藏>" if redact else str(loaded.source)
    result: JSONDict = {
        "schema_version": "1.2",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "metadata": {
            "source": source_display, "source_kind": loaded.source_kind, "compression": loaded.compression,
            "source_bytes": loaded.compressed_bytes, "xml_bytes": loaded.xml_bytes,
            "sha256": "<已隐藏>" if redact else loaded.sha256, "redacted": redact,
        },
        "save": save,
        "players": players,
        "world": world,
        "diagnostics": _diagnostics(root),
        "warnings": [],
    }
    if not players:
        result["warnings"].append("未找到主玩家节点；此存档可能已损坏或来自不兼容的模组。")
    if data.version_tuple(version) > (1, 6, 99):
        result["warnings"].append(f"存档版本 {version} 高于本工具验证过的 1.6 系列；未知字段仍会保留在诊断统计中。")
    result["perfection"] = _perfection(players, world, version)
    result["progress"] = _system_progress(players, world)
    if redact:
        if result["world"].get("parameters", {}).get("latest_id"):
            result["world"]["parameters"]["latest_id"] = "<已隐藏>"
        _redact_embedded_owner_ids(result)
    return result


def parse_save(path: str | Path, *, redact: bool = False, max_bytes: int = DEFAULT_MAX_BYTES) -> JSONDict:
    """Load and parse ``path``. This is the simplest library entry point."""

    return parse_loaded_save(load_save(path, max_bytes=max_bytes), redact=redact)
