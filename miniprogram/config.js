module.exports = {
  appName: '职工活动报名',
  // 已切换为正式 HTTPS 域名；需在微信公众平台配置 request/uploadFile/downloadFile 合法域名
  baseUrl: 'https://www.labourrun.cn/api/v1',
  // 使用真实后端 /api/v1
  useMock: false,
  // 仅微信开发者工具模拟器生效：使用后端 dev: 登录，不调用微信 jscode2session。
  // 真机调试仍走 wx.login；配置 WECHAT_SECRET 后请把 enabled 改为 false。
  devLogin: {
    enabled: true,
    code: 'dev:demo'
  }
}
