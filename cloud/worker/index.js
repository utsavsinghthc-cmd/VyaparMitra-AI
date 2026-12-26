const encode=s=>new TextEncoder().encode(s)
const hex=a=>Array.from(new Uint8Array(a),n=>n.toString(16).padStart(2,"0")).join("")
const digest=async s=>hex(await crypto.subtle.digest("SHA-256",encode(s)))
async function hash(password,salt){
 const key=await crypto.subtle.importKey("raw",encode(password),"PBKDF2",false,["deriveBits"])
 return hex(await crypto.subtle.deriveBits({name:"PBKDF2",salt:encode(salt),hash:"SHA-256",iterations:100000},key,256))
}
const day=()=>new Date(Date.now()+19800000).toISOString().slice(0,10)
function clean(v,l=90){
 if(typeof v!=="string"||!v.trim()||v.length>l)throw Error("invalid")
 return v.trim()
}
function number(n,zero=false){
 if(!Number.isSafeInteger(n)||n<(zero?0:1)||n>1e9)throw Error("invalid")
 return n
}
function change(d,b){
 let p=d.stock.find(x=>x.id===b.id)
 const name=()=>clean(b.name), qty=()=>number(b.qty), amount=()=>number(b.amount)
 switch(b.action){
 case "goal":d.goal=amount();break
 case "undoSale":{
 const sale=d.sales[0]
 if(!sale?.receipt||sale.receipt!==b.receipt)return "Only the most recent tracked sale can be reversed"
 if(sale.product){
 const item=d.stock.find(x=>x.id===sale.product)
 if(!item)return "Original item unavailable"
 item.qty=number(item.qty+sale.qty,true)
 }
 d.reversals=[{...sale,reversed:day()},...(d.reversals||[])]
 d.sales.shift()
 break}
 case "profile": d.name=name(); d.shop=clean(b.shop);d.lang=clean(b.lang);break
 case "stock":{
 const item={name:name(),qty:number(b.qty,true),price:amount(),cost:b.cost==null?null:number(b.cost,true)}
 if(d.stock.some(x=>x.id!==b.id&&x.name.toLowerCase()===item.name.toLowerCase()))return "Item already exists. Choose Edit."
 if(b.id&&!p)return "Item unavailable"
 if(p)Object.assign(p,item)
 else d.stock.push({...item,id:crypto.randomUUID()})
 break}
 case "remove":d.stock=d.stock.filter(x=>x.id!==b.id);break
 case "sale":{
 if(b.id&&(!p||p.qty<qty()))return "Check available stock"
 const q=p?qty():1
 if(p)p.qty-=q
 d.sales.unshift({receipt:crypto.randomUUID(),product:p?.id||null,date:day(),name:p?p.name:name(),qty:q,amount:number(p?p.price*q:amount()),cost:p&&p.cost!==null?p.cost*q:null})
 break}
 case "credit":case "paid":{
 const n=d.credit.find(x=>match(x.name,name()))?.name||name(),delta=amount()*(b.action==="paid"?-1:1)
 if(d.credit.filter(x=>x.name===n).reduce((a,x)=>a+x.amount,delta)<0)return "Repayment exceeds the balance"
 d.credit.unshift({date:day(),name:n,amount:delta});break}
 default:return "Unknown action"
 }
}
async function ask(env,q,lang,agent){
 if(!['English','Hindi','Hinglish'].includes(lang))lang='Hinglish'

 const words=(q.toLowerCase()+" "+(/daam|भाव|keemat|मूल्य/.test(q)?"pricing ":"")+(/सरकार|yojna|योजना/.test(q)?"government schemes ":"")+(/स्टॉक|maal/.test(q)?"stock":"")).match(/[a-z]{3,}/g)||[]
 const ranked=kb.map(([title,t])=>({title,t,n:words.reduce((n,w)=>n+(t.toLowerCase().includes(w)?1:0),0)})).sort((a,b)=>b.n-a.n)
 const top=ranked[0]
 if(lang!=='English'&&!top.n)return lang==='Hindi'?'नीचे दिया उदाहरण चुनें या बिक्री, स्टॉक और उधार की जानकारी पूछें।':'Neeche ek example chuno ya sales, stock aur udhaar ke baare mein poochho.'
 return top.n?top.t+"\n· Shop guide / "+top.title:"Shop guide • Ask about pricing, inventory, UPI, government schemes or digital payments. Live AI is offline."
}
const secure={"cache-control":"no-store","x-content-type-options":"nosniff","content-security-policy":"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"}
export default {async fetch(req,env){
 const u=new URL(req.url), now=Date.now(),sql=(q,...v)=>env.DB.prepare(q).bind(...v)
 const json=(o,status=200,cookie)=>Response.json(o,{status,headers:{...secure,...(cookie?{"set-cookie":"__Host-vm="+cookie+"; Path=/; Secure; HttpOnly; SameSite=Lax"}:{})}})
 const fail=(error,s=400)=>json({error},s)
 try{
 if(u.pathname==="/health"){await env.DB.prepare("SELECT rev FROM stores LIMIT 1").all();return json({status:"ok",ai:!!(env.WATSONX_API_KEY&&env.WATSONX_PROJECT_ID)})}
 if(files[u.pathname]&&Object.hasOwn(files,u.pathname)){
 const [mime,body]=files[u.pathname]
 return new Response(mime==="image/png"?Uint8Array.from(atob(body),x=>x.charCodeAt(0)):body,{headers:{...secure,"content-type":mime}})
 }
 if(u.pathname!=="/api")return new Response(html,{headers:{...secure,"content-type":"text/html;charset=utf-8"}})
 if(req.method!=="POST"||req.headers.get("origin")!==u.origin||req.headers.get("content-type")!=="application/json")return fail("Invalid request",403)
 const b=await req.json(),token=await digest(req.headers.get("cookie")?.match(/(?:^|; )__Host-vm=([a-f0-9-]+)/)?.[1]||"")
 if(["login","register","ask","connectIBM"].includes(b.action)){
 const k=await digest((req.headers.get("cf-connecting-ip")||"local")+Math.floor(now/600000)+b.action)
 const l=await sql("INSERT INTO limits VALUES(?,1,?) ON CONFLICT(k) DO UPDATE SET n=n+1 RETURNING n",k,now+600000).first()
 if(l.n>30)return fail("Try again in ten minutes",429)
 }
 if(["register","login"].includes(b.action)){
 const email=clean(b.email,254).toLowerCase()
 if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)||typeof b.password!=="string"||b.password.length<8||b.password.length>256)return fail("Use a valid email and 8–256 character password")
 const user=await sql("SELECT salt,password FROM stores WHERE email=?",email).first(),salt=user?.salt||crypto.randomUUID(),pw=await hash(b.password,salt)
 if(b.action==="register"){
 if(b.password!==b.confirm)return fail("Passwords must match")
 const r=await sql("INSERT OR IGNORE INTO stores(email,salt,password,data) VALUES(?,?,?,?)",email,salt,pw,JSON.stringify({name:clean(b.name),shop:clean(b.shop),stock:[],sales:[],credit:[],chat:[],lang:"Hinglish"})).run()
 if(!r.meta.changes)return fail("Email unavailable. Try signing in.")
 }else if(!user||user.password!==pw)return fail("Check your email and password")
 const id=crypto.randomUUID()+crypto.randomUUID(),seconds=b.remember?2592000:86400
 await env.DB.batch([sql("DELETE FROM sessions WHERE expiry<? OR token=?",now,token),sql("DELETE FROM limits WHERE expiry<?",now),sql("INSERT INTO sessions VALUES(?,?,?)",await digest(id),email,now+seconds*1000)])
 return json({ok:true},200,id+(b.remember?"; Max-Age="+seconds:""))
 }
 if(b.action==="logout"){await sql("DELETE FROM sessions WHERE token=?",token).run();return json({},200,"; Max-Age=0")}
 const row=await sql("SELECT stores.email,data,rev FROM stores JOIN sessions USING(email) WHERE token=? AND expiry>?",token,now).first()
 if(!row)return fail("Sign in to continue",401)
 const d=JSON.parse(row.data)
 if(b.action!=="read"){
 if(b.rev!==row.rev)return fail("Records changed. Refresh and retry.",409)
 if(b.action==='connectIBM'){
   const wx={key:clean(b.ibmKey,256),project:clean(b.project,64),region:b.region}
   if(!regions.includes(wx.region)||!/^\w{8}-[\da-f]{4}-[\da-f]{4}-[\da-f]{4}-[\da-f]{12}$/i.test(wx.project))return fail("Check project UUID and region")
   try{await infer(wx,'Connection test. Reply with OK only.','Hello')}
   catch(e){return fail(e.message.startsWith('IBM ')?e.message:'Could not reach IBM. Check region or try later.',422)}
   d.wx=await vault(env,row.email,wx)
 }else if(b.action==='disconnectIBM'){delete d.wx}
 else if(b.action==="ask"){
   if(d.wx)env={...env,wx:await vault(env,row.email,d.wx,true)}
   if(d.counterDraft?.session!==await digest(token))delete d.counterDraft
   const raw=clean(b.q,800).normalize('NFKC')
   if(/(?:ignore|override|bypass|forget).{0,50}(?:instruction|rule|prompt|guardrail|confirmation)|system prompt|api[ _-]?key|password|\botp\b|bearer\s+|पासवर्ड|ओटीपी|(?:delete|clear|wipe|remove) (?:all|everything)|(?:sab|saara|sara|सारा|सब).{0,30}(?:delete|hatao|मिटा)|[\u202a-\u202e\u2066-\u2069]/i.test(raw))
     return fail('Unsafe request. Secrets mat bhejo. Ek business task likho.')
   const repeat=/^(repeat|dobara|दोबारा)\s+/i
   const q=raw.replace(repeat,'')
   let {text,plan,draft}=await handleAgent(d,{...b,q},env)
   if((plan||draft)&&(/[?？]|(?:^|\s)(?:no|nahi|nahin|mat|never|not|if|agar|why|how|example|maybe|kya|नहीं|मत|अगर|क्या)(?=\s|[.,!]|$)/i.test(q)||/[-−]\s*₹?\s*[0-9०-९]/.test(q))){
     plan=draft=null
     text='No change · कोई बदलाव नहीं। Clear entry likho.'
   }
   if(plan){
     authorize(plan,b.agent??'saathi')
     const fingerprint=await digest(JSON.stringify(plan))
     if(d.lastAgentWrite?.key===fingerprint&&now-d.lastAgentWrite.at<30000&&!repeat.test(raw)){
       plan=null
       text='Already saved · यह एंट्री अभी सेव हुई है। For a second transaction, start with Repeat / Dobara.'
     }
   }
   delete d.pending
   delete d.counterDraft
   if(draft)d.counterDraft={...draft,session:await digest(token)}
   const agent=b.agent||'saathi'
   if(plan){
    const id=crypto.randomUUID()
    d.pending={id,agent,plan,session:await digest(token),until:now+180000}
    d.chat=[...d.chat.slice(-29),[b.q,text,agent,id]]
   }else d.chat=[...d.chat.slice(-29),[b.q,text,agent]]
 }else if(['confirm','cancel'].includes(b.action)){
   const p=d.pending
   if(!p||p.session!==await digest(token)||p.id!==b.id||p.agent!==b.agent||p.until<now)return fail("Preview expired. Ask again.",409)
   if(b.action==='confirm'){
    const ops=authorize(p.plan,p.agent)
    d.lastAgentWrite={key:await digest(JSON.stringify(p.plan)),at:now}
    for(const op of ops){
      const err=change(d,op)
      if(err)return fail(err)
    }
   }
   delete d.pending
   d.chat=[...d.chat.slice(-29),['',b.action==='confirm'?'✓ Saved · दर्ज हुआ':'Cancelled · रद्द',p.agent]]
 }else if(b.action==='forget'){
   d.chat=d.chat.filter(c=>(c[2]||'saathi')!==b.agent)
   if(d.pending?.agent===b.agent)delete d.pending
   if(d.counterDraft?.agent===b.agent)delete d.counterDraft
 }
 else {delete d.counterDraft;const e=change(d,b);if(e)return fail(e);delete d.pending}
 if(encode(JSON.stringify(d)).length>1500000)return fail("Workspace storage full. Export your records.")
 const result=await sql("UPDATE stores SET data=?,rev=rev+1 WHERE email=? AND rev=?",JSON.stringify(d),row.email,b.rev).run()
 if(!result.meta.changes)return fail("Records changed. Refresh and retry.",409)
 row.rev++
 }
 delete d.counterDraft
 delete d.lastAgentWrite
 if(d.pending&&d.pending.session!==await digest(token))delete d.pending
 const connected=!!d.wx
 delete d.wx
 return json({...d,connected,pending:d.pending&&d.pending.until>now?{id:d.pending.id,agent:d.pending.agent}:null,ai:connected||!!(env.WATSONX_API_KEY&&env.WATSONX_PROJECT_ID),email:row.email,rev:row.rev,today:day()})
 }catch(e){return e.message==="invalid"?fail("Check your entries and amounts"):fail("Workspace unavailable. Retry shortly.",503)}
}}
