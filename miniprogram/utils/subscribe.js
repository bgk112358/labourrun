const api = require('./api')

const ACTIVE_STATUSES = [
  'pending',
  'entered',
  'waitlisted',
  'pending_payment',
  'approved',
  'checked_in'
]

function isActiveStatus(status) {
  return ACTIVE_STATUSES.indexOf(status) > -1
}

// 必须在用户点击事件中同步调用，内部会立即调起微信订阅授权
function requestOnly(config) {
  return new Promise((resolve, reject) => {
    if (typeof wx.requestSubscribeMessage !== 'function') {
      reject(new Error('当前微信版本不支持订阅消息'))
      return
    }
    const ids = []
    if (config && config.remindTemplateId) ids.push(config.remindTemplateId)
    if (config && config.noticeTemplateId) ids.push(config.noticeTemplateId)
    if (!ids.length) {
      reject(new Error('订阅消息模板未配置'))
      return
    }
    wx.requestSubscribeMessage({
      tmplIds: ids,
      success(res) {
        const acceptedTypes = []
        if (config.remindTemplateId && res[config.remindTemplateId] === 'accept') {
          acceptedTypes.push('activity_remind')
        }
        if (config.noticeTemplateId && res[config.noticeTemplateId] === 'accept') {
          acceptedTypes.push('activity_notice')
        }
        resolve({ acceptedTypes: acceptedTypes })
      },
      fail(err) {
        const message = (err && err.errMsg) || ''
        if (message.indexOf('cancel') > -1) {
          resolve({ acceptedTypes: [] })
          return
        }
        reject(new Error(message || '订阅失败'))
      }
    })
  })
}

function requestAndRecord(activityId, config) {
  return requestOnly(config).then((result) => {
    const acceptedTypes = result.acceptedTypes || []
    if (!acceptedTypes.length) {
      return { acceptedTypes: [], reminderSubscribed: false, noticeSubscribed: false }
    }
    return api.acceptSubscriptions({
      activityId: activityId,
      acceptedTypes: acceptedTypes
    }).then((status) => Object.assign({}, result, status || {}))
  })
}

module.exports = {
  isActiveStatus,
  requestOnly,
  requestAndRecord
}
