module.exports = {
  appName: '职工活动报名',
  // 开发环境临时使用服务器局域网 IP；真机/生产必须换成已备案的 HTTPS 域名
  baseUrl: 'http://192.168.100.87:8000/api/v1',
  // 使用真实后端 /api/v1
  useMock: false,
  // 仅微信开发者工具模拟器生效：使用后端 dev: 登录，不调用微信 jscode2session。
  // 真机调试仍走 wx.login；配置 WECHAT_SECRET 后请把 enabled 改为 false。
  devLogin: {
    enabled: true,
    code: 'dev:demo'
  }
}
