const config = require('../config')

const CARD_TOTAL = 78
// 牌面图片由后端静态资源提供，避免占用小程序主包与图片资源额度
const IMAGE_BASE = String(config.baseUrl || '').replace(/\/+$/, '') + '/divination/tarot/card-image/'

function padCardNo(cardNo) {
  const n = Number(cardNo)
  if (!isFinite(n)) return ''
  const num = Math.floor(n)
  if (num < 0 || num >= CARD_TOTAL) return ''
  return num < 10 ? '0' + num : '' + num
}

function cardImagePath(cardNo) {
  const no = padCardNo(cardNo)
  return no ? IMAGE_BASE + no : ''
}

function cardCanvasPath(cardNo) {
  return cardImagePath(cardNo)
}

function withCardImages(cards) {
  return (cards || []).map((card) => Object.assign({}, card, {
    image: cardImagePath(card.cardNo)
  }))
}

module.exports = {
  cardImagePath,
  cardCanvasPath,
  withCardImages
}
