const api = require('./api')
const config = require('../config')
const { getLoginCode } = require('./wechat-login')

const TOKEN_EXPIRES_KEY = 'tokenExpiresAt'
let loginPromise = null

function getToken() {
  return wx.getStorageSync('token') || ''
}

function getUser() {
  return wx.getStorageSync('user') || null
}

function setSession(token, user, expiresIn) {
  wx.setStorageSync('token', token)
  wx.setStorageSync('user', user)
  const seconds = Number(expiresIn || 0)
  if (seconds > 0) {
    wx.setStorageSync(TOKEN_EXPIRES_KEY, Date.now() + seconds * 1000)
  } else if (!wx.getStorageSync(TOKEN_EXPIRES_KEY)) {
    wx.removeStorageSync(TOKEN_EXPIRES_KEY)
  }
  const app = getApp()
  if (app && app.globalData) {
    app.globalData.token = token
    app.globalData.user = user
  }
}

function isTokenExpired() {
  const expiresAt = Number(wx.getStorageSync(TOKEN_EXPIRES_KEY) || 0)
  if (!expiresAt) return true
  return Date.now() >= expiresAt - 30000
}

function hasValidSession() {
  return Boolean(getToken() && getUser() && !isTokenExpired())
}

function ensureLogin() {
  if (hasValidSession()) return Promise.resolve(getUser())
  if (loginPromise) return loginPromise

  if (config.useMock) {
    loginPromise = api.login('mock')
      .then((data) => {
        setSession(data.token, data.user, data.expiresIn)
        return data.user
      })
      .finally(() => {
        loginPromise = null
      })
    return loginPromise
  }

  loginPromise = getLoginCode()
    .then((code) => api.login(code))
    .then((data) => {
      const user = data.user || data
      setSession(data.token, user, data.expiresIn)
      return user
    })
    .finally(() => {
      loginPromise = null
    })
  return loginPromise
}

function refreshProfile() {
  return api.getProfile().then((user) => {
    setSession(getToken(), user)
    return user
  })
}

function updateProfile(data) {
  return api.updateProfile(data).then((user) => {
    setSession(getToken(), user)
    return user
  })
}

function bindPhone(code) {
  return api.bindPhone(code).then((user) => {
    setSession(getToken(), user)
    return user
  })
}

function logout() {
  wx.removeStorageSync('token')
  wx.removeStorageSync('user')
  wx.removeStorageSync('tokenExpiresAt')
  const app = getApp()
  if (app && app.globalData) {
    app.globalData.token = ''
    app.globalData.user = null
  }
}

module.exports = {
  getToken,
  getUser,
  setSession,
  isTokenExpired,
  hasValidSession,
  ensureLogin,
  refreshProfile,
  updateProfile,
  bindPhone,
  logout
}
