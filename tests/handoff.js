// Run with node tests/handoff.js. Only offline, synthetic data.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const path = require('node:path')
const posts = []
const env = vm.createContext({
  desktop: {postMessage: m => posts.push(m)},
  writeClipboard: async text => posts.push({action:'copy',text}),
  button: () => '', html: () => {}, URL
})
vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/flow.js'),'utf8'),env)

async function run(){
  const anonymous = '[White "White"]\n[Black "Black"]\n\n1. f3 e5 2. g4 Qh4# 0-1'
  const named = anonymous.replace('"White"', '"A+B & Š"')
  env.scores = {anonymous, named}
  vm.runInContext('preview=scores',env)
  for(const useNames of [false,true]){
    vm.runInContext('needsNames='+useNames,env)
    await env.sendAction('handoff')
    assert.equal(posts.length,1)
    const msg = posts.pop()
    assert.equal(msg.action,'open')
    const link = new URL(msg.url)
    assert.equal(link.origin+link.pathname,'https://www.chess.com/analysis')
    assert.equal(link.hash,'')
    assert.deepEqual([...link.searchParams],[['pgn',useNames?named:anonymous]])
  }
  env.scores.named = named.repeat(200)
  await env.sendAction('handoff')
  assert.equal(posts[0].text,env.scores.named)
  assert.equal(posts[1].url,'https://www.chess.com/analysis')
  assert.equal(vm.runInContext('memoryIds({imported:[],previous:[2,3]}).length',env),0)
  assert.equal(vm.runInContext('memoryIds({imported:[4],previous:[2,3]}).join()',env),'4')
}
run().catch(error => {console.error(error); process.exitCode=1})

const dates=vm.createContext({
  document:{querySelector:()=>({}),getElementById:()=>({}),addEventListener(){}},
  window:{addEventListener(){}}
})
vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/app.js'),'utf8').replace(/^init\(\)$/m,''),dates)
for(const [source,expected] of [['2024.02.29','2024-02-29'],['2024-02-29','2024-02-29'],
    ['2024.??.??','2024'],['2024.08.??','2024-08'],['????.??.??','Undated'],['','Undated']]){
  dates.value=source
  assert.equal(vm.runInContext('day(value)',dates),expected)
}
assert.match(vm.runInContext("dateField('2024.02.29')",dates),/value="2024-02-29"/)
assert.ok(vm.runInContext("dateKey({Date:'2024-03-01'})>dateKey({Date:'2024.02.29'})",dates))
