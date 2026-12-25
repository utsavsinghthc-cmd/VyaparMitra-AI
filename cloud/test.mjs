import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import worker from './dist/server/index.js'
const db=new DatabaseSync(':memory:')
db.exec(readFileSync('drizzle/0000_store.sql','utf8'))
const DB={prepare:q=>({bind:(...v)=>({first:()=>db.prepare(q).get(...v),run:()=>({meta:db.prepare(q).run(...v)})}),all:()=>db.prepare(q).all()}),batch:arr=>arr.map(s=>s.run())}
let cookie='',rev
async function post(action,b={},status=200){
 const r=await worker.fetch(new Request('https://vm.test/api',{method:'POST',headers:{cookie,origin:'https://vm.test','content-type':'application/json'},body:JSON.stringify({action,rev,...b})}),{DB})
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
