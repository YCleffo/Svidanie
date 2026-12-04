// Local, deterministic Open Graph artwork; no external requests or user data.
import { chromium } from 'playwright'
import { readFileSync, mkdirSync } from 'node:fs'
import { resolve } from 'node:path'

const out = resolve('public/og')
mkdirSync(out, { recursive: true })
const logo = readFileSync('public/brand/Lovrenta-transparent.svg').toString('base64')
const font = name => readFileSync('node_modules/@fontsource-variable/nunito/files/nunito-' + name + '-wght-normal.woff2').toString('base64')
const latin = font('latin'), cyrillic = font('cyrillic')
const browser = await chromium.launch({ channel: process.env.E2E_USE_SYSTEM_CHROME === '1' ? 'chrome' : undefined })
const designs = [
  ['defender','С 23 Февраля!','Личное поздравление для него','#dce8f2','#345d7d','★'],
  ['valentine','С Днём святого\nВалентина!','Подари маленькую валентинку','#f8dce7','#ad315e','♡'],
  ['home','Онлайн-открытки','Личное послание в один клик','#fcf1f4','#a8295e','♡'],
  ['date','Приглашение\nна свидание','Маленький сюрприз, большие чувства','#fcf1f4','#a8295e','♡'],
  ['birthday','С днём\nрождения!','Подари праздник близкому человеку','#faf0e6','#8052a0','✦'],
  ['spring','С 8 Марта!','Весна начинается с тёплых слов','#eaf2e6','#43795e','✿'],
]
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 })
  for (const [name,title,lead,bg,ink,symbol] of designs) {
    await page.setContent('<style>@font-face{font-family:N;src:url(data:font/woff2;base64,'+latin+');font-weight:200 900}@font-face{font-family:N;src:url(data:font/woff2;base64,'+cyrillic+');font-weight:200 900;unicode-range:U+0400-052F,U+2116}*{box-sizing:border-box}body{margin:0;width:1200px;height:630px;background:'+bg+';font-family:N,sans-serif;color:#352b32;padding:70px;display:flex;align-items:center;gap:60px}.copy{flex:1}.brand{display:flex;align-items:center;gap:12px;font-size:32px;font-weight:850;color:#840645}.brand img{width:58px;height:58px}h1{font-size:65px;line-height:1.03;letter-spacing:-2px;white-space:pre-line;margin:38px 0 20px;color:'+ink+'}p{font-size:28px;line-height:1.35;margin:0;max-width:520px}.art{width:360px;height:430px;border-radius:54px;background:white;display:grid;place-items:center;position:relative}.envelope{width:270px;height:160px;background:'+ink+';border-radius:16px;position:relative;margin-top:90px}.paper{position:absolute;left:28px;right:28px;top:-105px;height:170px;background:'+bg+';border-radius:16px;display:grid;place-items:center;font:100px Arial,sans-serif;color:'+ink+'}.flap{position:absolute;inset:0;background:'+ink+';clip-path:polygon(0 0,50% 48%,100% 0,100% 100%,0 100%);border-radius:16px}.dots{position:absolute;top:24px;right:28px;color:'+ink+';font-size:32px}</style><div class="copy"><div class="brand"><img src="data:image/svg+xml;base64,'+logo+'">Lovrenta</div><h1>'+title+'</h1><p>'+lead+'</p></div><div class="art"><span class="dots">✧</span><div class="envelope"><div class="paper">'+symbol+'</div><div class="flap"></div></div></div>')
    await page.evaluate(() => document.fonts.ready)
    await page.screenshot({ path: resolve(out,name+'.png') })
    console.log('OG_PASS',name)
  }
} finally { await browser.close() }
