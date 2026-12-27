import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'
import { extname } from 'node:path'
import { intent, quote } from './engine.js'
import { interpret } from './model.js'

const files = {
  '/discover.css': 'public/discover.css',
  '/discover.js': 'public/discover.js',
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
createServer(async (req, res) => {
  try {
    const path = req.url.split('?')[0]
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
}).listen(5180, '127.0.0.1')
