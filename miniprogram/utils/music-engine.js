/**
 * 白噪声合成引擎
 * 用 wx.createWebAudioContext 实时合成环境声，无需任何音频素材：
 *   - 噪声源：白噪声 / 粉红噪声 / 棕噪声（生成后无缝循环）
 *   - 滤波器：lowpass / highpass / bandpass 塑形
 *   - 调制：用 JS 定时器平滑改变增益与截止频率，做出海浪、阵风、流水等动态
 * 播放时长无限，永远不会"播完"，适合助眠场景。
 */

const BUFFER_SECONDS = 6

let audioCtx = null
const bufferCache = {}

function isSupported() {
  return typeof wx.createWebAudioContext === 'function'
}

function createCtx() {
  if (!audioCtx) {
    audioCtx = wx.createWebAudioContext()
  }
  return audioCtx
}

/* ---------------- 噪声生成 ---------------- */

function fillWhite(a) {
  for (let i = 0; i < a.length; i++) a[i] = Math.random() * 2 - 1
}

// Paul Kellet 粉红噪声近似算法
function fillPink(a) {
  let b0 = 0
  let b1 = 0
  let b2 = 0
  let b3 = 0
  let b4 = 0
  let b5 = 0
  let b6 = 0
  for (let i = 0; i < a.length; i++) {
    const w = Math.random() * 2 - 1
    b0 = 0.99886 * b0 + w * 0.0555179
    b1 = 0.99332 * b1 + w * 0.0750759
    b2 = 0.969 * b2 + w * 0.153852
    b3 = 0.8665 * b3 + w * 0.3104856
    b4 = 0.55 * b4 + w * 0.5329522
    b5 = -0.7616 * b5 - w * 0.016898
    a[i] = b0 + b1 + b2 + b3 + b4 + b5 + b6 + w * 0.5362
    b6 = w * 0.115926
  }
}

function fillBrown(a) {
  let last = 0
  for (let i = 0; i < a.length; i++) {
    const w = Math.random() * 2 - 1
    last = (last + 0.02 * w) / 1.02
    a[i] = last
  }
}

function normalize(a, peak) {
  let max = 0
  for (let i = 0; i < a.length; i++) {
    const v = a[i] < 0 ? -a[i] : a[i]
    if (v > max) max = v
  }
  if (max > 0) {
    const k = peak / max
    for (let i = 0; i < a.length; i++) a[i] *= k
  }
}

// 生成可无缝循环的噪声 buffer（首尾等功率交叉淡化，避免循环爆音）
function makeBuffer(ctx, type) {
  const sr = ctx.sampleRate || 44100
  const key = type + '_' + sr
  if (bufferCache[key]) return bufferCache[key]

  const len = Math.floor(sr * BUFFER_SECONDS)
  const fade = Math.floor(sr * 0.4)
  const raw = new Float32Array(len + fade)

  if (type === 'pink') fillPink(raw)
  else if (type === 'brown') fillBrown(raw)
  else fillWhite(raw)
  normalize(raw, 0.85)

  const buffer = ctx.createBuffer(1, len, sr)
  const ch = buffer.getChannelData(0)
  for (let i = 0; i < fade; i++) {
    const t = (i / fade) * Math.PI / 2
    ch[i] = raw[i] * Math.sin(t) + raw[len + i] * Math.cos(t)
  }
  for (let i = fade; i < len; i++) ch[i] = raw[i]

  bufferCache[key] = buffer
  return buffer
}

/* ---------------- 参数平滑 ---------------- */

function now() {
  return audioCtx ? audioCtx.currentTime : 0
}

function ramp(param, value, seconds) {
  const t = now()
  try {
    param.cancelScheduledValues(t)
    param.setValueAtTime(param.value, t)
    param.linearRampToValueAtTime(value, t + Math.max(0.03, seconds || 0.2))
  } catch (e) {
    try {
      param.value = value
    } catch (e2) {
      // ignore
    }
  }
}

// 一次性脉冲（用于篝火的噼啪声）
function burst(param, amp, attack, release) {
  const t = now()
  try {
    param.cancelScheduledValues(t)
    param.setValueAtTime(param.value, t)
    param.linearRampToValueAtTime(amp, t + attack)
    param.linearRampToValueAtTime(0.0001, t + attack + release)
  } catch (e) {
    // ignore
  }
}

/* ---------------- 声音配方 ---------------- */
// 每个配方返回 tick(t)，t 为播放秒数，用于缓慢调制，让声音"活"起来

const BUILDERS = {
  white: function (ctx, v) {
    const src = v.noise('white')
    const lp = v.biquad('lowpass', 13000, 0.7)
    const g = v.gain(0.55)
    src.connect(lp)
    lp.connect(g)
    g.connect(v.out)
    return null
  },

  pink: function (ctx, v) {
    const src = v.noise('pink')
    const lp = v.biquad('lowpass', 11000, 0.7)
    const g = v.gain(0.85)
    src.connect(lp)
    lp.connect(g)
    g.connect(v.out)
    return null
  },

  brown: function (ctx, v) {
    const src = v.noise('brown')
    const lp = v.biquad('lowpass', 800, 0.6)
    const g = v.gain(0.95)
    src.connect(lp)
    lp.connect(g)
    g.connect(v.out)
    return null
  },

  rain: function (ctx, v) {
    // 中频雨幕 + 高频雨滴 + 低频雨声底噪
    const a = v.noise('white')
    const bpA = v.biquad('bandpass', 1400, 0.35)
    const gA = v.gain(0.5)
    a.connect(bpA)
    bpA.connect(gA)
    gA.connect(v.out)

    const b = v.noise('white')
    const hpB = v.biquad('highpass', 3600, 0.6)
    const gB = v.gain(0.15)
    b.connect(hpB)
    hpB.connect(gB)
    gB.connect(v.out)

    const c = v.noise('pink')
    const lpC = v.biquad('lowpass', 420, 0.7)
    const gC = v.gain(0.28)
    c.connect(lpC)
    lpC.connect(gC)
    gC.connect(v.out)

    return function (t) {
      ramp(gA.gain, 0.5 + 0.08 * Math.sin(t * 0.42), 0.5)
      ramp(gB.gain, 0.15 + 0.06 * Math.sin(t * 0.27 + 1.3), 0.5)
      ramp(gC.gain, 0.28 + 0.05 * Math.sin(t * 0.19 + 0.7), 0.8)
    }
  },

  ocean: function (ctx, v) {
    // 低频涌浪 + 高频浪花
    const src = v.noise('pink')
    const lp = v.biquad('lowpass', 900, 0.7)
    const g = v.gain(0.35)
    src.connect(lp)
    lp.connect(g)
    g.connect(v.out)

    const foam = v.noise('white')
    const hp = v.biquad('highpass', 6000, 0.6)
    const gf = v.gain(0.02)
    foam.connect(hp)
    hp.connect(gf)
    gf.connect(v.out)

    return function (t) {
      const w = Math.pow(0.5 + 0.5 * Math.sin(t * (Math.PI * 2 / 12)), 1.7)
      const w2 = Math.pow(0.5 + 0.5 * Math.sin(t * (Math.PI * 2 / 7.3) + 2.1), 2)
      ramp(g.gain, 0.16 + 0.45 * w, 0.6)
      ramp(lp.frequency, 500 + 1500 * (0.6 * w + 0.4 * w2), 0.6)
      ramp(gf.gain, 0.008 + 0.05 * w * w2, 0.6)
    }
  },

  stream: function (ctx, v) {
    // 主水声 + 咕噜中频 + 低频溪底
    const a = v.noise('white')
    const bpA = v.biquad('bandpass', 2400, 0.9)
    const gA = v.gain(0.45)
    a.connect(bpA)
    bpA.connect(gA)
    gA.connect(v.out)

    const b = v.noise('white')
    const bpB = v.biquad('bandpass', 800, 1.1)
    const gB = v.gain(0.3)
    b.connect(bpB)
    bpB.connect(gB)
    gB.connect(v.out)

    const c = v.noise('pink')
    const lpC = v.biquad('lowpass', 320, 0.7)
    const gC = v.gain(0.22)
    c.connect(lpC)
    lpC.connect(gC)
    gC.connect(v.out)

    return function (t) {
      const bubble = (Math.sin(t * 1.9) + Math.sin(t * 0.73 + 1.1) + Math.sin(t * 3.1 + 0.4)) / 3
      ramp(bpA.frequency, 2200 + 700 * bubble, 0.25)
      ramp(gA.gain, 0.45 + 0.12 * bubble, 0.3)
      ramp(gB.gain, 0.3 + 0.08 * Math.sin(t * 0.73 + 1.1), 0.3)
    }
  },

  wind: function (ctx, v) {
    // 低频阵风 + 树叶摩擦
    const a = v.noise('brown')
    const lp = v.biquad('lowpass', 500, 1)
    const gA = v.gain(0.45)
    a.connect(lp)
    lp.connect(gA)
    gA.connect(v.out)

    const b = v.noise('white')
    const bp = v.biquad('bandpass', 1500, 0.7)
    const gB = v.gain(0.04)
    b.connect(bp)
    bp.connect(gB)
    gB.connect(v.out)

    return function (t) {
      const gust = Math.pow(0.5 + 0.5 * Math.sin(t * (Math.PI * 2 / 17)), 1.5)
      const gust2 = 0.5 + 0.5 * Math.sin(t * (Math.PI * 2 / 6.1) + 0.8)
      ramp(lp.frequency, 260 + 700 * gust, 0.7)
      ramp(gA.gain, 0.25 + 0.4 * gust, 0.7)
      ramp(bp.frequency, 1200 + 900 * gust2, 0.7)
      ramp(gB.gain, 0.015 + 0.09 * gust * gust2, 0.5)
    }
  },

  fire: function (ctx, v) {
    // 低频火焰底噪 + 随机噼啪爆裂
    const base = v.noise('brown')
    const lp = v.biquad('lowpass', 420, 0.7)
    const gb = v.gain(0.45)
    base.connect(lp)
    lp.connect(gb)
    gb.connect(v.out)

    const crack = v.noise('white')
    const bp = v.biquad('bandpass', 2600, 1.2)
    const gc = v.gain(0.0001)
    crack.connect(bp)
    bp.connect(gc)
    gc.connect(v.out)

    return function (t) {
      const flick = 0.5 + 0.5 * Math.sin(t * (Math.PI * 2 / 5.5))
      ramp(gb.gain, 0.38 + 0.12 * flick, 0.6)
      if (Math.random() < 0.28) {
        const big = Math.random() < 0.18
        burst(gc.gain, big ? 0.22 : 0.05 + Math.random() * 0.08, 0.012, big ? 0.22 : 0.12)
      }
    }
  }
}

/* ---------------- 声音实例 ---------------- */

function createVoice(ctx, dest, presetId) {
  const out = ctx.createGain()
  out.gain.value = 0.0001
  out.connect(dest)

  const sources = []
  const nodes = [out]

  const v = {
    out: out,
    noise: function (type) {
      const src = ctx.createBufferSource()
      src.buffer = makeBuffer(ctx, type)
      src.loop = true
      sources.push(src)
      return src
    },
    biquad: function (type, freq, q) {
      const f = ctx.createBiquadFilter()
      f.type = type
      f.frequency.value = freq
      if (q !== undefined) f.Q.value = q
      nodes.push(f)
      return f
    },
    gain: function (value) {
      const g = ctx.createGain()
      g.gain.value = value
      nodes.push(g)
      return g
    }
  }

  const builder = BUILDERS[presetId] || BUILDERS.white
  const tick = builder(ctx, v) || null

  return {
    out: out,
    tick: tick,
    start: function () {
      for (let i = 0; i < sources.length; i++) {
        try {
          sources[i].start(0, Math.random() * BUFFER_SECONDS)
        } catch (e) {
          try {
            sources[i].start()
          } catch (e2) {
            // ignore
          }
        }
      }
    },
    dispose: function () {
      for (let i = 0; i < sources.length; i++) {
        try {
          sources[i].stop()
        } catch (e) {
          // ignore
        }
        try {
          sources[i].disconnect()
        } catch (e) {
          // ignore
        }
      }
      for (let i = 0; i < nodes.length; i++) {
        try {
          nodes[i].disconnect()
        } catch (e) {
          // ignore
        }
      }
    }
  }
}

/* ---------------- 播放器 ---------------- */

function Player() {
  this.ctx = null
  this.master = null
  this.voice = null
  this.volume = 0.7
  this.presetId = ''
  this.playing = false
  this._tickTimer = null
}

Player.prototype.ensure = function () {
  if (this.ctx) return this.ctx
  this.ctx = createCtx()
  this.master = this.ctx.createGain()
  this.master.gain.value = this.volume
  try {
    const comp = this.ctx.createDynamicsCompressor()
    comp.threshold.value = -12
    comp.ratio.value = 6
    this.master.connect(comp)
    comp.connect(this.ctx.destination)
  } catch (e) {
    this.master.connect(this.ctx.destination)
  }
  return this.ctx
}

Player.prototype.setVolume = function (v) {
  this.volume = Math.max(0, Math.min(1, v))
  if (this.master) ramp(this.master.gain, this.volume, 0.12)
}

// 播放（默认 1.2s 淡入，与其他声音交叉淡化）
Player.prototype.play = function (presetId, fade) {
  if (!isSupported()) return false
  const ctx = this.ensure()
  const f = fade === undefined ? 1.2 : fade
  if (ctx.state === 'suspended') {
    try {
      ctx.resume()
    } catch (e) {
      // ignore
    }
  }

  if (this.voice) {
    const old = this.voice
    this.voice = null
    ramp(old.out.gain, 0.0001, f)
    setTimeout(function () {
      old.dispose()
    }, f * 1000 + 200)
  }

  const voice = createVoice(ctx, this.master, presetId)
  voice.start()
  ramp(voice.out.gain, 1, f)
  this.voice = voice
  this.presetId = presetId
  this.playing = true

  const self = this
  const t0 = ctx.currentTime
  clearInterval(this._tickTimer)
  this._tickTimer = setInterval(function () {
    if (!self.voice || !self.voice.tick || !self.ctx) return
    try {
      self.voice.tick(self.ctx.currentTime - t0)
    } catch (e) {
      // ignore
    }
  }, 200)

  return true
}

// 停止（默认 1s 淡出）
Player.prototype.stop = function (fade) {
  this.playing = false
  clearInterval(this._tickTimer)
  this._tickTimer = null
  const voice = this.voice
  if (!voice) return
  this.voice = null
  const f = fade === undefined ? 1 : fade
  ramp(voice.out.gain, 0.0001, f)
  setTimeout(function () {
    voice.dispose()
  }, Math.max(400, f * 1000 + 200))
}

const player = new Player()
player.isSupported = isSupported

module.exports = player
