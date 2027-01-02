const config = require('../config')

function buildWsUrl(channelId, token) {
  const base = String(config.baseUrl || '').replace(/\/+$/, '')
  const wsBase = base.replace(/^https:/i, 'wss:').replace(/^http:/i, 'ws:')
  return wsBase + '/buzzer/ws?channelId=' + encodeURIComponent(String(channelId)) +
    '&token=' + encodeURIComponent(String(token || ''))
}

function formatMs(ms) {
  if (!ms) return '-'
  const d = new Date(Number(ms))
  const pad = (n) => (n < 10 ? '0' + n : '' + n)
  return pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes())
}

function formatSeconds(ms) {
  const value = Math.max(0, Number(ms) || 0)
  if (value < 10000) return (value / 1000).toFixed(1) + 's'
  return Math.ceil(value / 1000) + 's'
}

module.exports = {
  buildWsUrl,
  formatMs,
  formatSeconds
}
