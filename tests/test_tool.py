from __future__ import annotations

import gzip
import io
import tempfile
import unittest
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from xml.etree import ElementTree

from stardew_save_tool.errors import SaveFormatError, SaveTooLargeError
from stardew_save_tool.cli import main
from stardew_save_tool.loader import load_save, load_save_bytes
from stardew_save_tool.parser import _parse_bundles, parse_loaded_save, parse_save
from stardew_save_tool.xmlutil import child
from stardew_save_tool.reporting import render_html, render_json, render_markdown


FIXTURE = Path(__file__).parent / "fixtures" / "sample_1_6.xml"


class ParserTests(unittest.TestCase):
    def test_community_center_bundles_are_read_from_location_and_collapsed(self) -> None:
        root = ElementTree.fromstring("""
        <SaveGame>
          <bundleData>
            <item><key><string>Pantry/0</string></key><value><string>Spring Crops//24 1 0 188 1 0 190 1 0 192 1 0/0///春季作物</string></value></item>
            <item><key><string>Pantry/4</string></key><value><string>Animal//186 1 0 182 1 0 174 1 0 438 1 0 440 1 0 442 1 0/4/5//动物</string></value></item>
          </bundleData>
          <locations><GameLocation><name>CommunityCenter</name>
            <bundles>
              <item><key><int>0</int></key><value><ArrayOfBoolean><boolean>true</boolean><boolean>true</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean></ArrayOfBoolean></value></item>
              <item><key><int>4</int></key><value><ArrayOfBoolean><boolean>true</boolean><boolean>true</boolean><boolean>true</boolean><boolean>true</boolean><boolean>true</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean><boolean>false</boolean></ArrayOfBoolean></value></item>
            </bundles>
            <bundleRewards><item><key><int>4</int></key><value><boolean>true</boolean></value></item></bundleRewards>
          </GameLocation></locations>
        </SaveGame>
        """)
        bundles = _parse_bundles(root, child(root, "locations"))
        spring, animal = bundles
        self.assertEqual((spring["room"], spring["name"], spring["completed_slots"], spring["slots"]), ("Pantry", "Spring Crops", 2, 4))
        self.assertEqual((spring["required_slots"], spring["complete"], spring["raw_slots"]), (4, False, 12))
        self.assertEqual([item["donated"] for item in spring["items"]], [True, True, False, False])
        self.assertEqual((animal["completed_slots"], animal["slots"], animal["required_slots"]), (5, 6, 5))
        self.assertTrue(animal["complete"])
        self.assertTrue(animal["reward_collected"])

    def test_detailed_parse(self) -> None:
        doc = parse_save(FIXTURE)
        host = doc["players"][0]
        self.assertEqual(doc["save"]["game_version"], "1.6.15")
        self.assertEqual(doc["save"]["player_count"], 2)
        self.assertEqual(host["identity"]["name"], "测试农夫")
        self.assertEqual(host["skills"][0]["calculated_level"], 10)
        self.assertEqual(host["inventory"]["items"][0]["stack"], 42)
        self.assertEqual(host["inventory"]["items"][1]["maximum_damage"], 80)
        self.assertEqual(host["inventory"]["items"][1]["attachments"][0]["name"], "Prismatic Shard")
        self.assertEqual(host["inventory"]["items"][1]["enchantments"][0]["type"], "RubyEnchantment")
        self.assertEqual(host["profile"]["realtime"]["position"], [640, 1280])
        self.assertEqual(host["profile"]["appearance"]["hair"], 22)
        self.assertEqual(host["history"]["last_sleep_point"], [9, 9])
        self.assertEqual(host["history"]["songs_heard"], ["spring1", "VolcanoMines"])
        self.assertTrue(host["equipment"]["shirt"]["dyeable"])
        self.assertEqual(host["equipment"]["shirt"]["clothes_color"]["b"], 60)
        self.assertEqual(host["collections"]["fish_caught"]["145"]["count"], 12)
        self.assertEqual(host["recipes"]["cooking"]["base_cooked_count"], 2)
        self.assertEqual(host["collections"]["shipping_summary"]["base_shipped"], 1)
        self.assertEqual(host["achievements"][1]["name"], "渔夫 Fisherman")
        self.assertEqual(doc["world"]["museum"]["donated_count"], 2)
        self.assertEqual(doc["world"]["animal_count"], 1)
        self.assertEqual(doc["world"]["locations"][0]["crop_count"], 1)
        self.assertEqual(doc["world"]["locations"][0]["chests"][0]["items"][0]["stack"], 999)
        self.assertEqual(doc["world"]["locations"][0]["objects_by_name"][1]["name"], "Keg")
        self.assertEqual(doc["world"]["locations"][0]["machines"][0]["minutes_until_ready"], 120)
        self.assertEqual(doc["world"]["locations"][0]["machines"][0]["held_object"]["name"], "Wine")
        self.assertEqual(doc["world"]["locations"][0]["crops"][0]["fertilizer"], "(O)919")
        self.assertEqual(doc["world"]["locations"][0]["trees"][0]["tile"], [4, 5])
        self.assertEqual(doc["world"]["locations"][0]["resource_clumps"][0]["id"], "600")
        self.assertTrue(doc["world"]["buildings"][1]["special"]["watered"])
        self.assertEqual(doc["world"]["buildings"][2]["special"]["fish_name"], "Sunfish")
        self.assertEqual(doc["world"]["buildings"][2]["special"]["needed_item"]["stack"], 10)
        order = doc["world"]["team"]["available_special_orders"][0]
        self.assertEqual(order["objectives"][1]["drop_box"], "LewisFridge")
        self.assertEqual(order["rewards"][0]["amount"], 2500)
        self.assertTrue(doc["world"]["location_weather"]["Island"]["raining"])
        self.assertEqual(doc["world"]["parameters"]["treasure_totems_used"], 3)
        self.assertEqual(doc["world"]["options"]["musicVolumeLevel"], 0.75)
        self.assertEqual(doc["world"]["base_villagers_present"], ["Leah"])
        self.assertEqual(doc["world"]["bundles"][0]["id"], "0")
        self.assertEqual(doc["world"]["bundles"][0]["slots"], 2)
        self.assertFalse(doc["perfection"]["is_exact"])
        self.assertEqual(doc["progress"]["island_upgrades"]["purchased"], 1)
        self.assertEqual(doc["progress"]["grandpa"]["current_candles"], 3)

    def test_redaction(self) -> None:
        doc = parse_save(FIXTURE, redact=True)
        self.assertEqual(doc["save"]["farm_name"], "<已隐藏>")
        self.assertEqual(doc["players"][0]["identity"]["name"], "玩家 1")
        self.assertEqual(doc["metadata"]["sha256"], "<已隐藏>")
        self.assertEqual(doc["world"]["custom_text"]["sam_band_name"], "<已隐藏>")
        self.assertEqual(doc["world"]["team"]["available_special_orders"][0]["participant_ids"], ["<已隐藏>"])
        self.assertEqual(doc["world"]["buildings"][1]["special"]["pet_guid"], "<已隐藏>")
        self.assertEqual(doc["world"]["locations"][0]["machines"][0]["owner_id"], "<已隐藏>")

    def test_renderers(self) -> None:
        doc = parse_save(FIXTURE)
        markdown = render_markdown(doc)
        self.assertIn("# 星露谷物语精简规划报告", markdown)
        self.assertIn("作物、果树与生产机器", markdown)
        self.assertIn("当前作物状态", markdown)
        self.assertIn("设备放置情况", markdown)
        self.assertNotIn("NPC 名册（完整）", markdown)
        full_markdown = render_markdown(doc, detail="full")
        self.assertIn("太阳鱼（Sunfish）", full_markdown)
        self.assertIn("NPC 名册（完整）", full_markdown)
        self.assertIn("邮件标记（完整）", full_markdown)
        self.assertIn("地点明细", full_markdown)
        self.assertIn("特别订单", markdown)
        self.assertIn("世界参数与游戏设置", full_markdown)
        self.assertIn("尚未烹饪", full_markdown)
        self.assertIn('"schema_version": "1.2"', render_json(doc))
        html = render_html(doc)
        self.assertIn("<!doctype html>", html)
        self.assertIn("<table>", html)

    def test_simplified_cli_and_full_switch(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            summary = Path(temporary) / "summary.html"
            detailed = Path(temporary) / "detailed.md"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main([str(FIXTURE), "-o", str(summary)]), 0)
                self.assertEqual(main([str(FIXTURE), "-o", str(detailed), "--full"]), 0)
            summary_text = summary.read_text(encoding="utf-8")
            detailed_text = detailed.read_text(encoding="utf-8")
            self.assertIn("报告级别：精简（规划上下文）", summary_text)
            self.assertNotIn("NPC 名册（完整）", summary_text)
            self.assertIn("设备放置情况", summary_text)
            self.assertIn("报告级别：详细", detailed_text)
            self.assertIn("NPC 名册（完整）", detailed_text)
            self.assertIn("邮件标记（完整）", detailed_text)

        terminal = io.StringIO()
        with redirect_stdout(terminal):
            self.assertEqual(main([str(FIXTURE), "-o", "-"]), 0)
        self.assertIn("报告级别：精简（规划上下文）", terminal.getvalue())

    def test_cli_has_no_legacy_report_syntax(self) -> None:
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                main(["report", str(FIXTURE)])
            with self.assertRaises(SystemExit):
                main([str(FIXTURE), "--detail", "full"])
            with self.assertRaises(SystemExit):
                main([str(FIXTURE), "--format", "md"])


class LoaderTests(unittest.TestCase):
    def test_load_save_bytes_plain_and_compressed(self) -> None:
        xml = FIXTURE.read_bytes()
        raw_encoder = zlib.compressobj(wbits=-15)
        payloads = {
            "none": xml,
            "gzip": gzip.compress(xml),
            "zlib": zlib.compress(xml),
            "deflate": raw_encoder.compress(xml) + raw_encoder.flush(),
        }
        for label, payload in payloads.items():
            with self.subTest(label=label):
                loaded = load_save_bytes(payload, "榕林小窝_123")
                self.assertEqual(loaded.source, Path("榕林小窝_123"))
                self.assertEqual(loaded.source_kind, "upload")
                self.assertEqual(loaded.compression, label)
                self.assertEqual(loaded.compressed_bytes, len(payload))
                self.assertEqual(loaded.xml_bytes, len(xml))
                self.assertEqual(parse_loaded_save(loaded)["save"]["farm_name"], "青山")

    def test_load_save_bytes_rejects_input_and_expanded_size_limits(self) -> None:
        xml = FIXTURE.read_bytes()
        with self.assertRaises(SaveTooLargeError):
            load_save_bytes(xml, "save", max_bytes=len(xml) - 1)

        compressed_bomb = zlib.compress(b"<SaveGame>" + b" " * 100_000 + b"</SaveGame>")
        self.assertLess(len(compressed_bomb), 10_000)
        with self.assertRaises(SaveTooLargeError):
            load_save_bytes(compressed_bomb, "save", max_bytes=10_000)

    def test_load_save_bytes_sanitizes_traversal_source_names(self) -> None:
        xml = FIXTURE.read_bytes()
        cases = {
            "../../private/save": "save",
            r"..\..\private\save": "save",
            "/var/tmp/": "uploaded_save",
            "..": "uploaded_save",
            "Farm:\x00?.save": "Farm___.save",
        }
        for source_name, expected in cases.items():
            with self.subTest(source_name=source_name):
                loaded = load_save_bytes(xml, source_name)
                self.assertEqual(loaded.source, Path(expected))
                self.assertFalse(loaded.source.is_absolute())
                self.assertEqual(loaded.source.parent, Path("."))

    def test_load_save_bytes_rejects_forbidden_xml(self) -> None:
        payload = b'<!DOCTYPE x [<!ENTITY x "boom">]><SaveGame />'
        with self.assertRaises(SaveFormatError):
            load_save_bytes(payload, "save")

    def test_all_compression_formats(self) -> None:
        xml = FIXTURE.read_bytes()
        raw_encoder = zlib.compressobj(wbits=-15)
        payloads = {"gzip": gzip.compress(xml), "zlib": zlib.compress(xml), "deflate": raw_encoder.compress(xml) + raw_encoder.flush()}
        with tempfile.TemporaryDirectory() as temporary:
            for label, payload in payloads.items():
                with self.subTest(label=label):
                    path = Path(temporary) / label
                    path.write_bytes(payload)
                    self.assertEqual(load_save(path).compression, label)

    def test_zlib_directory_discovery(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "Farm_123"
            directory.mkdir()
            (directory / "SaveGameInfo").write_text("<Farmer><name>x</name></Farmer>", encoding="utf-8")
            (directory / directory.name).write_bytes(zlib.compress(FIXTURE.read_bytes()))
            loaded = load_save(directory)
            self.assertEqual(parse_loaded_save(loaded)["save"]["farm_name"], "青山")

    def test_rejects_doctype_and_decompression_bomb(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            bad = Path(temporary) / "bad"
            bad.write_text('<!DOCTYPE x [<!ENTITY x "boom">]><SaveGame />', encoding="utf-8")
            with self.assertRaises(SaveFormatError):
                load_save(bad)
            bomb = Path(temporary) / "bomb"
            bomb.write_bytes(zlib.compress(b"<SaveGame>" + b" " * 100_000 + b"</SaveGame>"))
            with self.assertRaises(SaveTooLargeError):
                load_save(bomb, max_bytes=10_000)


if __name__ == "__main__":
    unittest.main()
