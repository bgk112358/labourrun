const format = require('./format')

const CANCELABLE = ['pending', 'waitlisted', 'pending_payment', 'approved']

function normalize(registration) {
  const data = Object.assign({}, registration)
  data.activityTitle = data.activityTitle || (data.activity && data.activity.title) || '活动'
  data.activityEmoji = data.activityEmoji || (data.activity && data.activity.emoji) || '📋'
  data.activityTheme = data.activityTheme || (data.activity && data.activity.theme) || 'sport'
  data.activityStartText = data.activityStartText || format.formatDateTime(data.activity && data.activity.startAt)
  data.activityLocation = data.activityLocation || (data.activity && data.activity.locationName) || ''
  data.sessionName = data.sessionName || (data.session && data.session.name) || ''
  data.statusText = data.statusText || format.statusText(data.status)
  data.statusClass = data.statusClass || format.statusClass(data.status)
  data.submittedText = data.submittedText || format.formatDateTime(data.submittedAt)
  data.canCancel = data.canCancel !== undefined
    ? data.canCancel
    : CANCELABLE.indexOf(data.status) > -1 && (!data.actions || data.actions.canCancel !== false)
  return data
}

module.exports = {
  normalize
}
