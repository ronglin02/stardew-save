const names = {
  'Dragon Tooth': '龙牙', 'Cinder Shard': '火山晶石', 'Golden Coconut': '金色椰子',
  'Taro Tuber': '芋头块茎', 'Pineapple Seeds': '菠萝种子', 'Protection Ring': '保护戒指',
  'Soul Sapper Ring': '吸魂戒指', 'Dwarf Sword': '矮人剑', 'Dwarf Hammer': '矮人锤', 'Dwarf Dagger': '矮人匕首',
  'Mermaid Boots': '美人鱼靴', 'Dragonscale Boots': '龙鳞靴', 'Phoenix Ring': '凤凰戒指',
  'Hot Java Ring': '热咖啡戒指', 'Dragontooth Cutlass': '龙牙弯刀', 'Dragontooth Club': '龙牙棒',
  'Dragontooth Shiv': '龙牙小刀', 'Deluxe Pirate Hat': '豪华海盗帽', 'Ostrich Egg': '鸵鸟蛋',
  'Defense': '防御', 'Weight': '重量', 'Slime Gatherer': '史莱姆采集者', 'Slime Slayer': '史莱姆杀手',
  'Crit. Power': '暴击威力', 'Crit. Chance': '暴击率', 'Attack': '攻击', 'Speed': '速度',
  "Mushroom floor: there's lots of Magma Caps and False Magma Caps here.": '蘑菇层：有大量熔岩菇和伪熔岩菇。',
  "Monster floor: there's lots of enemies and a guaranteed dwarf gate around the exit here.": '怪物层：有大量敌人，出口必定生成矮人门。',
  'This floor has a 20% chance of generating a dwarf gate around the exit.': '这一层有 20% 的概率在出口生成矮人门。',
  "When a dwarf gate generates, it'll randomly choose ": '生成矮人门时，会从候选位置中随机选取 ',
  ' of the possible button positions and generate buttons there.': ' 个位置生成按钮。',
  '1 to 3': '1～3', '[nothing]': '没有宝箱或龙牙'
};
function translate(text) {
  for (const [english, chinese] of Object.entries(names)) text = text.split(english).join(chinese);
  return text.replace(/floor (\d+):/g, '第 $1 层：').replace(/luck ([\d.\-]+) to ([\d.\-]+)/g, '运气 $1 ～ $2');
}
export function localize(element) {
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) walker.currentNode.textContent = translate(walker.currentNode.textContent);
  for (const node of element.querySelectorAll('[title]')) node.title = translate(node.title);
  for (const node of element.querySelectorAll('img')) {
    const name = node.src.split('/').pop().replace('.png', '');
    node.alt = ({common_chest: '普通宝箱', rare_chest: '稀有宝箱', magma_cap: '蘑菇层', monster_floor: '怪物层'})[name] || '';
    node.title = node.alt;
  }
}
