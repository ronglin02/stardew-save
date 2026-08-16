from __future__ import annotations

import gzip
import io
import tempfile
import unittest
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from stardew_save_tool.errors import SaveFormatError, SaveTooLargeError
from stardew_save_tool.cli import main
from stardew_save_tool.loader import load_save
from stardew_save_tool.parser import parse_loaded_save, parse_save
from stardew_save_tool.reporting import render_html, render_json, render_markdown


FIXTURE = Path(__file__).parent / "fixtures" / "sample_1_6.xml"


class ParserTests(unittest.TestCase):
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
        self.assertIn("# 星露谷物语双语中文存档报告", markdown)
        self.assertIn("防风草（Parsnip）", markdown)
        self.assertNotIn("NPC 名册（完整）", markdown)
        full_markdown = render_markdown(doc, detail="full")
        self.assertIn("太阳鱼（Sunfish）", full_markdown)
        self.assertIn("NPC 名册（完整）", full_markdown)
        self.assertIn("生产机器状态", full_markdown)
        self.assertIn("特别订单与团队共享", markdown)
        self.assertIn("世界参数与游戏设置", markdown)
        self.assertIn("尚未钓到的基础鱼种", full_markdown)
        self.assertIn('"schema_version": "1.1"', render_json(doc))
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
            self.assertIn("报告级别：摘要", summary_text)
            self.assertNotIn("NPC 名册（完整）", summary_text)
            self.assertIn("报告级别：详细", detailed_text)
            self.assertIn("NPC 名册（完整）", detailed_text)

        terminal = io.StringIO()
        with redirect_stdout(terminal):
            self.assertEqual(main([str(FIXTURE), "-o", "-"]), 0)
        self.assertIn("报告级别：摘要", terminal.getvalue())

    def test_cli_has_no_legacy_report_syntax(self) -> None:
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                main(["report", str(FIXTURE)])
            with self.assertRaises(SystemExit):
                main([str(FIXTURE), "--detail", "full"])
            with self.assertRaises(SystemExit):
                main([str(FIXTURE), "--format", "md"])


class LoaderTests(unittest.TestCase):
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
