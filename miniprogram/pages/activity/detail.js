const api = require('../../utils/api')
const auth = require('../../utils/auth')
const format = require('../../utils/format')

const ACTIVE_STATUSES = ['pending', 'entered', 'waitlisted', 'pending_payment', 'approved', 'checked_in']

function toCoordinate(value) {
  if (value === null || value === undefined || value === '') return null
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}

function buildLocation(activity, session) {
  const base = activity.location || {}
  const sessionHasCoordinates =
    session &&
    toCoordinate(session.latitude) !== null &&
    toCoordinate(session.longitude) !== null
  const latitude = sessionHasCoordinates
    ? toCoordinate(session.latitude)
    : toCoordinate(base.latitude)
  const longitude = sessionHasCoordinates
    ? toCoordinate(session.longitude)
    : toCoordinate(base.longitude)
  const hasCoords = latitude !== null && longitude !== null
  const name = (session && session.locationName) || base.name || activity.locationName || ''
  const address = (session && session.address) || base.address || activity.address || ''
  return {
    name: name || '',
    address: address || '',
    latitude,
    longitude,
    hasCoords
  }
}

function formatLocationText(name, address) {
  const safeName = String(name || '').trim()
  const safeAddress = String(address || '').trim()
  if (!safeName) return safeAddress
  if (!safeAddress || safeAddress === safeName) return safeName
  return safeName + ' · ' + safeAddress
}

function buildMapState(activity, session) {
  const displayLocation = buildLocation(activity, session)
  const mapMarkers = displayLocation.hasCoords
    ? [{
        id: 1,
        latitude: displayLocation.latitude,
        longitude: displayLocation.longitude,
        width: 32,
        height: 40,
        iconPath: '/assets/location-marker.png',
        callout: {
          content: displayLocation.name || '活动地点',
          color: '#1A1A1A',
          fontSize: 12,
          borderRadius: 6,
          padding: 6,
          display: 'ALWAYS'
        }
      }]
    : []
  return { displayLocation, mapMarkers }
}

function decorateActivity(activity) {
  const data = Object.assign({}, activity)
  const visual = format.themeForCategory(activity.categoryId, activity.categoryName)
  data.theme = activity.theme || visual.theme
  data.navBackground = {
    sport: '#2F6DB5',
    flower: '#D85F83',
    volunteer: '#D98A12',
    lecture: '#5B4BB5'
  }[data.theme] || '#2F6DB5'
  data.emoji = activity.emoji || visual.emoji
  data.coverUrl = format.resolveImageUrl(activity.coverUrl)
  const share = activity.share || {}
  data.share = {
    title: share.title || activity.title || '',
    imageUrl: format.resolveImageUrl(share.imageUrl || activity.coverUrl || '')
  }
  data.images = (activity.images || []).map((image) => format.resolveImageUrl(image))
  const imageCount = data.images.length
  data.galleryClass =
    imageCount === 1 ? 'one' : imageCount === 2 ? 'two' : imageCount === 4 ? 'four' : 'many'
  const contact = activity.contact || {}
  data.contactName = activity.contactName || contact.name || ''
  data.contactPhone = activity.contactPhone || contact.phone || ''
  data.startTimeText = format.formatDateTime(activity.startAt)
  data.endTimeText = format.formatDateTime(activity.endAt)
  data.signupEndText = format.formatDateTime(activity.signupEndAt)
  data.feeText = format.formatMoney(activity.fee)
  data.displayStatusText = format.displayStatusText(activity.displayStatus)
  data.progress = format.progressPercent(activity.approvedCount, activity.quota)
  const location = activity.location || {}
  data.location = {
    name: location.name || activity.locationName || '',
    address: location.address || activity.address || '',
    latitude: toCoordinate(location.latitude !== undefined ? location.latitude : activity.latitude),
    longitude: toCoordinate(location.longitude !== undefined ? location.longitude : activity.longitude),
    coordinateSystem: location.coordinateSystem || 'gcj02'
  }
  data.locationText = formatLocationText(data.location.name, data.location.address)
  data.sessions = (activity.sessions || []).map((session) => {
    const item = Object.assign({}, session)
    item.startText = format.formatDateTime(session.startAt)
    item.endText = format.formatDateTime(session.endAt)
    item.remaining = Math.max(0, session.quota - session.approvedCount)
    return item
  })
  const baseLocationText = data.locationText || '地点待定'
  const buildLine = (session, prefix) => {
    const loc = buildLocation(activity, session)
    const locText = formatLocationText(loc.name, loc.address)
    return {
      text: (prefix || '') + (locText || '地点待定'),
      name: loc.name,
      address: loc.address,
      latitude: loc.latitude,
      longitude: loc.longitude,
      hasCoords: loc.hasCoords
    }
  }
  if (data.sessions.length > 1) {
    data.locationLines = data.sessions.map((session) =>
      buildLine(session, session.name + '：')
    )
  } else if (data.sessions.length === 1) {
    data.locationLines = [buildLine(data.sessions[0], '')]
  } else {
    data.locationLines = [{
      text: baseLocationText,
      name: data.location.name,
      address: data.location.address,
      latitude: data.location.latitude,
      longitude: data.location.longitude,
      hasCoords: data.location.latitude !== null && data.location.longitude !== null
    }]
  }
  const info = activity.registrantInfo
  if (info && info.visibility && info.visibility !== 'hidden') {
    const users = (info.users || []).map((user) => {
      const nickname = user.nickname || '微信用户'
      return {
        nickname: nickname,
        avatarUrl: format.resolveImageUrl(user.avatarUrl),
        avatarText: nickname.slice(0, 1) || '微'
      }
    })
    data.registrantInfo = {
      visibility: info.visibility,
      count: info.count || 0,
      users: users
    }
    data.showQuota = true
    data.showRegistrantDetail =
      info.visibility === 'avatar' || info.visibility === 'avatar_nickname'
    const totalQuota = Number(activity.quota) || 0
    data.quotaProgress =
      totalQuota > 0
        ? Math.min(100, Math.round(((info.count || 0) / totalQuota) * 100))
        : 0
    if (data.sessions.length > 1) {
      data.quotaLines = data.sessions.map((session) => {
        const success = Number(session.successCount) || 0
        return session.name + '：' + success + ' / ' + session.quota
      })
    } else if (data.sessions.length === 1) {
      const session = data.sessions[0]
      data.quotaLines = [
        (Number(session.successCount) || 0) + ' / ' + session.quota
      ]
    } else {
      data.quotaLines = [
        (info.count || 0) +
          ' / ' +
          (activity.quota !== null && activity.quota !== undefined
            ? activity.quota
            : '不限')
      ]
    }
    const unassignedCount = Number(info.unassignedCount) || 0
    if (data.sessions.length && unassignedCount > 0) {
      data.quotaLines.push('未分场次：' + unassignedCount + ' 人')
    }
  } else {
    data.registrantInfo = null
    data.showQuota = false
    data.showRegistrantDetail = false
    data.quotaProgress = 0
    data.quotaLines = []
  }
  const noticeText =
    activity.registrationNotice ||
    '1. 报名成功后请按时参加活动，无故缺席将影响后续活动报名。\n' +
      '2. 活动名额有限，先到先得；开启候补的活动可按顺序候补。\n' +
      '3. 请如实填写报名信息，信息仅用于活动组织。'
  data.registrationNoticeLines = String(noticeText)
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
  return data
}

Page({
  data: {
    id: '',
    activity: null,
    myRegistration: null,
    registrantInfo: null,
    registrantSheetVisible: false,
    selectedSessionId: '',
    selectedSession: null,
    displayLocation: null,
    mapMarkers: [],
    user: null,
    loading: true,
    ctaText: '查看/增加我的报名',
    ctaDisabled: false,
    isRegistered: false
  },

  onLoad(options) {
    this.enableShareMenu()
    this.setData({ id: options.id || '' })
    auth.ensureLogin()
      .then((user) => {
        this.setData({ user: user })
        return this.load()
      })
      .catch((err) => {
        this.setData({ loading: false })
        wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  onShow() {
    if (this.data.activity) this.refreshRegistration()
  },

  enableShareMenu() {
    if (typeof wx.showShareMenu !== 'function') return
    wx.showShareMenu({
      withShareTicket: true,
      menus: ['shareAppMessage', 'shareTimeline']
    })
  },

  load() {
    const id = this.data.id
    return Promise.all([
      api.getActivity(id),
      api.getForm(id).catch(() => null),
      api.getRegistrations({ activityId: id, pageSize: 50 })
    ]).then(([activity, form, registrations]) => {
      const decorated = decorateActivity(activity)
      const myRegistration = (registrations.list || []).find(
        (item) => ACTIVE_STATUSES.indexOf(item.status) > -1
      ) || null

      this.setData({
        activity: decorated,
        share: decorated.share || null,
        form: form,
        myRegistration: myRegistration,
        registrantInfo: decorated.registrantInfo || null,
        loading: false
      })
      this.computeCta()
    })
  },

  refreshRegistration() {
    const id = this.data.id
    Promise.all([
      api.getRegistrations({ activityId: id, pageSize: 50 }),
      api.getActivity(id).catch(() => null)
    ])
      .then(([registrations, activity]) => {
        const myRegistration = (registrations.list || []).find(
          (item) => ACTIVE_STATUSES.indexOf(item.status) > -1
        ) || null
        const patch = { myRegistration: myRegistration }
        if (activity) {
          const decorated = decorateActivity(activity)
          patch.activity = decorated
          patch.share = decorated.share || null
          patch.registrantInfo = decorated.registrantInfo || null
        }
        this.setData(patch)
        this.computeCta()
      })
      .catch(() => {})
  },

  computeCta() {
    const activity = this.data.activity
    if (!activity) return
    if (this.data.myRegistration) {
      this.setData({ ctaText: '查看/增加我的报名', ctaDisabled: false, isRegistered: true })
      return
    }
    let text = '立即报名'
    let disabled = false
    if (activity.displayStatus === 'not_started') {
      text = '报名未开始'
      disabled = true
    } else if (activity.displayStatus === 'full') {
      text = '名额已满'
      disabled = true
    } else if (activity.displayStatus === 'signup_closed') {
      text = '报名已截止'
      disabled = true
    } else if (activity.displayStatus === 'ongoing') {
      text = '活动进行中'
      disabled = true
    } else if (activity.displayStatus === 'finished') {
      text = '活动已结束'
      disabled = true
    } else if (activity.displayStatus === 'cancelled') {
      text = '活动已取消'
      disabled = true
    } else if (activity.displayStatus === 'waitlist_available') {
      text = '加入候补'
    }
    this.setData({ ctaText: text, ctaDisabled: disabled, isRegistered: false })
  },

  openLocation() {
    const location = this.data.displayLocation
    if (!location || !location.hasCoords) {
      wx.showToast({ title: '暂无地图坐标', icon: 'none' })
      return
    }
    wx.openLocation({
      latitude: location.latitude,
      longitude: location.longitude,
      name: location.name || '活动地点',
      address: location.address || '',
      scale: 18
    })
  },

  openLocationLine(e) {
    const index = Number(e.currentTarget.dataset.index || 0)
    const lines = (this.data.activity && this.data.activity.locationLines) || []
    const location = lines[index]
    if (!location) return
    if (location.hasCoords) {
      wx.openLocation({
        latitude: location.latitude,
        longitude: location.longitude,
        name: location.name || '活动地点',
        address: location.address || '',
        scale: 18
      })
      return
    }
    if (location.address) {
      wx.setClipboardData({
        data: (location.name ? location.name + ' ' : '') + location.address,
        success: () => wx.showToast({ title: '地址已复制', icon: 'none' })
      })
      return
    }
    wx.showToast({ title: '暂无地图坐标', icon: 'none' })
  },

  copyAddress() {
    const location = this.data.displayLocation
    if (!location || !location.address) return
    wx.setClipboardData({ data: location.address })
  },

  previewImage(e) {
    const index = Number(e.currentTarget.dataset.index || 0)
    const images = (this.data.activity && this.data.activity.images) || []
    if (!images.length) return
    wx.previewImage({ current: images[index] || images[0], urls: images })
  },

  openRegistrantSheet() {
    const info =
      this.data.registrantInfo ||
      (this.data.activity && this.data.activity.registrantInfo)
    if (!info) return
    this.setData({
      registrantInfo: info,
      registrantSheetVisible: true
    })
  },

  closeRegistrantSheet() {
    this.setData({ registrantSheetVisible: false })
  },

  noop() {},

  goRegister() {
    if (this.data.isRegistered && this.data.myRegistration) {
      wx.navigateTo({ url: '/pages/registration/detail?id=' + this.data.myRegistration.id })
      return
    }
    if (this.data.ctaDisabled || !this.data.activity) return
    const activity = this.data.activity
    wx.navigateTo({
      url: '/pages/registration/form?activityId=' + activity.id
    })
  },

  callContact() {
    const activity = this.data.activity || {}
    const raw = activity.contactPhone || (activity.contact && activity.contact.phone) || ''
    const phone = String(raw).replace(/[^\d+]/g, '')
    if (!phone) {
      wx.showToast({ title: '暂未填写联系电话', icon: 'none' })
      return
    }
    wx.makePhoneCall({
      phoneNumber: phone,
      fail(err) {
        const message = (err && err.errMsg) || ''
        if (message.indexOf('cancel') > -1) return
        wx.showToast({ title: '拨号失败', icon: 'none' })
      }
    })
  },

  onShareAppMessage() {
    const activity = this.data.activity
    const share = this.data.share || (activity && activity.share) || {}
    const imageUrl = share.imageUrl || (activity && activity.coverUrl) || ''
    const payload = {
      title: share.title || (activity ? activity.title : '职工活动报名'),
      path: '/pages/activity/detail?id=' + this.data.id
    }
    if (imageUrl) payload.imageUrl = imageUrl
    return payload
  },

  onShareTimeline() {
    const activity = this.data.activity
    const share = this.data.share || (activity && activity.share) || {}
    const imageUrl = share.imageUrl || (activity && activity.coverUrl) || ''
    const payload = {
      title: share.title || (activity ? activity.title : '职工活动报名'),
      query: 'id=' + this.data.id
    }
    if (imageUrl) payload.imageUrl = imageUrl
    return payload
  }
})
