const config = require('../config')
const { getLoginCode } = require('./wechat-login')

let loginPromise = null

function clearSession() {
  wx.removeStorageSync('token')
  wx.removeStorageSync('user')
  wx.removeStorageSync('tokenExpiresAt')
  const app = getApp()
  if (app && app.globalData) {
    app.globalData.token = ''
    app.globalData.user = null
  }
}

function saveSession(token, user, expiresIn) {
  wx.setStorageSync('token', token)
  wx.setStorageSync('user', user)
  const seconds = Number(expiresIn || 0)
  if (seconds > 0) {
    wx.setStorageSync('tokenExpiresAt', Date.now() + seconds * 1000)
  }
  const app = getApp()
  if (app && app.globalData) {
    app.globalData.token = token
    app.globalData.user = user
  }
}

function loginWithWechat() {
  if (loginPromise) return loginPromise
  loginPromise = getLoginCode()
    .then((code) => new Promise((resolve, reject) => {
      wx.request({
        url: config.baseUrl + '/auth/login',
        method: 'POST',
        data: { code: code },
        header: { 'Content-Type': 'application/json' },
        timeout: 20000,
        success(loginRes) {
          const body = loginRes.data
          if (body && body.code === 0 && body.data && body.data.token) {
            saveSession(body.data.token, body.data.user, body.data.expiresIn)
            resolve(body.data)
            return
          }
          reject(new Error((body && body.message) || '微信登录失败'))
        },
        fail(err) {
          reject(new Error(err.errMsg || '微信登录失败'))
        }
      })
    }))
    .finally(() => {
      loginPromise = null
    })
  return loginPromise
}

function doRequest(options, retried) {
  const needAuth = options.needAuth !== false
  const header = {
    'Content-Type': 'application/json'
  }
  // 公开接口也尽量带上登录态，便于后端返回与当前用户相关的内容
  const token = wx.getStorageSync('token')
  if (token) header.Authorization = 'Bearer ' + token

  const data = Object.assign({}, options.data || {})
  Object.keys(data).forEach((key) => {
    if (data[key] === undefined) delete data[key]
  })

  return new Promise((resolve, reject) => {
    wx.request({
      url: config.baseUrl + options.url,
      method: options.method || 'GET',
      data: data,
      header: header,
      timeout: options.timeout || 20000,
      success(res) {
        const body = res.data
        if (res.statusCode === 401 || (body && body.code === 40001)) {
          clearSession()
          if (retried) {
            reject(new Error((body && body.message) || '登录已过期'))
            return
          }
          loginWithWechat()
            .then(() => doRequest({ ...options, _retried: true }, true))
            .then(resolve)
            .catch(reject)
          return
        }
        if (body && body.code === 0) {
          resolve(body.data)
          return
        }
        reject(new Error((body && body.message) || '请求失败'))
      },
      fail(err) {
        reject(new Error(err.errMsg || '网络异常，请稍后重试'))
      }
    })
  })
}

function request(options) {
  return doRequest(options, false)
}

module.exports = {
  request,
  clearSession,
  loginWithWechat
}
