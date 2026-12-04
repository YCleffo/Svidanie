// Deterministic, privacy-safe social cards. Only fixed artwork and product copy.
import { chromium } from 'playwright'
import { readFileSync, mkdirSync } from 'node:fs'
import { resolve } from 'node:path'

const out = resolve('public/og')
mkdirSync(out, { recursive: true })
const logo = readFileSync('public/brand/Lovrenta-transparent.svg').toString('base64')
const font = (family, subset) => readFileSync('node_modules/@fontsource-variable/' + family + '/files/' + family + '-' + subset + '-wght-normal.woff2').toString('base64')
const latin = font('nunito', 'latin'), cyrillic = font('nunito', 'cyrillic')
const fredoka = font('fredoka', 'latin')
const designs = [
  { name: 'defender', label: 'ЛИЧНОЕ ПОЗДРАВЛЕНИЕ', lines: ['Для тебя', 'сюрприз!'], lead: 'Тёплые слова уже ждут внутри.', bg: '#dce8f2', paper: '#f5f9ff', ink: '#345d7d', accent: '#7899b5', icon: 'star' },
  { name: 'valentine', label: 'ЛИЧНАЯ ВАЛЕНТИНКА', lines: ['Маленькая', 'валентинка'], lead: 'Внутри — кое-что только для тебя.', bg: '#f8dce7', paper: '#fff6fa', ink: '#ad315e', accent: '#d45485', icon: 'heart' },
  { name: 'date', label: 'ЛИЧНОЕ ПРИГЛАШЕНИЕ', lines: ['Пойдём на', 'свидание?'], lead: 'Внутри — кое-что только для тебя.', bg: '#fcebf0', paper: '#fffafc', ink: '#8e2858', accent: '#d45485', icon: 'heart' },
  { name: 'birthday', label: 'ПРАЗДНИЧНЫЙ СЮРПРИЗ', lines: ['Для тебя', 'сюрприз!'], lead: 'Открой, чтобы узнать, что внутри.', bg: '#fbeedc', paper: '#fffcf7', ink: '#8c4f83', accent: '#c88854', icon: 'gift' },
  { name: 'spring', label: 'ВЕСЕННЕЕ ПОСЛАНИЕ', lines: ['Немного', 'весны для тебя'], lead: 'Тёплые слова уже ждут внутри.', bg: '#eaf3e6', paper: '#fafff8', ink: '#366c4e', accent: '#85a66b', icon: 'flower' },
  { name: 'winter', label: 'НОВОГОДНЕЕ ПОСЛАНИЕ', lines: ['Тебя ждёт', 'маленькое чудо'], lead: 'Загляни внутрь — там волшебство.', bg: '#e8eefb', paper: '#fbfcff', ink: '#41568c', accent: '#7899c5', icon: 'star' },
  { name: 'surprise', label: 'ЛИЧНОЕ ПОСЛАНИЕ', lines: ['Псс… это', 'для тебя!'], lead: 'Кто-то приготовил маленький сюрприз.', bg: '#f3eaf7', paper: '#fdfaff', ink: '#7b458e', accent: '#b68ac5', icon: 'heart' },
]
const icons = {
  heart: '<path d="M100 166 35 103C-6 62 49 10 100 62c51-52 106 0 65 41Z" fill="currentColor"/>',
  gift: '<g fill="none" stroke="currentColor" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"><rect x="38" y="83" width="124" height="84" rx="12"/><rect x="26" y="59" width="148" height="31" rx="9"/><path d="M100 60v107M100 59C48 59 40 21 65 25c19 2 35 34 35 34Zm0 0c52 0 60-38 35-34-19 2-35 34-35 34Z"/></g>',
  flower: '<g fill="currentColor"><ellipse cx="100" cy="48" rx="22" ry="38"/><ellipse cx="100" cy="48" rx="22" ry="38" transform="rotate(72 100 100)"/><ellipse cx="100" cy="48" rx="22" ry="38" transform="rotate(144 100 100)"/><ellipse cx="100" cy="48" rx="22" ry="38" transform="rotate(216 100 100)"/><ellipse cx="100" cy="48" rx="22" ry="38" transform="rotate(288 100 100)"/><circle cx="100" cy="100" r="24" fill="#fff"/></g>',
  star: '<path d="m100 15 19 65 66 20-66 20-19 65-20-65-65-20 65-20Z" fill="currentColor"/>',
}
const browser = await chromium.launch({ channel: process.env.E2E_USE_SYSTEM_CHROME === '1' ? 'chrome' : undefined })
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 })
  for (const d of designs) {
    await page.setContent('<style>@font-face{font-family:N;src:url(data:font/woff2;base64,'+latin+');font-weight:200 900}@font-face{font-family:N;src:url(data:font/woff2;base64,'+cyrillic+');font-weight:200 900;unicode-range:U+0400-052F,U+2116}@font-face{font-family:F;src:url(data:font/woff2;base64,'+fredoka+');font-weight:300 700}*{box-sizing:border-box}body{margin:0;width:1200px;height:630px;background:'+d.bg+';font-family:N,sans-serif;color:#3b2d37;overflow:hidden}.shell{position:absolute;inset:24px;border:2px solid '+d.accent+'55;border-radius:44px;padding:45px 55px;display:grid;grid-template-columns:1fr 438px;align-items:center;gap:28px}.brand{display:flex;align-items:center;gap:8px;font:600 35px F,sans-serif;color:#840645}.brand img{width:52px;height:52px}.eyebrow{font-weight:850;font-size:18px;letter-spacing:2.2px;color:'+d.ink+';margin-top:34px}h1{font-size:68px;line-height:1.04;letter-spacing:-2.8px;color:'+d.ink+';margin:14px 0 18px;font-weight:900}p{font-size:27px;line-height:1.3;max-width:530px;margin:0}.cta{display:inline-flex;align-items:center;gap:12px;margin-top:25px;font-weight:850;font-size:24px;color:'+d.ink+'}.cta svg{width:24px;height:24px}.art{position:relative;height:450px;display:grid;place-items:center}.halo{width:385px;height:385px;border-radius:50%;background:'+d.paper+';position:absolute}.envelope{width:355px;height:226px;background:'+d.accent+';position:relative;top:79px;border-radius:24px;box-shadow:0 20px 35px #56304722}.letter{position:absolute;width:260px;height:273px;left:47px;top:-157px;border-radius:23px;background:'+d.paper+';border:3px solid '+d.accent+'55;display:grid;place-items:center;transform:rotate(-7deg);box-shadow:0 7px 18px #56304715;color:'+d.ink+'}.letter svg{width:130px;height:130px}.letter:after{content:"";position:absolute;bottom:28px;width:74px;height:7px;border-radius:20px;background:'+d.accent+'45}.fold{position:absolute;inset:0;background:'+d.ink+';clip-path:polygon(0 0,50% 58%,100% 0,100% 100%,0 100%);border-radius:24px;opacity:.94}.seal{position:absolute;top:104px;left:155px;border-radius:50%;background:'+d.paper+';width:45px;height:45px;display:grid;place-items:center;color:'+d.ink+';font-size:26px;font-weight:900}.spark{position:absolute;color:'+d.accent+';font-size:51px}.s1{top:12px;right:38px}.s2{top:95px;left:0;font-size:30px}.s3{bottom:14px;right:18px;font-size:35px}</style><div class="shell"><div><div class="brand"><img src="data:image/svg+xml;base64,'+logo+'">Lovrenta</div><div class="eyebrow">'+d.label+'</div><h1>'+d.lines.join('<br>')+'</h1><p>'+d.lead+'</p><div class="cta">Тык сюда <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14m-6-6 6 6-6 6"/></svg></div></div><div class="art"><div class="halo"></div><span class="spark s1">✧</span><span class="spark s2">✦</span><span class="spark s3">✧</span><div class="envelope"><div class="letter"><svg viewBox="0 0 200 200">'+icons[d.icon]+'</svg></div><div class="fold"></div><div class="seal">♡</div></div></div></div>')
    await page.evaluate(() => document.fonts.ready)
    const boxes = await page.locator('h1').evaluate(el => ({ width: el.scrollWidth, client: el.clientWidth }))
    if (boxes.width > boxes.client + 1) throw new Error('Overflow in ' + d.name)
    await page.screenshot({ path: resolve(out, 'invite-' + d.name + '.png') })
    console.log('OG_PASS', d.name)
  }
} finally { await browser.close() }