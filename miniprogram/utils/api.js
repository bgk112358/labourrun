const config = require('../config')
const mock = require('./mock')
const { request, clearSession, loginWithWechat } = require('./request')

function login(code) {
  if (config.useMock) return mock.mockLogin()
  return request({ url: '/auth/login', method: 'POST', data: { code }, needAuth: false })
}

function bindPhone(code) {
  if (config.useMock) return mock.mockBindPhone()
  return request({ url: '/auth/phone', method: 'POST', data: { code } })
}

function getProfile() {
  if (config.useMock) return mock.mockGetProfile()
  return request({ url: '/users/me' })
}

function updateProfile(data) {
  if (config.useMock) return mock.mockUpdateProfile(data)
  return request({ url: '/users/me', method: 'PUT', data: data })
}

function getCategories() {
  if (config.useMock) return mock.getMockCategories()
  return request({ url: '/home', needAuth: false }).then((data) => (data && data.categories) || [])
}

function getHome() {
  if (config.useMock) {
    return mock.getMockCategories().then((categories) => ({
      banners: [],
      notices: [],
      categories: categories,
      serverTime: new Date().toISOString()
    }))
  }
  return request({ url: '/home', needAuth: false })
}

function getActivities(params) {
  if (config.useMock) return mock.getMockActivities(params)
  return request({ url: '/activities', data: params || {}, needAuth: false })
}

function getActivity(id) {
  if (config.useMock) return mock.getMockActivity(id)
  return request({ url: '/activities/' + id, needAuth: false })
}

function getForm(activityId) {
  if (config.useMock) return mock.getMockForm(activityId)
  return request({ url: '/activities/' + activityId + '/form', needAuth: false })
}

function submitRegistration(activityId, payload) {
  if (config.useMock) return mock.mockSubmitRegistration(activityId, payload)
  return request({
    url: '/activities/' + activityId + '/registrations',
    method: 'POST',
    data: payload
  })
}

function getRegistrations(params) {
  if (config.useMock) return mock.mockGetRegistrations(params)
  return request({ url: '/registrations', data: params || {} })
}

function getRegistration(id) {
  if (config.useMock) return mock.mockGetRegistration(id)
  return request({ url: '/registrations/' + id })
}

function cancelRegistration(id, reason) {
  if (config.useMock) return mock.mockCancelRegistration(id)
  return request({
    url: '/registrations/' + id + '/cancel',
    method: 'POST',
    data: { reason: reason || '用户取消' }
  })
}


function uploadAvatar(filePath, retried) {
  const token = wx.getStorageSync('token')
  return new Promise((resolve, reject) => {
    wx.uploadFile({
      url: config.baseUrl + '/files/avatar',
      filePath: filePath,
      name: 'file',
      header: token ? { Authorization: 'Bearer ' + token } : {},
      success(res) {
        let body = null
        try {
          body = JSON.parse(res.data)
        } catch (e) {
          reject(new Error('头像上传响应异常'))
          return
        }
        if (res.statusCode === 401 || (body && body.code === 40001)) {
          clearSession()
          if (retried) {
            reject(new Error('登录已过期，请重试'))
            return
          }
          loginWithWechat()
            .then(() => uploadAvatar(filePath, true))
            .then(resolve)
            .catch(reject)
          return
        }
        if (body && body.code === 0) {
          resolve(body.data)
          return
        }
        reject(new Error((body && body.message) || '头像上传失败'))
      },
      fail(err) {
        reject(new Error(err.errMsg || '头像上传失败'))
      }
    })
  })
}

function uploadFormFile(filePath, retried) {
  const token = wx.getStorageSync('token')
  return new Promise((resolve, reject) => {
    wx.uploadFile({
      url: config.baseUrl + '/files/form',
      filePath: filePath,
      name: 'file',
      header: token ? { Authorization: 'Bearer ' + token } : {},
      success(res) {
        let body = null
        try {
          body = JSON.parse(res.data)
        } catch (e) {
          reject(new Error('文件上传响应异常'))
          return
        }
        if (res.statusCode === 401 || (body && body.code === 40001)) {
          clearSession()
          if (retried) {
            reject(new Error('登录已过期，请重试'))
            return
          }
          loginWithWechat()
            .then(() => uploadFormFile(filePath, true))
            .then(resolve)
            .catch(reject)
          return
        }
        if (body && body.code === 0) {
          resolve(body.data)
          return
        }
        reject(new Error((body && body.message) || '文件上传失败'))
      },
      fail(err) {
        reject(new Error(err.errMsg || '文件上传失败'))
      }
    })
  })
}

module.exports = {
  login,
  bindPhone,
  getProfile,
  updateProfile,
  getCategories,
  getHome,
  getActivities,
  getActivity,
  getForm,
  submitRegistration,
  getRegistrations,
  getRegistration,
  cancelRegistration,
  uploadAvatar,
  uploadFormFile
}
