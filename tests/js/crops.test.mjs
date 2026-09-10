import test from 'node:test';
import assert from 'node:assert/strict';
import {CROPS} from '../../src/stardew_save_tool/web/static/crops/data.js';
import {calculate, DEFAULTS, growthDays, qualityRatios} from '../../src/stardew_save_tool/web/static/crops/engine.js';
const crop = id => CROPS.find(row => row.id === id);
const result = (id, options = {}) => calculate({quality: '0', extra: false, ...options}).find(row => row.id === id);

test('planting and final day boundaries; repeated seed costs', () => {
  const parsnip = result('parsnip');
  assert.deepEqual(parsnip.dates, [5, 9, 13, 17, 21, 25]);
  assert.equal(parsnip.revenue, 210);
  assert.equal(parsnip.seedCost, 120);
  assert.equal(parsnip.profit, 90);
  assert.equal(result('parsnip', {startDay: 24}).harvests, 1);
  assert.equal(result('parsnip', {startDay: 25}).harvests, 0);
  assert.equal(result('parsnip', {startDay: 25}).profit, -20);
});
test('regrowing plants buy seeds once and respect season survival', () => {
  const berry = result('strawberry', {startDay: 13});
  assert.deepEqual(berry.dates, [21, 25]);
  assert.equal(berry.seedCost, 100);
  assert.equal(berry.profit, 140);
  assert.equal(result('corn', {season: 1, crossSeason: true}).harvests, 11);
  assert.equal(result('blueberry', {season: 1, crossSeason: true}).harvests, 4);
  assert.equal(result('ancientfruit', {buySeed: false}).harvests, 0);
  assert.equal(result('ancientfruit', {buySeed: false, crossSeason: true}).harvests, 4);
});
test('quality distribution includes deluxe minimum silver and no negative probabilities', () => {
  assert.deepEqual(qualityRatios(0, 0), [0.9702, 0.0198, 0.01, 0]);
  assert.equal(qualityRatios(10, 3)[0], 0);
  for (let level = 0; level <= 20; level++) for (let fertilizer = 0; fertilizer < 4; fertilizer++) {
    const values = qualityRatios(level, fertilizer);
    assert.ok(values.every(value => value >= 0 && value <= 1));
    assert.ok(Math.abs(values.reduce((a, b) => a + b) - 1) < 1e-12);
  }
});
test('speed affects growth stages while regrowth and tea stay unchanged', () => {
  assert.equal(growthDays(crop('parsnip'), {...DEFAULTS, fertilizer: 'speed'}), 3);
  assert.equal(growthDays(crop('parsnip'), {...DEFAULTS, fertilizer: 'hyper', profession: 'agriculturist'}), 2);
  assert.equal(growthDays(crop('taroroot'), {...DEFAULTS, paddy: true}), 7);
  assert.equal(growthDays(crop('tealeaves'), {...DEFAULTS, fertilizer: 'hyper'}), 20);
  const berry = result('strawberry', {fertilizer: 'deluxeSpeed'});
  assert.equal(berry.dates[1] - berry.dates[0], 4);
  assert.deepEqual(result('tealeaves').dates, [22, 23, 24, 25, 26, 27, 28]);
  for (const row of CROPS) assert.equal(row.phases.reduce((a, b) => a + b), row.growth);
});
test('artisans, coffee batches, dried fruit and raw fallback use distinct prices', () => {
  const wine = result('starfruit', {season: 1, profession: 'artisan', processing: 'keg'});
  assert.equal(wine.revenue, 6300);
  assert.equal(wine.profit, 5500);
  assert.equal(result('pumpkin', {season: 2, processing: 'jar', profession: 'artisan'}).revenue, 1932);
  assert.equal(result('coffeebean', {processing: 'keg', profession: 'artisan', planted: 5}).revenue,
    result('coffeebean', {processing: 'keg', planted: 5}).revenue);
  assert.equal(result('starfruit', {season: 1, planted: 5, processing: 'dryer'}).revenue, 11300);
  assert.equal(result('bluejazz', {processing: 'dryer'}).processing, '不适用，原样出售');
  assert.equal(result('bluejazz', {processing: 'dryer', rawFallback: false}).revenue, 0);
});
test('multi-yield crops only apply chosen quality to the first item', () => {
  const blue = result('blueberry', {season: 1, quality: '3'});
  assert.equal(blue.quantity, 12);
  assert.equal(blue.revenue, 4 * (100 + 50 + 50));
  assert.equal(result('potato', {extra: true}).quantity, 5);
  assert.equal(result('unmilledrice', {level: 0}).quantity, 4.5);
  assert.equal(result('unmilledrice', {level: 10}).quantity, 6);
});
test('unavailable seeds, budgets, free inputs and invalid parameters', () => {
  assert.equal(result('carrot'), undefined);
  assert.equal(result('carrot', {buySeed: false}).roi, null);
  assert.equal(result('parsnip', {planted: 100, budget: 55}).planted, 2);
  assert.equal(result('parsnip', {budget: 10}), undefined);
  assert.equal(calculate({sources: []}).length, 0);
  assert.equal(result('parsnip', {fertilizer: 'basic', fertilizerCost: 100}).fertilizerCost, 100);
  for (const options of [{planted: -1}, {days: Infinity}, {startDay: 0}, {fertilizer: 'bad'}, {processing: 'bad'}]) assert.throws(() => calculate(options));
});
