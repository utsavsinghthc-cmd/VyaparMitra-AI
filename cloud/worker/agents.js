const roles=['overview','saathi','inventory','sales','udhaar','profile']
const allowed={
 overview:['goal','summary','restock','turnover','dues'],
 inventory:['price','restock','stock','adjust','remove'],
 sales:['undoSale','turnover','sale','sell'],
 udhaar:['dues','credit','paid'],
 profile:['shop','rename']
}
allowed.saathi=[...new Set(Object.values(allowed).flat())]
const match=(a,b)=>a.trim().toLowerCase()===b.trim().toLowerCase()
const digits=s=>s.replace(/[०-९]/g,n=>'०१२३४५६७८९'.indexOf(n)).replace(/(\d),(?=\d)/g,'$1').replace(/[₹?।]/g,' ').replace(/\s+/g,' ').trim()
const currency=n=>'₹'+(n/100).toLocaleString('en-IN',{maximumFractionDigits:2})
const total=arr=>arr.reduce((a,x)=>a+x.amount,0)
function parse(q,agent){
 const t=digits(q)
 let m
 if(m=t.match(/^(?:set target|daily target|target|लक्ष्य|आज का लक्ष्य|aaj ka target) (\d+(?:\.\d{1,2})?)(?: rakho| रखो)?$/i))return ['goal','',+m[1]]
 if(/^(?:undo last sale|cancel last sale|last sale hatao|पिछली बिक्री रद्द करो)$/i.test(t))return ['undoSale']
 if(m=t.match(/^(?:price|rate|दाम|कीमत) (.+?) (\d+(?:\.\d{1,2})?)$/i))return ['price',m[1],+m[2]]
 if(m=t.match(/^(.+?) (?:ka udhaa?r|ka balance|का उधार|का बकाया)(?: kitna hai| कितना है)?$/i))return ['dues',m[1]]
 if(m=t.match(/^(?:balance|dues|बकाया) (.+)$/i))return ['dues',m[1]]
 if(m=t.match(/^(?:stock of|stock|स्टॉक) (.+)$/i))return ['stock',m[1]]
 if(m=t.match(/^(?:rename shop(?: to)?|shop name|dukaan ka naam|दुकान का नाम) (.+?)(?: rakho| रखो)?$/i))return ['rename',m[1]]
 if(m=t.match(/^(?:sell|sold|बेचो|बेचे) (\d+) (.+)$/i))return ['sell',m[2],+m[1]]
 if(m=t.match(/^(\d+) (.+?) (?:beche|becha|bika|बेचा|बेचे|बिके)$/i))return ['sell',m[2],+m[1]]
 if(m=t.match(/^(?:sale|sales|बिक्री|सेल)(?: add)? (\d+(?:\.\d{1,2})?)(?: (.+))?$/i))return ['sale',m[2]||'Sale',+m[1]]
 if(m=t.match(/^(?:aaj |आज )?(\d+(?:\.\d{1,2})?)(?: rupaye| रुपये| रुपए)? (?:ki |की )?(?:sale|बिक्री)(?: hui| हुई)?$/i))return ['sale','Sale',+m[1]]
 if(m=t.match(/^(credit|udhaar|उधार|paid|repay|जमा|भुगतान) (.+?) (\d+(?:\.\d{1,2})?)$/i))return [/credit|udhaar|उधार/i.test(m[1])?'credit':'paid',m[2],+m[3]]
 if(m=t.match(/^(.+?) (?:ko |ka |ke naam |को |का |के नाम |ne |ने )?(\d+(?:\.\d{1,2})?)(?: rupaye| rupees| रुपये| रुपए)? (udhar|udhaar|उधार|paid|wapas|वापस|जमा|दिए|diye)(?: likho| likh do| kar do| दिया| दिए| diye| लिखो| लिख दो)?$/i))return [/^ud|उधार/i.test(m[3])?'credit':'paid',m[1],+m[2]]
 if(m=t.match(/^(?:new|नया|naya|add item) (.+?) (\d+) (?:at |@ |price |दर |पर )?(\d+(?:\.\d{1,2})?)$/i))return ['new',m[1],+m[2],+m[3]]
 if(m=t.match(/^(?:delete|remove|हटाओ) (.+)$/i))return ['remove',m[1]]
 if(m=t.match(/^(add|reduce|set|जोड़ो|घटाओ|रखो) (\d+) (.+)$/i))return [/reduce|घटाओ/i.test(m[1])?'minus':/set|रखो/i.test(m[1])?'set':'plus',m[3],+m[2]]
 if(m=t.match(/^(\d+) (.+?)(?: (?:stock|inventory|स्टॉक)(?: mein| me| में)?)? (add karo|badhao|ghatao|kam karo|जोड़ो|बढ़ाओ|घटाओ)$/i))return [/ghatao|kam|घटाओ/i.test(m[3])?'minus':'plus',m[2],+m[1]]
 if(/\d/.test(t))return null
 if(/low stock|restock|kam stock|कम स्टॉक|स्टॉक कम/i.test(t))return ['restock']
 if(/^(stock|inventory|स्टॉक|माल)$|kitna stock|कितना स्टॉक/i.test(t))return ['stock']
 if(/udhaa?r|dues|बाकी|उधार|pending/i.test(t))return ['dues']
 if(/sale|revenue|profit|बिक्री|कमाई|मुनाफा/i.test(t))return ['turnover']
 if(/summary|report|overview|हिसाब|सारांश|रिपोर्ट|haal/i.test(t))return ['summary']
 if(/profile|shop name|प्रोफाइल/i.test(t))return ['shop']
}
async function handleAgent(d,b,env){
 const agent=b.agent??'saathi'
 if(!roles.includes(agent))throw Error('invalid')
 const q=clean(b.q,800),lang=b.lang||d.lang
 const tr=(en,hi,hg)=>lang==='Hindi'?hi:lang==='English'?en:hg
 const reply=(text,plan=null)=>({text,plan})
 let command=parse(q,agent)
 const wx=env.wx||(env.WATSONX_API_KEY&&env.WATSONX_PROJECT_ID?{key:env.WATSONX_API_KEY,project:env.WATSONX_PROJECT_ID,region:'au-syd'}:null)
 if(command&&!allowed[agent].includes(['new','plus','minus','set'].includes(command[0])?'adjust':command[0]))return reply(tr('Use AI Saathi','AI साथी चुनें','AI Saathi chuno'))
 if(wx&&(!command||(['summary','turnover','dues','stock','restock','shop'].includes(command[0])&&/why|how|tips|suggest|plan|improve|kaise|kyu|कैसे|क्यों|सलाह/i.test(q)))){
   try{
    const answer=await infer(wx,instruction(d,agent,['Hindi','English','Hinglish'].includes(lang)?lang:'Hinglish'),q)
    if(!/^CMD:/i.test(answer))return reply(answer+'\n· IBM watsonx · Meta Llama')
    const proposed=parse(answer.slice(4).trim(),agent)
    if(!proposed||['remove','undoSale'].includes(proposed[0])||proposed.slice(2).some(x=>typeof x==='number'&&!(digits(q).match(/\d+(?:\.\d+)?/g)||[]).some(v=>+v===x)))return reply('Check the values and use a command example.')
    command=proposed
   }catch(e){return reply((e.message.startsWith('IBM ')?e.message:'IBM unavailable')+' · '+await ask(env,q,lang,agent))}
 }
 if(!command){
  if(/\d/.test(digits(q))&&agent!=='saathi')return reply(tr('Use an example below to specify the change.','बदलाव के लिए नीचे का उदाहरण इस्तेमाल करें।','Neeche diye example ki tarah command likho.'))
  return reply(await ask(env,q,lang,agent))
 }
 const [op,n,x,rate]=command
 const scope=['new','plus','minus','set'].includes(op)?'adjust':op
 if(!allowed[agent].includes(scope))return reply(tr('Ask AI Saathi or open the matching section.','AI साथी या संबंधित अनुभाग खोलें।','AI Saathi ya sahi section mein poochho.'))
 const today=d.sales.filter(s=>s.date===day())
 const month=d.sales.filter(s=>s.date.startsWith(day().slice(0,7)))
 const low=d.stock.filter(p=>p.qty<=5)
 const due=tr('Pending','बकाया','Baaki')+' · '+currency(total(d.credit))
 const daily=tr('Today','आज','Aaj')+' · '+currency(total(today))
 const alert=tr('Low stock','कम स्टॉक','Kam stock')+' · '+low.length
 switch(op){
 case 'summary':return reply([daily,due,alert,...(d.goal?[tr('Daily target','दैनिक लक्ष्य','Target')+' · '+currency(d.goal)]:[])].join('\n'))
 case 'turnover':{
 const costed=month.filter(x=>x.cost!=null)
 return reply([daily,tr('Month','इस महीने','Is mahine')+' · '+currency(total(month)),tr('Gross profit on costed sales','ज्ञात लागत वाली बिक्री पर लाभ','Known cost wali sales ka profit')+' · '+(costed.length?currency(costed.reduce((a,s)=>a+s.amount-s.cost,0)):'—')].join('\n'))}
 case 'dues':{
 const list=new Map()
 d.credit.forEach(c=>list.set(c.name,(list.get(c.name)||0)+c.amount))
 if(n){
 const row=[...list].find(([k])=>match(k,n))
 return reply(row?row[0]+' · '+currency(row[1]):tr('Customer not found','ग्राहक नहीं मिला','Customer nahi mila'))
 }
 return reply([due,...[...list].filter(x=>x[1]>0).slice(0,15).map(([k,v])=>k+' · '+currency(v))].join('\n'))}
 case 'restock':case 'stock':
 if(n){
 const item=d.stock.find(x=>match(x.name,n))
 return reply(item?item.name+' × '+item.qty+' · '+currency(item.price):tr('Item not found','सामान नहीं मिला','Item nahi mila'))
 }
 return reply([op==='stock'?tr('Products','उत्पाद','Items')+' · '+d.stock.length:alert,...(op==='stock'?d.stock:low).slice(0,15).map(p=>p.name+' × '+p.qty+' · '+currency(p.price))].join('\n'))
 case 'shop':return reply(d.shop+' · '+d.name+' · '+d.lang)
 }
 const p=n&&d.stock.find(p=>match(p.name,n))
 const name=n&&(d.credit.find(c=>match(c.name,n))?.name||n)
 const amount=Math.round(x*100)
 let plan,preview
 if(op==='goal'){plan={action:'goal',amount};preview=tr('Daily target','दैनिक लक्ष्य','Roz ka target')+' · '+currency(amount)}
 else if(op==='undoSale'){
 const sale=d.sales[0]
 if(!sale?.receipt)return reply(tr('No recent reversible sale','अभी कोई बिक्री रद्द नहीं की जा सकती','Koi recent sale reverse nahi kar sakte'))
 plan={action:'undoSale',receipt:sale.receipt}
 preview=tr('Reverse last sale','पिछली बिक्री रद्द करें','Last sale hatao')+' · '+sale.date+' · '+sale.name+' × '+sale.qty+' · '+currency(sale.amount)
 }else if(op==='price'&&p){
 plan={action:'stock',id:p.id,name:p.name,qty:p.qty,amount,cost:p.cost}
 preview=p.name+' · '+currency(p.price)+' → '+currency(amount)
 }else if(['credit','paid','sale'].includes(op)){
 plan={action:op,name:op==='sale'?n:name,amount}
 preview=({credit:tr('Credit','उधार','Udhaar'),paid:tr('Repayment','जमा','Wapas'),sale:tr('Sale','बिक्री','Sale')})[op]+' · '+plan.name+' · '+currency(amount)
 }else if(op==='rename'){
 plan={action:'profile',name:d.name,shop:n,lang:d.lang};preview=d.shop+' → '+n
 }else if(op==='new'){
 plan={action:'stock',name:n,qty:x,amount:Math.round(rate*100)};preview=n+' × '+x+' @ '+currency(plan.amount)
 }else if(!p)return reply(tr('Item not found. Try','सामान नहीं मिला। लिखें','Item nahi mila. Try')+' “New Tea 10 25”')
 else if(op==='sell'){plan={action:'sale',id:p.id,qty:x};preview=tr('Sell','बेचें','Sale')+' · '+p.name+' × '+x+' · '+currency(p.price*x)}
 else if(op==='remove'){plan={action:'remove',id:p.id};preview=tr('Delete','हटाएँ','Hatao')+' · '+p.name+' × '+p.qty}
 else{const qty=op==='set'?x:p.qty+(op==='plus'?x:-x);plan={action:'stock',id:p.id,name:p.name,qty,cost:p.cost,amount:p.price};preview=p.name+' · '+p.qty+' → '+qty}
 try{const err=change(structuredClone(d),plan);if(err)return reply(err)}catch{return reply(tr('Check quantity or price','मात्रा या मूल्य जाँचें','Quantity ya price check karo'))}
 return reply(preview,plan)
}

const regions=['au-syd','us-south','eu-de','eu-gb','jp-tok','ca-tor']
const llama='meta-llama/llama-3-3-70b-instruct'
const bytes=s=>Uint8Array.from(atob(s),x=>x.charCodeAt(0))
async function vault(env,email,value,open=false){
 const key=await crypto.subtle.importKey('raw',bytes(env.VM_WX_VAULT),'AES-GCM',false,['encrypt','decrypt'])
 const iv=open?bytes(value.iv):crypto.getRandomValues(new Uint8Array(12))
 const alg={name:'AES-GCM',iv,additionalData:encode(email)}
 if(open)return JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt(alg,key,bytes(value.box))))
 const box=await crypto.subtle.encrypt(alg,key,encode(JSON.stringify(value)))
 return {iv:btoa(String.fromCharCode(...iv)),box:btoa(String.fromCharCode(...new Uint8Array(box)))}
}
async function infer(wx,system,q){
 const region=wx.region
 if(!regions.includes(region))throw Error('Check IBM region')
 const post=(url,data,ms)=>fetch(url,{...data,method:'POST',redirect:'error',signal:AbortSignal.timeout(ms)})
 const iam=await post('https://iam.cloud.ibm.com/identity/token',{body:new URLSearchParams({grant_type:'urn:ibm:params:oauth:grant-type:apikey',apikey:wx.key})},6500)
 if(!iam.ok)throw Error('IBM sign-in failed. Check API key.')
 const token=(await iam.json()).access_token
 if(!token)throw Error('IBM sign-in failed')
 const r=await post('https://'+region+'.ml.cloud.ibm.com/ml/v1/text/chat?version=2024-10-08',{
 headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},
 body:JSON.stringify({model_id:llama,project_id:wx.project,messages:[{role:'system',content:system},{role:'user',content:q}],max_tokens:420,temperature:0.1})
 },18000)
 if(!r.ok)throw Error(r.status===429?'IBM quota or rate limit reached':'IBM '+r.status+' · Check project, region, runtime and Llama 3.3 access.')
 const text=(await r.json()).choices?.[0]?.message?.content?.trim()
 if(!text)throw Error('IBM returned no reply')
 return text.slice(0,3500)
}
const expertise={
 overview:'Daily targets, trends and business priorities. Target 5000',
 inventory:'Stock planning and pricing. New Tea 10 25 | Add 5 Tea | Reduce 3 Tea | Price Tea 30',
 sales:'Sales performance. Sell 2 Tea | Sale 500',
 udhaar:'Customer credit and collections. Credit Rahul 500 | Paid Rahul 200',
 profile:'Shop identity and settings. Rename shop to My Store'
}
function instruction(d,agent,lang){
 const context={}
 if(['saathi','overview','sales'].includes(agent))Object.assign(context,{salesTodayINR:total(d.sales.filter(s=>s.date===day()))/100,targetINR:(d.goal||0)/100})
 if(['saathi','overview','inventory'].includes(agent))Object.assign(context,{items:d.stock.length,lowStockCount:d.stock.filter(s=>s.qty<=5).length})
 if(['saathi','overview','udhaar'].includes(agent))context.outstandingINR=total(d.credit)/100
 return 'You are VyaparMitra '+agent+'. Answer briefly in '+lang+'. Stay within your role. Scope and examples: '+(expertise[agent]||Object.values(expertise).join('; '))+
 '. Verified shop totals: '+JSON.stringify(context)+'. Do not invent records or claim a change was saved. Only for explicit edits with all values given, return one line CMD: followed by a matching English command using their exact values. Otherwise advise or ask for clarification. Never request secrets.'
}
