const config = require('../config')

function getPlatform() {
  try {
    if (typeof wx.getDeviceInfo === 'function') {
      const info = wx.getDeviceInfo()
      if (info && info.platform) return info.platform
    }
  } catch (e) {}
  try {
    const info = wx.getSystemInfoSync()
    return (info && info.platform) || ''
  } catch (e) {
    return ''
  }
}

function isDevtools() {
  return getPlatform() === 'devtools'
}

function getLoginCode() {
  const devLogin = config.devLogin || {}
  // 仅在微信开发者工具模拟器中使用开发登录，真机仍走 wx.login。
  if (isDevtools() && devLogin.enabled && devLogin.code) {
    return Promise.resolve(devLogin.code)
  }

  return new Promise((resolve, reject) => {
    wx.login({
      success(res) {
        if (!res.code) {
          reject(new Error('微信登录失败'))
          return
        }
        resolve(res.code)
      },
      fail() {
        reject(new Error('微信登录失败'))
      }
    })
  })
}

module.exports = {
  getPlatform,
  isDevtools,
  getLoginCode
}
