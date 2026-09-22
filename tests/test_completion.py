from pathlib import Path
from xml.etree import ElementTree as ET

from stardew_save_tool.loader import load_save_bytes
from stardew_save_tool.parser import parse_loaded_save
from stardew_save_tool.reporting import render_markdown

FIXTURE = Path(__file__).parent / 'fixtures' / 'sample_1_6.xml'


def parse(root):
    return parse_loaded_save(load_save_bytes(ET.tostring(root), 'completion.xml'))


def test_all_maps_and_nested_sheds_keep_separate_equipment():
    root = ET.parse(FIXTURE).getroot()
    locations = root.find('locations')
    farm = next(n for n in locations if n.findtext('name') == 'Farm')
    buildings = farm.find('buildings')
    if buildings is None:
        buildings = ET.SubElement(farm, 'buildings')
    machine = '''<objects><item><key><Vector2><X>3</X><Y>4</Y></Vector2></key>
      <value><Object><name>Keg</name><itemId>12</itemId><bigCraftable>true</bigCraftable>
      <readyForHarvest>true</readyForHarvest></Object></value></item></objects>'''
    for x in (12, 24):
        buildings.append(ET.fromstring(f'''<Building><buildingType>Big Shed</buildingType><tileX>{x}</tileX><tileY>9</tileY>
          <indoors><name>Shed</name>{machine}</indoors></Building>'''))
    for name in ('BusStop', 'Railroad'):
        locations.append(ET.fromstring(f'<GameLocation><name>{name}</name>{machine}</GameLocation>'))
    doc = parse(root)
    sheds = [loc for loc in doc['world']['locations'] if loc['name'] == 'Shed']
    assert len(sheds) == 2
    assert len({loc['display_name'] for loc in sheds}) == 2
    assert all(len(loc['machines']) == 1 for loc in sheds)
    report = render_markdown(doc)
    for name in ('BusStop', 'Railroad', 'Big Shed', '[12, 9]', '[24, 9]', '[3, 4]'):
        assert name in report


def test_crop_thresholds_and_walnut_source_counts():
    root = ET.parse(FIXTURE).getroot()
    shipped = root.find('player/basicShipped')
    shipped.clear()
    for key, count in [('24', 14), ('188', 15), ('454', 300)]:
        shipped.append(ET.fromstring(f'<item><key><string>{key}</string></key><value><int>{count}</int></value></item>'))
    limited = root.find('limitedNutDrops')
    if limited is None:
        limited = ET.SubElement(root, 'limitedNutDrops')
    limited.append(ET.fromstring('<item><key><string>Darts</string></key><value><int>9999</int></value></item>'))
    doc = parse(root)
    crops = doc['players'][0]['collections']['crop_shipping']
    assert crops['polyculture_total'] == 28
    assert crops['polyculture_completed'] == 1
    assert crops['monoculture_best']['count'] == 300
    assert next(row for row in crops['crops'] if row['id'] == '24')['remaining'] == 1
    sources = doc['world']['golden_walnuts']['sources']
    assert sum(row['total'] for row in sources) == 130
    assert next(row for row in sources if row['id'] == 'Darts')['found'] == 3
    report = render_markdown(doc)
    for label in ('秘密纸条', '日记残页', '混合栽培', '金色核桃', '尚未烹饪', '尚未制造', '能力书', '成就记录与街机'):
        assert label in report


def test_fertilized_empty_soil_and_planted_soil_are_shown():
    root = ET.parse(FIXTURE).getroot()
    farm = next(n for n in root.find('locations') if n.findtext('name') == 'Farm')
    terrain = farm.find('terrainFeatures')
    terrain.clear()
    for x, fertilizer, crop in ((1, '368', ''), (2, '(O)369', '<crop><indexOfHarvest>24</indexOfHarvest></crop>'), (3, '0', '')):
        terrain.append(ET.fromstring(f'''<item xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
          <key><Vector2><X>{x}</X><Y>5</Y></Vector2></key><value>
          <TerrainFeature xsi:type="HoeDirt"><state>1</state><fertilizer>{fertilizer}</fertilizer>{crop}</TerrainFeature>
          </value></item>'''))
    doc = parse(root)
    farm = next(n for n in doc['world']['locations'] if n['name'] == 'Farm')
    assert farm['fertilized_patch_count'] == 2
    report = render_markdown(doc)
    section = report.split('### 已施肥耕地')[1].split('### 设备放置情况')[0]
    for label in ('基础肥料', '高级肥料', '空耕地', '[1, 5]', '[2, 5]'):
        assert label in section
    assert '[3, 5]' not in section
