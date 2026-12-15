const api = require('./api')
const config = require('../config')
const { getLoginCode } = require('./wechat-login')

function getToken() {
  return wx.getStorageSync('token') || ''
}

function getUser() {
  return wx.getStorageSync('user') || null
}

function setSession(token, user) {
  wx.setStorageSync('token', token)
  wx.setStorageSync('user', user)
  const app = getApp()
  if (app && app.globalData) {
    app.globalData.token = token
    app.globalData.user = user
  }
}


function ensureLogin() {
  const token = getToken()
  const user = getUser()
  if (token && user) return Promise.resolve(user)

  if (config.useMock) {
    return api.login('mock').then((data) => {
      setSession(data.token, data.user)
      return data.user
    })
  }

  return getLoginCode()
    .then((code) => api.login(code))
    .then((data) => {
      setSession(data.token, data.user)
      return data.user
    })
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
  ensureLogin,
  refreshProfile,
  updateProfile,
  bindPhone,
  logout
}
