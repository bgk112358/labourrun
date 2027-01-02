# 开源组件与数据声明

## 性格测试题库与 16 型人格说明

本项目中的 93 道性格测试题目（`personality_question`）以及 16 型人格介绍文案（`personality_type`）参考并改编自：

- 项目：zcw576020095/mbti-test
- 地址：https://github.com/zcw576020095/mbti-test
- 许可证：MIT License（Copyright (c) 2025）

原项目声明该题库为“非官方、结构兼容的替代测试”，本项目同样仅将其用于自我探索和娱乐参考，不作为专业心理诊断，也不代表与 MBTI® 官方机构存在任何关联。

MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## 单向历（CEFR 词表与英文释义）

单向历模块的词汇等级数据参考：

- CEFR-J Vocabulary Profile（A1–B2）与 Octanove Vocabulary Profile（C1–C2），经
  https://github.com/lratusa/wordmaster-wordlists 整理，采用 CC BY-SA 4.0 许可。
- 英文释义来自 Free Dictionary API（https://dictionaryapi.dev，数据来源 Wiktionary，CC BY-SA）。

本项目 `english_vocab` 表中的词汇等级与释义数据作为上述数据的衍生整理，按 CC BY-SA 4.0 许可使用；如再分发请保留本声明。单向历文章与题目为基于公版《伊索寓言》改编的原创练习内容。

单向历扩充文章（V30）改编自公版作品：《伊索寓言》（Aesop's Fables）、安徒生童话、格林童话、欧·亨利短篇小说、奥斯卡·王尔德童话、萨基《敞开的窗户》、凯特·肖邦《一小时的故事》、爱伦·坡《泄密的心》、莫泊桑《项链》等公版文学作品的简化改写，题目与中文翻译为原创内容，出处已在每篇文章的 `source` 字段标注。

## 塔罗牌牌面图片（韦特塔罗）

塔罗牌模块 `backend/app/static/tarot/card_00.jpg` ～ `card_77.jpg` 共 78 张牌面，来自公有领域的韦特塔罗（Rider–Waite–Smith Tarot）：

- 原画：Pamela Colman Smith，首次出版于 1909–1910 年，已进入公有领域。
- 图片来源：Wikimedia Commons（Rider-Waite tarot deck 分类下的 RWS Tarot 扫描图，如 `RWS_Tarot_00_Fool.jpg` 及 `RWS Tarot 1910 - ...` 系列）。
- 本项目对图片做了等比缩小与 JPEG 压缩，仅用于牌面展示与分享海报绘制；牌背样式为本项目自绘。

小程序页面中的塔罗牌结果仅供文化娱乐与自我探索参考，不构成任何专业建议。
