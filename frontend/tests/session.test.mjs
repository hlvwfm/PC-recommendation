// Hai tab cùng gia hạn phiên. Mỗi máy chủ Vite nạp một bản api.ts riêng, giống hai tab.
import assert from 'node:assert/strict'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {after,beforeEach,test} from 'node:test'
import {fileURLToPath} from 'node:url'
import {createServer} from 'vite'

const root=fileURLToPath(new URL('..',import.meta.url))
const servers=await Promise.all([1,2].map(tab=>createServer({root,configFile:false,logLevel:'error',cacheDir:join(tmpdir(),'pcinsight-test-'+tab),
  optimizeDeps:{noDiscovery:true},server:{middlewareMode:true,ws:false,hmr:false,watch:null},appType:'custom'})))
const [one,two]=await Promise.all(servers.map(server=>server.ssrLoadModule('/src/api.ts')))
after(()=>Promise.all(servers.map(server=>server.close())))

const store=new Map()
globalThis.localStorage={getItem:key=>store.get(key)??null,setItem:(key,value)=>store.set(key,value),removeItem:key=>store.delete(key)}
globalThis.window={dispatchEvent(){}}
let queue=Promise.resolve()
Object.defineProperty(globalThis,'navigator',{configurable:true,value:{locks:{request:(_,work)=>{
  const result=queue.then(work)
  queue=result.catch(()=>{})
  return result
}}}})

// Máy chủ giả: mỗi refresh token chỉ dùng được một lần, như backend.
let valid,access,renewals,failure
const reply=(status,body={})=>new Response(JSON.stringify(body),{status})
globalThis.fetch=async(url,options)=>{
  await new Promise(done=>setTimeout(done,5))
  if(!url.endsWith('/auth/refresh'))return options.headers.Authorization==='Bearer '+access?reply(200,[]):reply(401)
  renewals++
  if(failure)return reply(failure)
  if(JSON.parse(options.body).refresh_token!==valid)return reply(401)
  valid='refresh-new';access='access-new'
  return reply(200,{access_token:access,refresh_token:valid,user:{id:1}})
}

beforeEach(()=>{
  valid='refresh-old';access='none';renewals=0;failure=0
  one.saveSession({access_token:'access-old',refresh_token:'refresh-old',user:{id:1}})
})

test('two tabs renew once and both stay signed in',async()=>{
  await Promise.all([one.api('/builds',{},true),two.api('/builds',{},true)])
  assert.equal(renewals,1)
  assert.equal(one.readSession().refresh_token,'refresh-new')
})

test('saving the profile in one tab keeps the tokens renewed by another',async()=>{
  await one.api('/builds',{},true)
  two.saveUser({id:1,name:'Tên mới'})
  assert.deepEqual([one.readSession().refresh_token,one.readSession().user.name],['refresh-new','Tên mới'])
})

test('a rejected token signs out',async()=>{
  failure=401
  await assert.rejects(one.api('/builds',{},true))
  assert.equal(one.readSession(),null)
})

test('a busy server does not sign out',async()=>{
  for(failure of [429,503]){
    await assert.rejects(one.api('/builds',{},true))
    assert.equal(one.readSession()?.refresh_token,'refresh-old')
  }
})
