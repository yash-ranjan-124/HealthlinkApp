const test = require('node:test')
const assert = require('node:assert/strict')
const { execFileSync } = require('node:child_process')
const { readFileSync } = require('node:fs')

function blocked(path, body) {
  return /^(data|app_screen|routes|libs|views|public)\/|(^|\/)\.env|[.](sql|pem|key|dump|sqlite|bak)$/i.test(path)
    || /-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:password|passwd|secret|api[_-]?key|token)["']?\s*[:=]\s*["'][^"'\r\n]+["']|(?:mysql|postgres(?:ql)?):\/\/[^/\s]+:[^/\s]+@|gh[pousr]_[\w]{30,}|AKIA[A-Z0-9]{16}/i.test(body)
}

test('deny legacy inputs and common credential literals without logging contents', () => {
  const files = execFileSync('git', ['ls-files', '-z'], {encoding:'utf8'})
  for (const path of files.split('\0').filter(Boolean)) {
    assert.ok(!blocked(path, readFileSync(path, 'utf8')), 'Blocked input in ' + path)
  }
})

test('reject sample leaks', () => {
  assert.ok(blocked('data/export.sql', ''))
  assert.ok(blocked('config.js', 'password' + ' = "sample"'))
  assert.ok(blocked('config.json', JSON.stringify({['api' + 'Key']:'sample'})))
})

test('pilot has distinct synthetic identities and one patient per clinic', () => {
  const { clinics, members } = require('./fixtures/pilot.json')
  assert.equal(new Set(clinics).size, 2)
  assert.equal(clinics.length, 2)
  assert.deepEqual(members.map(m => m.role).sort(), ['admin','coach','patient','patient','provider'])
  assert.equal(new Set(members.map(m => m.id)).size, members.length)
  for (const clinic of clinics) {
    assert.match(clinic, /^demo-[a-z]+$/)
    assert.equal(members.filter(m => m.clinic === clinic && m.role === 'patient').length, 1)
  }
  for (const m of members) {
    assert.deepEqual(Object.keys(m).sort(), ['clinic','id','role'])
    assert.match(m.id, /^demo-[a-z]\d+$/)
    assert.ok(clinics.includes(m.clinic))
  }
})
