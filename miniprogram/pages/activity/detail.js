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
  const name = sessionHasCoordinates
    ? session.locationName || base.name || activity.locationName
    : base.name || activity.locationName || ''
  const address = sessionHasCoordinates
    ? session.address || base.address || ''
    : base.address || activity.address || ''
  return {
    name: name || '',
    address: address || '',
    latitude,
    longitude,
    hasCoords
  }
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
  data.emoji = activity.emoji || visual.emoji
  data.coverUrl = format.resolveImageUrl(activity.coverUrl)
  data.images = (activity.images || []).map((image) => format.resolveImageUrl(image))
  data.startTimeText = format.formatDateTime(activity.startAt)
  data.endTimeText = format.formatDateTime(activity.endAt)
  data.signupEndText = format.formatDateTime(activity.signupEndAt)
  data.feeText = format.formatMoney(activity.fee)
  data.modeText = format.modeText(activity.registrationMode)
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
  data.locationText = data.location.name +
    (data.location.address ? ' · ' + data.location.address : '')
  data.sessions = (activity.sessions || []).map((session) => {
    const item = Object.assign({}, session)
    item.startText = format.formatDateTime(session.startAt)
    item.endText = format.formatDateTime(session.endAt)
    item.remaining = Math.max(0, session.quota - session.approvedCount)
    return item
  })
  return data
}

Page({
  data: {
    id: '',
    activity: null,
    myRegistration: null,
    selectedSessionId: '',
    selectedSession: null,
    displayLocation: null,
    mapMarkers: [],
    user: null,
    loading: true,
    ctaText: '立即报名',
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

      let selectedSessionId = ''
      let selectedSession = null
      if (decorated.sessions.length) {
        const target = myRegistration && myRegistration.sessionId
          ? decorated.sessions.find((item) => item.id === myRegistration.sessionId)
          : decorated.sessions.find((item) => item.remaining > 0) || decorated.sessions[0]
        selectedSession = target || null
        selectedSessionId = target ? target.id : ''
      }

      this.setData(Object.assign({
        activity: decorated,
        form: form,
        myRegistration: myRegistration,
        selectedSessionId: selectedSessionId,
        selectedSession: selectedSession,
        loading: false
      }, buildMapState(decorated, selectedSession)))
      this.computeCta()
    })
  },

  refreshRegistration() {
    api.getRegistrations({ activityId: this.data.id, pageSize: 50 })
      .then((registrations) => {
        const myRegistration = (registrations.list || []).find(
          (item) => ACTIVE_STATUSES.indexOf(item.status) > -1
        ) || null
        this.setData({ myRegistration: myRegistration })
        this.computeCta()
      })
      .catch(() => {})
  },

  computeCta() {
    const activity = this.data.activity
    if (!activity) return
    if (this.data.myRegistration) {
      this.setData({ ctaText: '查看我的报名', ctaDisabled: false, isRegistered: true })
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

  selectSession(e) {
    const id = e.currentTarget.dataset.id
    const session = (this.data.activity.sessions || []).find((item) => item.id === id)
    if (!session) return
    if (session.remaining <= 0 && this.data.activity.displayStatus !== 'waitlist_available') {
      wx.showToast({ title: '该场次已满', icon: 'none' })
      return
    }
    this.setData(Object.assign({
      selectedSessionId: id,
      selectedSession: session
    }, buildMapState(this.data.activity, session)))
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

  goRegister() {
    if (this.data.isRegistered && this.data.myRegistration) {
      wx.navigateTo({ url: '/pages/registration/detail?id=' + this.data.myRegistration.id })
      return
    }
    if (this.data.ctaDisabled || !this.data.activity) return

    const user = this.data.user || auth.getUser() || {}
    if (this.data.activity.requireMemberNo && !user.memberNo) {
      wx.showModal({
        title: '请填写工会会员号',
        content: '该活动要求填写工会会员号，前往「我的」填写后再报名',
        confirmText: '去填写',
        success: (res) => {
          if (res.confirm) wx.switchTab({ url: '/pages/user/index' })
        }
      })
      return
    }
    if (this.data.activity.sessions.length && !this.data.selectedSessionId) {
      wx.showToast({ title: '请选择场次', icon: 'none' })
      return
    }

    wx.navigateTo({
      url: '/pages/registration/form?activityId=' + this.data.activity.id +
        (this.data.selectedSessionId ? '&sessionId=' + this.data.selectedSessionId : '')
    })
  },

  callContact() {
    const phone = this.data.activity && this.data.activity.contactPhone
    if (!phone) return
    wx.makePhoneCall({ phoneNumber: phone })
  },

  onShareAppMessage() {
    const activity = this.data.activity
    const payload = {
      title: activity ? activity.title : '职工活动报名',
      path: '/pages/activity/detail?id=' + this.data.id
    }
    if (activity && activity.coverUrl) payload.imageUrl = activity.coverUrl
    return payload
  },

  onShareTimeline() {
    const activity = this.data.activity
    const payload = {
      title: activity ? activity.title : '职工活动报名',
      query: 'id=' + this.data.id
    }
    if (activity && activity.coverUrl) payload.imageUrl = activity.coverUrl
    return payload
  }
})
