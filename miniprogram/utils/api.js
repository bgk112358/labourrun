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

function getForm(activityId, sessionId) {
  if (config.useMock) return mock.getMockForm(activityId)
  const data = {}
  if (sessionId) data.sessionId = sessionId
  return request({ url: '/activities/' + activityId + '/form', data: data, needAuth: false })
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

function updateRegistrationsBatch(payload) {
  return request({
    url: '/registrations/batch',
    method: 'PUT',
    data: payload || {}
  })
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



function getMessageConfig() {
  return request({ url: '/messages/config', needAuth: false })
}

function acceptSubscriptions(payload) {
  return request({
    url: '/messages/subscriptions',
    method: 'POST',
    data: payload || {}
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

function getScripts(params) {
  return request({ url: '/scripts', data: params || {} })
}

function getScriptDetail(id) {
  return request({ url: '/scripts/' + id })
}

function submitSoloScript(scriptId, answers) {
  return request({
    url: '/scripts/' + scriptId + '/solo/submit',
    method: 'POST',
    data: { answers: answers || {} }
  })
}

function createScriptRoom(scriptId) {
  return request({ url: '/script-rooms', method: 'POST', data: { scriptId: scriptId } })
}

function previewScriptRoom(code) {
  return request({ url: '/script-rooms/preview', data: { code: code } })
}

function joinScriptRoom(roomCode) {
  return request({ url: '/script-rooms/join', method: 'POST', data: { roomCode: roomCode } })
}

function getMyScriptRooms(status) {
  return request({ url: '/script-rooms/mine', data: status ? { status: status } : {} })
}

function getPublicScriptRooms(params) {
  return request({ url: '/script-rooms/public', data: params || {} })
}

function setScriptRoomVisibility(roomId, isPublic) {
  return request({
    url: '/script-rooms/' + roomId + '/visibility',
    method: 'POST',
    data: { isPublic: !!isPublic }
  })
}

function kickScriptRoomMember(roomId, userId) {
  return request({
    url: '/script-rooms/' + roomId + '/kick',
    method: 'POST',
    data: { userId: userId }
  })
}

function getScriptRoomState(roomId, version) {
  const data = {}
  if (version !== undefined && version !== null) data.version = version
  return request({ url: '/script-rooms/' + roomId + '/state', data: data })
}

function leaveScriptRoom(roomId) {
  return request({ url: '/script-rooms/' + roomId + '/leave', method: 'POST' })
}

function dissolveScriptRoom(roomId) {
  return request({ url: '/script-rooms/' + roomId + '/dissolve', method: 'POST' })
}

function claimScriptRole(roomId, characterId) {
  return request({
    url: '/script-rooms/' + roomId + '/roles/claim',
    method: 'POST',
    data: { characterId: characterId }
  })
}

function assignScriptRole(roomId, userId, characterId) {
  return request({
    url: '/script-rooms/' + roomId + '/roles/assign',
    method: 'POST',
    data: { userId: userId, characterId: characterId }
  })
}

function randomScriptRoles(roomId) {
  return request({ url: '/script-rooms/' + roomId + '/roles/random', method: 'POST' })
}

function startScriptRoom(roomId) {
  return request({ url: '/script-rooms/' + roomId + '/start', method: 'POST' })
}

function nextScriptPhase(roomId) {
  return request({ url: '/script-rooms/' + roomId + '/next-phase', method: 'POST' })
}

function searchScriptClue(roomId, target) {
  return request({
    url: '/script-rooms/' + roomId + '/search',
    method: 'POST',
    data: { target: target }
  })
}

function shareScriptSearch(roomId, searchId) {
  return request({
    url: '/script-rooms/' + roomId + '/searches/' + searchId + '/share',
    method: 'POST'
  })
}

function toggleScriptTask(roomId, taskId, completed) {
  return request({
    url: '/script-rooms/' + roomId + '/tasks/' + taskId,
    method: 'POST',
    data: { completed: !!completed }
  })
}

function voteScriptRoom(roomId, voteId, targetCharacterId) {
  return request({
    url: '/script-rooms/' + roomId + '/votes/' + voteId,
    method: 'POST',
    data: { targetCharacterId: targetCharacterId === undefined ? null : targetCharacterId }
  })
}

function getSurveys(params) {
  return request({ url: '/surveys', data: params || {} })
}

function getSurveyDetail(id) {
  return request({ url: '/surveys/' + id })
}

function getMySurveys(params) {
  return request({ url: '/surveys/mine', data: params || {} })
}

function deleteMySurvey(id) {
  return request({ url: '/surveys/mine/' + id, method: 'DELETE' })
}

function submitSurvey(id, payload) {
  return request({
    url: '/surveys/' + id + '/submit',
    method: 'POST',
    data: payload || {}
  })
}


function getRelays(params) {
  return request({ url: '/relays', data: params || {} })
}

function getRelay(id) {
  return request({ url: '/relays/' + id })
}

function createRelayEntry(id, payload) {
  return request({
    url: '/relays/' + id + '/entries',
    method: 'POST',
    data: payload || {},
    timeout: 35000
  })
}

function updateRelayEntry(id, entryId, payload) {
  return request({
    url: '/relays/' + id + '/entries/' + entryId,
    method: 'PUT',
    data: payload || {},
    timeout: 35000
  })
}

function cancelRelayEntry(id, entryId) {
  return request({
    url: '/relays/' + id + '/entries/' + entryId,
    method: 'DELETE',
    timeout: 35000
  })
}


function getPersonalityQuestions() {
  return request({ url: '/personality/questions' })
}

function submitPersonality(payload) {
  return request({
    url: '/personality/submit',
    method: 'POST',
    data: payload || {}
  })
}

function getPersonalityMine(params) {
  return request({ url: '/personality/mine', data: params || {} })
}

function getPersonalityResult(id) {
  return request({ url: '/personality/results/' + id })
}


function recordThinkingTraining(payload) {
  return request({
    url: '/thinking/training',
    method: 'POST',
    data: payload || {}
  })
}

function getThinkingMine() {
  return request({ url: '/thinking/mine' })
}


function getEnglishLevels() {
  return request({ url: '/english/levels' })
}

function getEnglishPassages(level, type) {
  return request({ url: '/english/passages', data: { level: level, type: type } })
}

function getEnglishPassage(id) {
  return request({ url: '/english/passages/' + id })
}


function getDivinationCities(keyword) {
  return request({ url: '/divination/cities', data: { keyword: keyword || undefined } })
}

function getDivinationCulture() {
  return request({ url: '/divination/culture' })
}

function getDivinationSigns() {
  return request({ url: '/divination/signs' })
}

function getTarotSpreads() {
  return request({ url: '/divination/tarot/spreads' })
}

function getTarotCards() {
  return request({ url: '/divination/tarot/cards' })
}

function drawTarot(payload) {
  return request({ url: '/divination/tarot/draw', method: 'POST', data: payload || {} })
}

function getAstrologyChart(payload) {
  return request({ url: '/divination/astrology/chart', method: 'POST', data: payload || {} })
}

function getAstrologySynastry(payload) {
  return request({ url: '/divination/astrology/synastry', method: 'POST', data: payload || {} })
}

function getIChingHexagrams() {
  return request({ url: '/divination/iching/hexagrams' })
}

function castIChing(payload) {
  return request({ url: '/divination/iching/cast', method: 'POST', data: payload || {} })
}

function getDivinationRecords(category) {
  return request({ url: '/divination/records', data: { category: category || undefined } })
}

function getDivinationRecord(id) {
  return request({ url: '/divination/records/' + id })
}

function deleteDivinationRecord(id) {
  return request({ url: '/divination/records/' + id, method: 'DELETE' })
}

function interpretDivination(payload) {
  return request({ url: '/divination/interpret', method: 'POST', data: payload || {} })
}

function drawFortune(payload) {
  return request({ url: '/divination/fortune/draw', method: 'POST', data: payload || {} })
}

function analyzeDream(payload) {
  return request({ url: '/divination/dream/analyze', method: 'POST', data: payload || {} })
}

function getDreamHot() {
  return request({ url: '/divination/dream/hot' })
}


function getBuzzerChannels() {
  return request({ url: '/buzzer/channels' })
}

function createBuzzerChannel(payload) {
  return request({ url: '/buzzer/channels', method: 'POST', data: payload || {} })
}

function joinBuzzerChannel(payload) {
  return request({ url: '/buzzer/channels/join', method: 'POST', data: payload || {} })
}

function getBuzzerChannel(id) {
  return request({ url: '/buzzer/channels/' + id })
}

function leaveBuzzerChannel(id) {
  return request({ url: '/buzzer/channels/' + id + '/leave', method: 'POST', data: {} })
}

function transferBuzzerOwner(id, payload) {
  return request({ url: '/buzzer/channels/' + id + '/transfer-owner', method: 'POST', data: payload || {} })
}

function dissolveBuzzerChannel(id) {
  return request({ url: '/buzzer/channels/' + id + '/dissolve', method: 'POST', data: {} })
}

function setBuzzerInitiator(id, payload) {
  return request({ url: '/buzzer/channels/' + id + '/initiator', method: 'POST', data: payload || {} })
}

function createBuzzerRound(id, payload) {
  return request({ url: '/buzzer/channels/' + id + '/rounds', method: 'POST', data: payload || {} })
}

function startBuzzerRound(channelId, roundId) {
  return request({ url: '/buzzer/channels/' + channelId + '/rounds/' + roundId + '/start', method: 'POST', data: {} })
}

function buzzBuzzerRound(channelId, roundId) {
  return request({ url: '/buzzer/channels/' + channelId + '/rounds/' + roundId + '/buzz', method: 'POST', data: {} })
}

function submitBuzzerAnswer(channelId, roundId, payload) {
  return request({ url: '/buzzer/channels/' + channelId + '/rounds/' + roundId + '/answer', method: 'POST', data: payload || {} })
}

function revealBuzzerRound(channelId, roundId) {
  return request({ url: '/buzzer/channels/' + channelId + '/rounds/' + roundId + '/reveal', method: 'POST', data: {} })
}

function judgeBuzzerRound(channelId, roundId, payload) {
  return request({ url: '/buzzer/channels/' + channelId + '/rounds/' + roundId + '/judge', method: 'POST', data: payload || {} })
}

function confirmBuzzerDestroy(id) {
  return request({ url: '/buzzer/channels/' + id + '/destroy-confirm', method: 'POST', data: {} })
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
  updateRegistrationsBatch,
  cancelRegistration,
  getMessageConfig,
  acceptSubscriptions,
  uploadAvatar,
  uploadFormFile,
  getScripts,
  getScriptDetail,
  submitSoloScript,
  createScriptRoom,
  previewScriptRoom,
  joinScriptRoom,
  getMyScriptRooms,
  getPublicScriptRooms,
  setScriptRoomVisibility,
  kickScriptRoomMember,
  getScriptRoomState,
  leaveScriptRoom,
  dissolveScriptRoom,
  claimScriptRole,
  assignScriptRole,
  randomScriptRoles,
  startScriptRoom,
  nextScriptPhase,
  searchScriptClue,
  shareScriptSearch,
  toggleScriptTask,
  voteScriptRoom,
  getSurveys,
  getSurveyDetail,
  getMySurveys,
  deleteMySurvey,
  submitSurvey,
  getRelays,
  getRelay,
  createRelayEntry,
  updateRelayEntry,
  cancelRelayEntry,
  getPersonalityQuestions,
  submitPersonality,
  getPersonalityMine,
  getPersonalityResult,
  recordThinkingTraining,
  getThinkingMine,
  getEnglishLevels,
  getEnglishPassages,
  getEnglishPassage,
  getDivinationCities,
  getDivinationCulture,
  getDivinationSigns,
  getTarotSpreads,
  getTarotCards,
  drawTarot,
  getAstrologyChart,
  getAstrologySynastry,
  getIChingHexagrams,
  castIChing,
  getDivinationRecords,
  getDivinationRecord,
  deleteDivinationRecord,
  interpretDivination,
  drawFortune,
  analyzeDream,
  getDreamHot,
  getBuzzerChannels,
  createBuzzerChannel,
  joinBuzzerChannel,
  getBuzzerChannel,
  leaveBuzzerChannel,
  transferBuzzerOwner,
  dissolveBuzzerChannel,
  setBuzzerInitiator,
  createBuzzerRound,
  startBuzzerRound,
  buzzBuzzerRound,
  submitBuzzerAnswer,
  revealBuzzerRound,
  judgeBuzzerRound,
  confirmBuzzerDestroy
}
