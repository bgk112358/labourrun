const ENV = 'tunnel';

// 方案 A：临时 HTTPS 隧道联调
// 1. 在后端机器运行：
//    cloudflared tunnel --url http://127.0.0.1:3000
// 2. 把下面 TUNNEL_URL 替换为 cloudflared 输出的 https 地址（不要带末尾 /）
// 3. 将 ENV 改为 'tunnel'
// 4. 重新编译小程序，并在微信开发者工具勾选“不校验合法域名”
const TUNNEL_URL = 'https://photos-conferences-bedroom-florida.trycloudflare.com';

const environments = {
  dev: {
    apiBaseUrl: 'http://192.168.100.20:3000/api/v1',
    useMockLogin: true,
    mockLoginCode: 'mock:miniapp-demo',
    useMockSteps: true,
    mockSteps: 6638,
  },
  tunnel: {
    apiBaseUrl:
      TUNNEL_URL.replace(/\/$/, '') + '/api/v1',
    useMockLogin: true,
    mockLoginCode: 'mock:miniapp-demo',
    useMockSteps: true,
    mockSteps: 6638,
  },
  prod: {
    apiBaseUrl: 'https://api.example.com/api/v1',
    useMockLogin: false,
    mockLoginCode: '',
    useMockSteps: false,
    mockSteps: 0,
  },
};

module.exports = Object.assign(
  { env: ENV },
  environments[ENV] || environments.dev
);
