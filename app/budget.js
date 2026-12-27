import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'

const files = execFileSync('git', ['ls-files', '-z', '--cached', '--others', '--exclude-standard'], {
  encoding: 'utf8',
}).split('\0')
let total = 0
for (const path of files.filter((p) => /\.(m?[jt]sx?|css|html|py|bat|ps1|sql|ipynb)$/.test(p))) {
  const source = readFileSync(path, 'utf8')
  const lines = source.trimEnd().split(/\r?\n/)
  const limit = path.startsWith('tests-next/') ? 500 : 400
  assert(lines.length <= limit, path + ' exceeds ' + limit + ' lines')
  total += lines.filter((line) => line.trim()).length
}
assert(total <= 3800, 'Source budget exceeded')
process.stdout.write('Source lines: ' + total + ' / 3800\n')
