/* Read only the host/world fields used by the upstream volcano algorithm. */
export function settingsFromSave(xml) {
  const root = xml.documentElement;
  const child = (node, name) => Array.from(node?.children || []).find(el => el.localName === name);
  const value = (node, name) => child(node, name)?.textContent.trim() || '';
  const player = child(root, 'player');
  const version = value(root, 'gameVersion');
  if (!/^1\.6(?:\.|$)/.test(version)) throw new Error('火山预测支持 1.6 系列存档，请使用种子模式手动设置其他兼容存档。');
  const seed = value(root, 'uniqueIDForThisGame');
  if (!/^-?\d+$/.test(seed) || Number(seed) < -2147483648 || Number(seed) > 2147483647) {
    throw new Error('当前火山算法支持 32 位有符号种子（−2147483648～2147483647）。');
  }
  let days = '';
  for (const owner of [player, root]) {
    const stats = child(owner, 'stats');
    days = value(stats, 'daysPlayed');
    for (const item of child(stats, 'Values')?.children || []) {
      if (value(item, 'key').toLowerCase() === 'daysplayed') days = value(item, 'value');
    }
    if (days) break;
  }
  if (!days) {
    const season = ['spring', 'summer', 'fall', 'winter'].indexOf(value(root, 'currentSeason'));
    const year = Number(value(root, 'year'));
    const day = Number(value(root, 'dayOfMonth'));
    if (season < 0 || year < 1 || day < 1 || day > 28) throw new Error('存档缺少有效的游戏日期。');
    days = (year - 1) * 112 + season * 28 + day;
  }
  if (!Number.isInteger(Number(days)) || Number(days) < 1 || Number(days) > 1000000) throw new Error('存档游玩天数超出支持范围。');
  const mail = ['mailReceived', 'mailForTomorrow', 'mailbox'].flatMap(name => Array.from(child(player, name)?.children || [], el => el.textContent.trim().replace('%&NL&%', '')));
  return {
    seed: Number(seed), days_played: Number(days),
    legacy_rng: value(root, 'useLegacyRandom') === 'true',
    post_1_6_4: Number(version.split('.')[2] || 0) >= 4,
    has_caldera: mail.includes('reachedCaldera'),
    cracked_coconut: value(root, 'goldenCoconutCracked') === 'true',
    special_charm: mail.includes('HasSpecialCharm') || value(player, 'hasSpecialCharm') === 'true',
    max_luck_lvl: 0,
    label: `${value(player, 'farmName') || '农场'} · 游戏 ${version}`
  };
}
