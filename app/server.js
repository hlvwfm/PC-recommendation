import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import { extname } from 'node:path'
import { pathToFileURL } from 'node:url'
import { intent, quote } from './engine.js'
import { summarizeDiscovery } from './catalog.js'
import { evaluateIntlGate } from './intl.js'
import { summarizeVnMarket } from './market.js'
import { interpret } from './model.js'

const files = {
  '/discover.css': 'public/discover.css',
  '/market.css': 'public/market.css',
  '/discover.js': 'public/discover.js',
  '/explorer.js': 'public/explorer.js',
  '/watchlist.js': 'public/watchlist.js',
  '/editorial.js': 'public/editorial.js',
  '/graphics-card.webp': 'frontend/public/graphics-card.webp',
  '/catalog-hardware.webp': 'frontend/public/catalog-hardware.webp',
  '/silicon-closeup.webp': 'frontend/public/silicon-closeup.webp',
  '/': 'public/index.html',
  '/style.css': 'public/style.css',
  '/sheet.css': 'public/sheet.css',
  '/buyer.js': 'public/buyer.js',
  '/ui.js': 'public/ui.js',
  '/tower.webp': 'public/tower.webp',
  '/lucide.css': 'node_modules/lucide-static/font/lucide.css',
  '/lucide.woff2': 'node_modules/lucide-static/font/lucide.woff2',
}
for (const weight of [400, 600, 800]) {
  for (const subset of ['latin', 'vietnamese']) {
    const file = 'be-vietnam-pro-' + subset + '-' + weight + '-normal.woff2'
    files['/' + file] = 'node_modules/@fontsource/be-vietnam-pro/files/' + file
  }
}
const types = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript',
  '.css': 'text/css',
  '.webp': 'image/webp',
  '.woff2': 'font/woff2',
}
let busy = false
let discoveryCache = null

async function search(req) {
  let body = ''
  for await (const chunk of req.setEncoding('utf8')) {
    body += chunk
    if (body.length > 1500) throw Error('Too large')
  }
  const data = JSON.parse(body)
  if (typeof data.query !== 'string') return intent.parse(data)
  if (busy || !data.query.trim() || data.query.length > 300) throw Error('Invalid request')
  busy = true
  try {
    return await interpret(data.query)
  } finally {
    busy = false
  }
}

async function readJson(relPath, fallback) {
  try {
    return JSON.parse(await readFile(new URL('../' + relPath, import.meta.url), 'utf8'))
  } catch {
    return fallback
  }
}

export function createApp() {
  return createServer(async (req, res) => {
    try {
      const path = req.url.split('?')[0]
      if (req.method === 'GET' && path === '/api/discovery') {
        if (!discoveryCache) discoveryCache = summarizeDiscovery()
        res.setHeader('Content-Type', 'application/json')
        return res.end(JSON.stringify(discoveryCache))
      }
      if (req.method === 'GET' && path === '/api/market') {
        const prices = await readJson('data/prices-vn.json', [])
        const pilot = await readJson('data/intl-gpu-pilot.json', [])
        const ref = await readJson('data/intl-us-ref.json', { matches: [] })
        const body = { vn: summarizeVnMarket(prices), us: evaluateIntlGate(pilot, ref.matches) }
        res.setHeader('Content-Type', 'application/json')
        return res.end(JSON.stringify(body))
      }
      if (req.method === 'GET' && Object.hasOwn(files, path)) {
        const file = files[path]
        const data = await readFile(new URL('../' + file, import.meta.url))
        res.setHeader('Content-Type', types[extname(file)])
        return res.end(data)
      }
      if (path === '/search' && req.method === 'POST' && req.headers['content-type'] === 'application/json') {
        const input = await search(req)
        res.setHeader('Content-Type', 'application/json')
        return res.end(JSON.stringify(input.question ? input : quote(input)))
      }
      res.writeHead(404).end()
    } catch {
      res.writeHead(422).end()
    }
  })
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const port = Number(process.env.PORT) || 5180
  createApp().listen(port, '127.0.0.1')
}
