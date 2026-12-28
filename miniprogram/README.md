# 职工活动报名小程序

原生微信小程序（WXML / WXSS / JS），参考 `LabourRunfront` 的写法：自定义导航栏、自定义 tabBar、CSS 绘制图标、卡片式布局与红蓝配色。

## 页面

- `pages/index/index`：首页（顶部横向滚动功能图标：剧本杀、问卷星、静心听及占位功能）、搜索、分类、活动列表
- `pages/activity/detail`：活动详情、场次选择、报名入口
- `pages/registration/form`：动态报名表单
- `pages/registration/result`：报名结果
- `pages/registration/list`：我的报名（tab）
- `pages/registration/detail`：报名详情、签到码、取消报名
- `pages/script/index`：剧本杀入口及多人/单人剧本列表
- `pages/survey/index`：问卷列表
- `pages/survey/detail`：问卷填写与提交结果
- `pages/music/index`：静心听（白噪声/雨声/海浪等实时合成放松音频，支持音量、定时关闭、播放列表与循环模式）
- `pages/user/index`：我的（tab）、资料编辑、手机号填写

## 打开方式

1. 微信开发者工具 → 导入项目
2. 目录选择本目录 `miniprogram`
3. AppID 可使用测试号，或替换 `project.config.json` 里的 `touristappid` 为真实 AppID
4. 当前默认请求开发后端 `/api/v1`；如需离线预览，把 `useMock` 改为 `true`

开发者工具中如使用本地后端，请在「详情 → 本地设置」勾选“不校验合法域名、web-view（业务域名）、TLS 版本以及 HTTPS 证书”。

## 配置

`config.js`：

```js
module.exports = {
  appName: '职工活动报名',
  baseUrl: 'https://www.labourrun.cn/api/v1',
  useMock: false,
  devLogin: {
    enabled: true,
    code: 'dev:demo'
  }
}
```

- `useMock: false`：请求真实后端 `/api/v1`（当前配置）。
  - 当前 `baseUrl` 使用域名 `https://www.labourrun.cn/api/v1`，需保证该域名已在微信公众平台配置 request/uploadFile/downloadFile 合法域名。
  - 开发者工具需在「详情 → 本地设置」勾选“不校验合法域名、TLS 版本以及 HTTPS 证书”。
  - 真机/生产必须使用已备案的 HTTPS 域名，并在小程序后台配置 request 合法域名。
- 登录：真机使用 `wx.login` 静默换 openid；openid 是唯一用户标识，不需要用户点击登录，也不使用头像昵称做身份。
- 微信开发者工具模拟器：当前未配置 `WECHAT_SECRET` 时，`platform === 'devtools'` 会自动使用 `config.devLogin.code`（默认 `dev:demo`）调用后端开发登录；该分支在真机上不会生效。
- 后端必须处于 `APP_ENV=dev/test` 才接受 `dev:` 登录；配置真实 `WECHAT_APPID` / `WECHAT_SECRET` 后，请把 `devLogin.enabled` 改为 `false`。
- 首次进入不强制完善资料，浏览活动无需授权；报名时填写表单。
- 我的页面可通过 `chooseAvatar` 选择头像、`nickname` 输入昵称；头像上传到 `/api/v1/files/avatar`，只做展示资料。
- token 过期时请求层会自动重新登录并重试原请求一次；开发者工具走开发登录，真机走 `wx.login`。
- 如果后端不可用，可临时把 `useMock` 改回 `true` 使用内置示例数据。

## 封面

活动有 `coverUrl` 时，活动卡片和详情头图会显示后台本地上传的 16:9 封面；没有封面时继续使用 CSS 主题和 emoji。

## mock 数据

- 4 个活动：运动会、插花课、志愿服务、健康讲座
- 覆盖先到先得、审核制、抽签制、收费、候补
- 3 条报名记录：待审核、报名成功、已签到
- 提交/取消报名会写入本地缓存，刷新后仍保留

## 手机号填写（个人主体）

个人主体小程序无法使用微信“手机号快速验证组件”，因此当前小程序不使用 `getPhoneNumber`，改为手动填写手机号，不做短信验证。

- 我的页面：编辑资料时填写手机号，调用 `PUT /users/me`
- 报名表单：如果表单包含 `phone` 字段，直接填写
- 后端只校验 `^1[3-9]\d{9}$`，不验证手机号真实性
- `POST /auth/phone` 仍保留给非个人主体/后续接入微信手机号组件使用，当前 UI 不调用

用户首次进入会静默创建 openid 账号；手机号、姓名可在“我的 → 编辑”或报名表单中手动填写。

## 与后端对接

接口封装在 `utils/api.js`，字段遵循 `docs/02-接口契约-小程序端.md`：

| 功能 | 接口 |
|---|---|
| 微信登录 | `POST /auth/login` |
| 手机号填写 | `PUT /users/me`（或报名表单 `phone` 字段） |
| 我的资料 | `GET/PUT /users/me` |
| 首页分类 | `GET /home` |
| 活动列表/详情 | `GET /activities`、`GET /activities/{id}` |
| 报名表单 | `GET /activities/{id}/form` |
| 提交报名 | `POST /activities/{id}/registrations` |
| 我的报名 | `GET /registrations`、`GET /registrations/{id}` |
| 取消报名 | `POST /registrations/{id}/cancel` |

`utils/request.js` 会自动带上 `Authorization: Bearer <token>`，并按统一响应 `{code,message,data,traceId}` 解包。

## 说明

- 当前为个人主体方案：手机号手动填写，不做短信验证；微信手机号组件仅非个人主体可用。
- 提交报名时如果手机号或姓名命中后台黑名单，会提示“请联系工作人员报名”。
- 用户头像已支持本地上传；报名表单里的 image/file 字段仍使用本地临时路径，真实附件上传接口未接入。
- 支付按钮为占位，提示“支付功能待接入”。
- 签到码当前为 mock 展示；真实二维码/核销接口待接入。
