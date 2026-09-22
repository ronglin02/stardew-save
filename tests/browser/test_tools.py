"""Optional real Chromium tests: install .[browser], then playwright install chromium."""
from pathlib import Path
import socket
import threading
import time
import zlib

import pytest

playwright = pytest.importorskip('playwright.sync_api')
import uvicorn

ROOT = Path(__file__).parents[2]
SAVE = (ROOT / 'tests/fixtures/sample_1_6.xml').read_bytes()


@pytest.fixture(scope='module')
def site():
    sock = socket.socket()
    sock.bind(('127.0.0.1', 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config('stardew_save_tool.web.app:app', log_level='error', ws='none'))
    thread = threading.Thread(target=server.run, kwargs={'sockets': [sock]}, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    assert server.started
    yield f'http://127.0.0.1:{port}'
    server.should_exit = True
    thread.join(timeout=5)
    sock.close()


@pytest.fixture()
def page(site):
    with playwright.sync_playwright() as manager:
        browser = manager.chromium.launch()
        page = browser.new_page(viewport={'width': 1280, 'height': 900})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        yield page
        browser.close()
        assert not errors


def drop(page, selector, content=SAVE, name='Farm_123456789'):
    data = page.evaluate_handle('''([bytes, name]) => {
      const data = new DataTransfer();
      data.items.add(new File([new Uint8Array(bytes)], name));
      return data;
    }''', [list(content), name])
    page.dispatch_event(selector, 'drop', {'dataTransfer': data})
    data.dispose()


def test_volcano_seed_save_map_and_local_resources(page, site):
    requests = []
    page.on('request', lambda request: requests.append(request))
    page.goto(site + '/volcano')
    playwright.expect(page.locator('#predict-volcano')).to_be_enabled()
    page.locator('[name=volcano-mode][value=seed]').check()
    playwright.expect(page.locator('#volcano-upload')).to_be_hidden()
    page.locator('#seed').fill('123456789')
    page.locator('#days_played').fill('241')
    page.locator('#cracked_coconut').check()
    page.locator('#predict-volcano').click()
    playwright.expect(page.locator('#volcano-results')).to_be_visible()
    expected = page.locator('#goodies').inner_text()
    assert page.locator('.layout-btn').count() >= 10
    page.locator('.layout-btn').nth(1).click()
    playwright.expect(page.locator('#map-canvas')).to_be_visible()
    assert page.evaluate('document.querySelector("#map-canvas").getContext("2d").getImageData(0,0,512,512).data.some(x => x > 0)')
    page.locator('[name=volcano-mode][value=save]').check()
    drop(page, '#volcano-dropzone', zlib.compress(SAVE))
    playwright.expect(page.locator('#save-label')).to_contain_text('青山')
    playwright.expect(page.locator('#days_played')).to_have_value('241')
    assert page.locator('#goodies').inner_text() == expected
    page.locator('#next-day').click()
    playwright.expect(page.locator('#days_played')).to_have_value('242')
    assert all(request.method == 'GET' and request.url.startswith(site + '/') for request in requests)
    assert all(image for image in page.locator('img').evaluate_all('(images) => images.map(i => i.complete && i.naturalWidth > 0)'))


def test_predictor_drag_drop_rejects_bad_files_and_recovers(page, site):
    page.goto(site + '/predictor')
    drop(page, '.predictor-file-picker', b'<Farmer/>', 'SaveGameInfo')
    playwright.expect(page.locator('#parse-error')).to_contain_text('SaveGameInfo')
    drop(page, '.predictor-file-picker', zlib.compress(SAVE))
    playwright.expect(page.locator('#output-container')).to_be_visible(timeout=15000)
    assert page.locator('#parse-error').inner_text() == ''
    drop(page, '.predictor-file-picker', b'<!DOCTYPE SaveGame><SaveGame/>')
    playwright.expect(page.locator('#parse-error')).to_contain_text('XML')
    playwright.expect(page.locator('#output-container')).to_be_hidden()
    drop(page, '.predictor-file-picker', SAVE)
    playwright.expect(page.locator('#output-container')).to_be_visible(timeout=15000)


def test_parser_drag_drop_still_generates_reports(page, site):
    page.goto(site + '/')
    drop(page, '#dropzone')
    page.locator('#parse-button').click()
    playwright.expect(page.locator('#parse-status')).to_contain_text('解析完成', timeout=15000)
    playwright.expect(page.locator('#results')).to_be_visible()
    playwright.expect(page.locator('#preview article')).to_be_visible()
    assert page.locator('#preview').evaluate('(node) => node.tagName') == 'DIV'
    assert page.locator('#preview').bounding_box()['width'] > 1000
    playwright.expect(page.locator('#preview')).to_contain_text('金色核桃')
    page.locator('#preview a[href="#report-全收集与成就检查"]').click()
    assert page.locator('#report-全收集与成就检查').count() == 1
    page.set_viewport_size({'width': 390, 'height': 844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def test_parser_real_save_keeps_full_report_and_download_is_standalone(page, site):
    save = (ROOT / '榕林小窝_446016658')
    if not save.exists():
        pytest.skip('real local save is not present')
    page.goto(site + '/')
    drop(page, '#dropzone', save.read_bytes(), save.name)
    page.locator('#parse-button').click()
    playwright.expect(page.locator('#parse-status')).to_contain_text('解析完成', timeout=30000)
    assert page.locator('#preview table').count() >= 30
    assert len(page.locator('#preview').inner_text()) > 50000
    with page.expect_download() as download:
        page.locator('[data-format="html"]').click()
    path = Path(download.value.path())
    html = path.read_text(encoding='utf-8')
    assert html.count('<table') >= 30
    assert '全收集与成就检查' in html



def test_crops_controls_calculation_csv_and_mobile(page, site):
    page.goto(site + '/crops')
    page.locator('#season').select_option('1')
    page.locator('#quality').select_option('0')
    page.locator('#processing').select_option('keg')
    page.locator('#profession').select_option('artisan')
    page.locator('#crop-filter').fill('杨桃')
    row = page.locator('#crop-rows tr')
    playwright.expect(row).to_have_count(1)
    assert row.locator('td').nth(8).inner_text() == '5,500'
    with page.expect_download() as download:
        page.locator('#export-csv').click()
    assert '杨桃' in Path(download.value.path()).read_text(encoding='utf-8-sig')
    page.locator('#crop-filter').fill('')
    page.locator('#season').select_option('3')
    page.locator('#buySeed').uncheck()
    assert page.locator('#crop-rows').inner_text().startswith('霜瓜')
    for path in ['/', '/predictor', '/volcano', '/crops']:
        page.set_viewport_size({'width': 390, 'height': 844})
        page.goto(site + path)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def test_save_decoding_formats_and_volcano_field_scope(page, site):
    import gzip
    page.goto(site + '/volcano')
    playwright.expect(page.locator('#predict-volcano')).to_be_enabled()
    minimal = '<SaveGame><gameVersion>1.6.3</gameVersion><uniqueIDForThisGame>42</uniqueIDForThisGame><year>2</year><currentSeason>summer</currentSeason><dayOfMonth>1</dayOfMonth><player><mailForTomorrow><string>reachedCaldera%&amp;NL&amp;%</string></mailForTomorrow><mailReceived><string>HasSpecialCharm</string></mailReceived></player><farmhands><Farmer><stats><daysPlayed>999</daysPlayed></stats></Farmer></farmhands></SaveGame>'
    raw = minimal.encode()
    compressor = zlib.compressobj(wbits=-15)
    deflated = compressor.compress(raw) + compressor.flush()
    for content in [raw, gzip.compress(raw), zlib.compress(raw), deflated, minimal.encode('utf-16')]:
        result = page.evaluate('''async bytes => {
          const {settingsFromSave} = await import('/static/volcano/save-settings.js');
          return settingsFromSave(await SaveFile.readXML(new File([new Uint8Array(bytes)], 'Farm')));
        }''', list(content))
        assert result['seed'] == 42
        assert result['days_played'] == 141
        assert result['post_1_6_4'] is False
        assert result['has_caldera'] is True
        assert result['special_charm'] is True
    for raw in [b'<SaveGame>', b'<!DOCTYPE SaveGame><SaveGame/>', b'<Farmer/>', b'garbage']:
        message = page.evaluate('''async bytes => {
          try { await SaveFile.readXML(new File([new Uint8Array(bytes)], 'Farm')); return ''; }
          catch (error) { return error.message; }
        }''', list(raw))
        assert message
    message = page.evaluate('''async () => {
      try { await SaveFile.readXML(new File([new Uint8Array(64 * 1024 * 1024 + 1)], 'Farm')); return ''; }
      catch (error) { return error.message; }
    }''')
    assert '64 MiB' in message
