// 声音清单：每个声音都由 utils/engine.js 实时合成，不需要任何音频文件
const SOUNDS = [
  {
    id: 'white',
    name: '白噪声',
    desc: '纯净均衡，隔绝嘈杂',
    icon: '❄️',
    c1: '#8fa3c0',
    c2: '#48566d'
  },
  {
    id: 'pink',
    name: '粉红噪声',
    desc: '柔和温暖，专注首选',
    icon: '🌸',
    c1: '#f7a1c0',
    c2: '#a8477a'
  },
  {
    id: 'brown',
    name: '棕噪声',
    desc: '低沉厚实，深度助眠',
    icon: '🌑',
    c1: '#a1887f',
    c2: '#4e342e'
  },
  {
    id: 'rain',
    name: '细雨',
    desc: '窗外小雨，安心入眠',
    icon: '🌧️',
    c1: '#6ea6e8',
    c2: '#274a7d'
  },
  {
    id: 'ocean',
    name: '海浪',
    desc: '潮起潮落，呼吸变慢',
    icon: '🌊',
    c1: '#48c6d6',
    c2: '#15657e'
  },
  {
    id: 'stream',
    name: '溪流',
    desc: '山涧流水，清爽澄澈',
    icon: '💧',
    c1: '#5fd3ad',
    c2: '#1c7a63'
  },
  {
    id: 'wind',
    name: '林间风',
    desc: '微风拂叶，松弛心神',
    icon: '🍃',
    c1: '#9ccc65',
    c2: '#3f6f2f'
  },
  {
    id: 'fire',
    name: '篝火',
    desc: '噼啪柴火，温暖陪伴',
    icon: '🔥',
    c1: '#ffab5e',
    c2: '#a83a17'
  }
]

SOUNDS.forEach(function (s) {
  s.bg = 'linear-gradient(135deg, ' + s.c1 + ' 0%, ' + s.c2 + ' 100%)'
})

const MAP = {}
SOUNDS.forEach(function (s) {
  MAP[s.id] = s
})

module.exports = {
  SOUNDS: SOUNDS,
  MAP: MAP
}
