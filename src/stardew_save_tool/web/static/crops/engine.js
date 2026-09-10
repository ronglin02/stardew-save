/* Deterministic expected-value calculations, independent of the DOM. */
import {CROPS} from './data.js';

export const FERTILIZERS = {
  none: {name: '无', quality: 0, speed: 0, cost: 0},
  basic: {name: '初级肥料', quality: 1, speed: 0, cost: 100},
  quality: {name: '高级肥料', quality: 2, speed: 0, cost: 150},
  deluxe: {name: '顶级肥料', quality: 3, speed: 0, cost: 0},
  speed: {name: '生长激素', quality: 0, speed: 0.1, cost: 100},
  deluxeSpeed: {name: '高级生长激素', quality: 0, speed: 0.25, cost: 150},
  hyper: {name: '顶级生长激素', quality: 0, speed: 0.33, cost: 0}
};
export const DEFAULTS = {
  season: 0, startDay: 1, days: 28, crossSeason: false, planted: 1, budget: 0,
  buySeed: true, sources: ['pierre', 'joja', 'special'], fertilizer: 'none', fertilizerCost: 0,
  level: 0, profession: 'none', quality: 'expected', processing: 'raw', aging: 0,
  paddy: false, extra: true, rawFallback: true
};
const clamp = number => Math.max(0, Math.min(1, number));

export function qualityRatios(level, fertilizer) {
  const goldChance = clamp(0.2 * level / 10 + 0.2 * fertilizer * (level + 2) / 12 + 0.01);
  const iridium = fertilizer >= 3 ? goldChance / 2 : 0;
  const gold = (1 - iridium) * goldChance;
  const silver = (1 - iridium - gold) * (fertilizer >= 3 ? 1 : Math.min(0.75, goldChance * 2));
  return [Math.max(0, 1 - iridium - gold - silver), silver, gold, iridium];
}

export function growthDays(crop, options) {
  if (crop.id === 'tealeaves') return 20;
  let speed = Math.fround(FERTILIZERS[options.fertilizer].speed);
  if (options.paddy && ['taroroot', 'unmilledrice'].includes(crop.id)) speed = Math.fround(speed + Math.fround(0.25));
  if (options.profession === 'agriculturist') speed = Math.fround(speed + Math.fround(0.1));
  const phases = [...crop.phases];
  let remove = Math.ceil(crop.growth * speed);
  // The game removes days across growth phases, at most three passes.
  for (let pass = 0; remove > 0 && pass < 3; pass++) {
    for (let phase = 0; phase < phases.length && remove > 0; phase++) {
      if (phase > 0 || phases[phase] > 1) { phases[phase]--; remove--; }
    }
  }
  return phases.reduce((sum, days) => sum + Math.max(0, days), 0);
}

export function harvestDays(crop, options) {
  const growth = growthDays(crop, options);
  const greenhouse = options.season === 4;
  const end = greenhouse ? options.startDay + options.days - 1 : options.crossSeason ? 56 : 28;
  const seasonAt = day => (options.season + Math.floor((day - 1) / 28)) % 4;
  const dates = [];
  for (let day = options.startDay + growth; day <= end; day += crop.regrow || growth) {
    if (!greenhouse && !crop.seasons.includes(seasonAt(day))) break;
    if (crop.id === 'tealeaves' && (day - 1) % 28 + 1 < 22) continue;
    dates.push(day);
  }
  return dates;
}

function seedPrice(crop, options) {
  const prices = options.sources.map(source => crop.seeds[source]).filter(price => price > 0);
  return prices.length ? Math.min(...prices) : null;
}

function rawPrice(crop, options, fertilizer) {
  const tiller = options.profession !== 'none' && !['coffeebean', 'sweetgemberry'].includes(crop.id) ? 110 : 100;
  const prices = [1, 1.25, 1.5, 2].map(quality => Math.floor(Math.floor(crop.price * quality) * tiller / 100));
  if (crop.id === 'tealeaves') return prices[0];
  if (options.quality !== 'expected') return prices[Number(options.quality)];
  return qualityRatios(options.level, fertilizer.quality).reduce((sum, probability, i) => sum + probability * prices[i], 0);
}

function processedPrice(crop, options) {
  const artisan = options.profession === 'artisan' ? 140 : 100;
  switch (options.processing) {
    case 'jar':
      return crop.type !== 'other' ? {price: Math.floor((crop.price * 2 + 50) * artisan / 100), batch: 1} : null;
    case 'keg': {
      if (crop.id === 'coffeebean') return {price: 150, batch: 5}; // Coffee isn't an artisan good.
      if (crop.type === 'other' && !crop.keg) return null;
      const base = crop.keg || Math.floor(crop.price * (crop.type === 'fruit' ? 3 : 2.25));
      const aging = crop.type === 'fruit' || ['hops', 'wheat'].includes(crop.id) ? [1, 1.25, 1.5, 2][options.aging] : 1;
      return {price: Math.floor(Math.floor(base * aging) * artisan / 100), batch: 1};
    }
    case 'dryer':
      if (crop.type !== 'fruit') return null;
      return {price: Math.floor((crop.id === 'grape' ? 600 : Math.floor(crop.price * 7.5 + 25)) * artisan / 100), batch: 5};
    case 'seeds':
      if (['tealeaves', 'coffeebean'].includes(crop.id) || crop.type === 'other' && !['sunflower', 'sweetgemberry'].includes(crop.id)) return null;
      // 97.51% crop seeds (mean 2), 1.99% mixed seeds (sell 0), 0.5% ancient seeds (sell 30).
      return {price: 0.9751 * 2 * crop.seedSell + 0.005 * 30, batch: 1};
    default: return null;
  }
}

function checkedOptions(input) {
  const options = {...DEFAULTS, ...input};
  for (const [key, min, max] of [
    ['season', 0, 4], ['startDay', 1, 28], ['days', 1, 1120], ['planted', 1, 100000],
    ['budget', 0, 1000000000], ['level', 0, 20], ['aging', 0, 3], ['fertilizerCost', 0, 1000000]
  ]) if (!Number.isInteger(options[key]) || options[key] < min || options[key] > max) throw new Error(`${key} 超出有效范围。`);
  for (const [key, values] of Object.entries({
    profession: ['none', 'tiller', 'agriculturist', 'artisan'], processing: ['raw', 'jar', 'keg', 'dryer', 'seeds'],
    quality: ['expected', '0', '1', '2', '3'], fertilizer: Object.keys(FERTILIZERS)
  })) if (!values.includes(options[key])) throw new Error(`${key} 无效。`);
  if (!Array.isArray(options.sources) || options.sources.some(source => !['pierre', 'joja', 'special'].includes(source))) throw new Error('种子来源无效。');
  return options;
}

export function calculate(input = {}) {
  const options = checkedOptions(input);
  const fertilizer = FERTILIZERS[options.fertilizer];
  const duration = options.season === 4 ? options.days : (options.crossSeason ? 56 : 28) - options.startDay + 1;
  return CROPS.filter(crop => options.season === 4 || crop.seasons.includes(options.season)).flatMap(crop => {
    const price = seedPrice(crop, options);
    if (options.buySeed && price === null) return [];
    const planted = options.buySeed && options.budget ? Math.min(options.planted, Math.floor(options.budget / price)) : options.planted;
    if (!planted) return [];
    const dates = harvestDays(crop, options);
    const harvests = dates.length;
    const extra = options.extra ? crop.extraChance / (1 - crop.extraChance) : 0;
    const levelYield = crop.harvestIncreaseEvery ? Math.floor(options.level / crop.harvestIncreaseEvery) / 2 : 0;
    const perHarvest = crop.baseYield + levelYield + extra;
    const quantity = harvests * planted * perHarvest;
    const unitRaw = rawPrice(crop, options, fertilizer);
    // Additional produce from multi-yield crops is normal quality.
    const unitNormal = rawPrice(crop, {...options, quality: '0'}, fertilizer);
    const rawRevenue = harvests * planted * (unitRaw + (perHarvest - 1) * unitNormal);
    let revenue = rawRevenue;
    let processing = '原样出售';
    const product = processedPrice(crop, options);
    if (options.processing !== 'raw') {
      if (product) {
        const batches = Math.floor((quantity + 1e-9) / product.batch);
        revenue = (product.batch === 1 ? quantity : batches) * product.price;
        if (options.rawFallback && product.batch > 1) revenue += (quantity - batches * product.batch) * unitNormal;
        processing = ({jar: '罐头瓶', keg: '小桶', dryer: '烘干机', seeds: '种子生产器'})[options.processing];
      } else {
        revenue = options.rawFallback ? rawRevenue : 0;
        processing = options.rawFallback ? '不适用，原样出售' : '不适用，不出售';
      }
    }
    const seedCost = options.buySeed ? planted * price * (crop.regrow ? 1 : Math.max(1, harvests)) : 0;
    const fertilizerCost = crop.id === 'tealeaves' || options.fertilizer === 'none' ? 0 : planted * options.fertilizerCost;
    const cost = seedCost + fertilizerCost;
    const profit = revenue - cost;
    return [{...crop, planted, growthDays: growthDays(crop, options), dates, harvests, quantity, processing,
      seedPrice: price, seedCost, fertilizerCost, revenue, cost, profit, daily: profit / duration,
      roi: cost > 0 ? profit / cost * 100 : null, dailyRoi: cost > 0 ? profit / cost * 100 / duration : null}];
  });
}
