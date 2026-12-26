import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import worker from './dist/server/index.js'
const db=new DatabaseSync(':memory:')
db.exec(readFileSync('drizzle/0000_store.sql','utf8'))
const DB={prepare:q=>({bind:(...v)=>({first:()=>db.prepare(q).get(...v),run:()=>({meta:db.prepare(q).run(...v)})}),all:()=>db.prepare(q).all()}),batch:arr=>arr.map(s=>s.run())}
let cookie='',rev,config={}
async function post(action,b={},status=200){
 const r=await worker.fetch(new Request('https://vm.test/api',{method:'POST',headers:{cookie,origin:'https://vm.test','content-type':'application/json'},body:JSON.stringify({action,rev,...b})}),{DB,...config})
 const x=await r.json()
 assert.equal(r.status,status,JSON.stringify(x))
 if(r.headers.has('set-cookie'))cookie=r.headers.get('set-cookie').split(';')[0]
 if(x.rev!=null)rev=x.rev
 return x
}
const user={name:'Vendor',shop:'Store',email:'foo@test.example',password:'only-test',confirm:'only-test'}
await post('read',{},401)
await post('register',user)
await post('read')
const item=(await post('stock',{name:'Tea',amount:2000,qty:10})).stock[0]
assert.equal((await post('sale',{id:item.id,qty:2})).stock[0].qty,8)
await post('sale',{id:item.id,qty:1,rev:1},409)
await post('credit',{name:'A',amount:20000})
await post('paid',{name:'A',amount:25000},400)
await post('paid',{name:'A',amount:5000})
assert.equal((await post('ask',{q:'pricing'})).chat.length,1)
await post('profile',{name:'Owner',shop:'New',lang:'Hindi'})
await post('logout')
await post('register',{...user,email:'second@test.example'})
assert.equal((await post('read')).stock.length,0)
await post('login',user)
assert.equal((await post('read')).shop,'New')
console.log('Workspace checks passed')
const ask=(agent,q)=>post('ask',{agent,q})
const preview=await ask('inventory','Add 5 Tea')
assert.equal(preview.stock[0].qty,8)
assert.ok(preview.pending)
const id=preview.pending.id
await post('confirm',{agent:'sales',id},409)
assert.equal((await post('confirm',{agent:'inventory',id})).stock[0].qty,13)
await post('confirm',{agent:'inventory',id},409)
assert.equal((await ask('overview','Delete Tea')).pending,null)
assert.equal((await ask('sales','Credit Rahul 200')).pending,null)
for(const [agent,q] of [['saathi','Rahul ko 200 udhaar'],['udhaar','Rahul ne 100 wapas diye'],['sales','बेचो २ Tea'],['saathi','नया चाय १० २५'],['profile','दुकान का नाम नागा']]){
 const r=await ask(agent,q);assert.ok(r.pending,q);await post('confirm',{agent,id:r.pending.id})
}
const state=await post('read')
assert.equal(state.shop,'नागा')
assert.equal(state.stock[0].qty,11)
assert.equal(state.credit[0].amount,-10000)
assert.equal(state.stock[1].price,2500)
assert.equal(state.credit[0].name,'Rahul')
const del=await ask('inventory','Delete Tea')
assert.equal((await post('cancel',del.pending)).stock.length,2)
console.log('Agent roles, confirmations, Hindi and Hinglish passed')
for (const [agent,q] of [['overview','लक्ष्य ५०००'],['inventory','Price Tea 30'],['sales','Undo last sale']]){
 const p=await ask(agent,q);assert.ok(p.pending,q);await post('confirm',p.pending)
}
const updated=await post('read')
assert.equal(updated.goal,500000)
assert.equal(updated.stock[0].price,3000)
assert.equal(updated.stock[0].qty,13)
assert.equal(updated.reversals.length,1)
assert.match((await ask('udhaar','Rahul ka udhaar')).chat.at(-1)[1],/Rahul.*100/)
assert.ok(!(await ask('sales','Delete Tea')).pending)
console.log('Target, pricing, repayment lookup and reversal passed')
const orig=globalThis.fetch
let sent
globalThis.fetch=async (url,req)=>{
 if(url.includes('/identity/token'))return Response.json({access_token:'test'})
 sent=JSON.parse(req.body)
 return Response.json({choices:[{message:{content:'Mock response'}}]})
}
config={WATSONX_API_KEY:'test',WATSONX_PROJECT_ID:'test'}
const response=await post('ask',{agent:'saathi',q:'Pricing tips',lang:'Hindi'})
assert.equal(sent.model_id,'meta-llama/llama-3-3-70b-instruct')
assert.match(sent.messages[0].content,/Hindi/)
assert.match(response.chat.at(-1)[1],/Mock response/)
globalThis.fetch=orig
console.log('Mocked watsonx chat passed')
config={VM_WX_VAULT:Buffer.from(crypto.getRandomValues(new Uint8Array(32))).toString('base64')}
db.exec('delete from limits')
const params={ibmKey:'isolated-test-fixture',region:'us-south',project:crypto.randomUUID()}
let answer='OK'
globalThis.fetch=async(url,req)=>{
 if(url.startsWith('https://iam.cloud.ibm.com/')){
  assert.equal(req.body.get('apikey'),params.ibmKey)
  return Response.json({access_token:'test'})
 }
 assert.ok(url.startsWith('https://us-south.ml.cloud.ibm.com/'))
 sent=JSON.parse(req.body)
 assert.equal(sent.project_id,params.project)
 return Response.json({choices:[{message:{content:answer}}]})
}
await post('connectIBM',{...params,region:'bad'},400)
const connected=await post('connectIBM',params)
assert.equal(connected.connected,true)
assert.ok(!('wx' in connected))
assert.ok(!db.prepare('select data from stores').get().data.includes(params.ibmKey))
answer='Advice'
for(const agent of ['saathi','inventory','overview','profile','sales','udhaar']){
 const data=await post('ask',{agent,q:'Please guide me',lang:'English'})
 assert.ok(sent.messages[0].content.includes('VyaparMitra '+agent))
 assert.match(data.chat.at(-1)[1],/Advice/)
 assert.ok(!('wx' in data))
}
answer='CMD: Sale 120'
const before=await post('read')
const blocked=await post('ask',{agent:'inventory',q:'please log 120'})
assert.ok(!blocked.pending)
const proposed=await post('ask',{agent:'sales',q:'please log 120'})
assert.ok(proposed.pending)
assert.deepEqual(proposed.sales,before.sales)
await post('cancel',{id:proposed.pending.id,agent:'sales'})
globalThis.fetch=async()=>Response.json({},{status:403})
await post('connectIBM',params,422)
assert.ok((await post('read')).connected)
assert.equal((await post('disconnectIBM')).connected,false)
globalThis.fetch=orig
console.log('Shop IBM connection, encryption, six roles, preview and disconnect passed')
