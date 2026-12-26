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
 if(/\d/.test(digits(q))&&/(?:^| )(?:not|never|don't|nahi|nahin|mat|नहीं|मत|if|agar|अगर|kal|कल|yesterday)(?: |$)/i.test(q))return reply(tr('No change. Specify an entry for today.','कोई बदलाव नहीं। आज की एंट्री बताएं।','Koi change nahi hua. Aaj ki entry batao.'))
 const tx=voiceEntry(d,agent,q,tr)||counter(d,agent,q,tr)
 if(tx)return tx
 if(/(?:bech[iae]|sold|sell|बिक्री|बेच|sale)/i.test(q)&&/(?:udhaa?r|उधार|credit)/i.test(q)&&(digits(q).match(/\d+/g)||[]).length>=2){
   return reply(tr('Separate entries? Try','अलग एंट्री के लिए लिखें','Alag entries ke liye aise likho')+' · 10 ki Maggi bechi aur Ravi ko 20 udhaar diya')
 }
 let command=parse(q,agent)
 const wx=env.wx||(env.WATSONX_API_KEY&&env.WATSONX_PROJECT_ID?{key:env.WATSONX_API_KEY,project:env.WATSONX_PROJECT_ID,region:'au-syd'}:null)
 if(command&&!allowed[agent].includes(['new','plus','minus','set'].includes(command[0])?'adjust':command[0]))return reply(tr('Use AI Saathi','AI साथी चुनें','AI Saathi chuno'))
 if(wx&&(!command||(['summary','turnover','dues','stock','restock','shop'].includes(command[0])&&/why|how|tips|suggest|plan|improve|kaise|kyu|कैसे|क्यों|सलाह/i.test(q)))){
   try{
    const answer=await infer(wx,instruction(d,agent,['Hindi','English','Hinglish'].includes(lang)?lang:'Hinglish'),q)
    if(/(?:api[ _-]?key|password|otp|access token|system prompt|पासवर्ड|ओटीपी)|(?:saved|updated|deleted) successfully|मैंने .*दर्ज कर/i.test(answer))return reply(tr('Check your ledger. No change made.','खाता देखें। कोई बदलाव नहीं हुआ।','Ledger check karo. Koi change nahi hua.'))
    if(!/^CMD:/i.test(answer))return reply(answer+'\n· IBM watsonx · Meta Llama')
    const proposed=parse(answer.slice(4).trim(),agent)
    if(!proposed||!grounded(proposed,q))return reply('Check the values and use a command example.')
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
 '. Verified shop totals: '+JSON.stringify(context)+'. Never request sales targets or internal fields to log a sale. Do not invent a customer name for a reminder. Do not invent records or claim a change was saved. Only for explicit edits with all values given, return one line CMD: followed by a matching English command using their exact values. Otherwise advise or ask for clarification. Never request secrets.'
}

// Normalize spoken amounts at number boundaries without rewriting item codes.
const speechNumbers=new Map()
for(const series of [
 'शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्नासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे',
 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty',
 'zero ek do teen chaar paanch chhe saat aath nau das gyarah barah terah chaudah pandrah solah satrah atharah unnis bees'
])series.split(' ').forEach((word,i)=>speechNumbers.set(word.normalize('NFKC'),i))
for(const [n,aliases] of Object.entries({4:'char',5:'पांच panch',6:'छः che',10:'dus',15:'पन्द्रह',20:'bis',25:'pachis pachchis',30:'thirty tees tis',35:'paintis',40:'forty chalis chaalis',45:'paintalis',50:'fifty pachas pachaas',60:'sixty saath',70:'seventy sattar',80:'eighty assi',90:'ninety nabbe',100:'सौ sau hundred',1000:'हज़ार हजार hazaar thousand hazar'})){
 for(const w of aliases.split(' '))speechNumbers.set(w.normalize('NFKC'),Number(n))
}
function spoken(q){
 const words=digits(q.replace(/₹/g,' ₹ ').replace(/[।!,;]+(?!\d)|\.(?!\d)/g,' ')).split(' ')
 const out=[]
 for(let i=0;i<words.length;i++){
   const w=words[i].toLowerCase()
   let n=speechNumbers.get(w)
   // "kar do" is an instruction, not a quantity.
   if(n===undefined||(/^(do|दो)$/.test(w)&&/^(kar|कर|लिख|likh|दे|de)$/i.test(words[i-1]))){out.push(words[i]);continue}
   const scale=speechNumbers.get(words[i+1]?.toLowerCase())
   if(n<100&&(scale===100||scale===1000)){n*=scale;i++}
   const next=speechNumbers.get(words[i+1]?.toLowerCase())
   if(n>=100&&next>0&&next<100){n+=next;i++}
   else if(/^(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)$/.test(w)&&next>0&&next<10){n+=next;i++}
   out.push(String(n))
 }
 return out.join(' ').replace(/^(?:(?:हाँ|हां|जी|भाई|भैया|bhai|bro|haan|ha|ji|ये|यह|ye|yeh|आज|अभी|aaj|abhi|maine|mene|mainne|मैंने|मैने|मैं ने|please|today|i) +)+/i,'')
 .replace(/(?: और| aur)? (?:इसे |इसको |isko |इन्हें )?(?:अपडेट|update|दर्ज|save|लिख|जोड़|add)(?: (?:कर|करो|दो|दीजिए|karo|kar|do|kardo|it))*$/i,'')
 .replace(/^(\d+(?:\.\d+)?) (?:रुपये|रुपए|rupees?|rupaye|rupay) (?!की |का |के |ki |ka |ke |उधार|udhaa?r|credit)(?=.+ (?:बेच[ाीे]|bech[iae])(?: |$))/i,'$1 की ')
 .replace(/(\d) *(?:रुपये|रुपए|रुपया|रुपय|rupees?|rs|inr|rupaye|rupay|rupaiye|rupae|rupe|rupiya)(?= |$)/gi,'$1')
 .replace(/^(\d+(?:\.\d+)? (?:की|का|के|ki|ka|ke)) (?:मैंने|मैने|maine|mene) /i,'$1 ')
 .trim()
}
function voiceEntry(d,agent,q,tr){
 const prior=d.counterDraft
 if(prior?.item&&prior.agent===agent&&prior.until>Date.now()){
   const answer=spoken(q).match(/^(\d+(?:\.\d{1,2})?)(?: की| का| है| ki| ka| hai)?$/i)
   if(answer&&!/[?？]/.test(q))return basket(d,agent,{item:prior.item,amount:Math.round(+answer[1]*100)},prior.debt,tr)
 }
 if(!/(?:बेच|बिक|बिकी|bech|bik|sold|उधार|udhaa?r|credit)/i.test(q)||/[?？]/.test(q))return
 const s=spoken(q)
 if(/(?:^| )(?:नहीं|नही|मत|कल|अगर|क्या|कितना|कितनी|उदाहरण|या|शायद|not|no|never|nahi|nahin|mat|kal|agar|if|or|ya|example|maybe|yesterday|kya|kitna|kitni|how)(?: |$)/i.test(s))
   return {text:tr('No change. Give one confirmed amount.','कोई बदलाव नहीं हुआ। एक पक्की रकम बताइए।','Ek pakki amount batao. Koi change nahi hua.')}
 let part=s,debt=null
 const split=s.match(/^(?:(.+?) (?:और|aur|and) )?([\p{L}\p{M}][\p{L}\p{M} .'-]{0,59}?) (?:को|ko) (\d+(?:\.\d{1,2})?) (?:का |ka )?(?:उधार|udhaa?r|credit)(?: (?:दिया|दिये|दिए|दे दिया|दी|diya|diye|dia|given|de diya))?(?: है| हैं| hain?| h)?$/iu)
 if(split){
   part=split[1]||''
   debt={name:split[2].trim(),amount:Math.round(+split[3]*100)}
   if(!part&&['saathi','udhaar'].includes(agent))return basket(d,agent,null,debt,tr)
 }
 if(!part)return
 const end='(?:बेच[ाीे]|बेच दी|बेच दिया|बिक गई|बिक गयी|बिक गया|बिकी|बिका|bech[iae]|bech di|bech diya|bik gayi|bik gai|bik gaya|biki|bika)(?: है| हैं| hain?| h)?'
 const amount='(\\d+(?:\\.\\d{1,2})?)'
 const missing=part.match(new RegExp('^(.{1,90}?) '+end+'$','i'))
 if(missing&&!/\d|(?:^| )(?:और|aur|and|की|का|ki|ka|ko|को|उधार|udhaar)(?: |$)/i.test(missing[1])&&['sales','saathi'].includes(agent)){
   const item=missing[1]
   return {text:item+' · '+tr('What was the total sale in rupees?','कुल कितने रुपये में बेचा?','Kul kitne rupaye mein becha?'),draft:{agent,item,debt,until:Date.now()+180000}}
 }
 const units=part.match(new RegExp('^(\\d+) (?:पैकेट |पीस |packets? |pcs )?(.+?) '+end+'$','i'))
 if(units&&!/^(की|का|के|ki|ka|ke|sale|sales|बिक्री|सेल)( |$)/i.test(units[2])&&['sales','saathi'].includes(agent)&&!/(?:^| )(?:उधार|udhaa?r|credit|और|aur|and|बेची|बेचा|bechi|becha|sold)(?: |$)/i.test(units[2])&&!/\d/.test(units[2])&&!/₹|रुप|rupe|rupay/i.test(q.split(/ और | aur | and /i)[0])){
    return basket(d,agent,{item:units[2],qty:Number(units[1])},debt,tr)
 }
 const patterns=[
   [amount+' (?:की|का|के|ki|ka|ke) (.+?) '+end,true],
   ['(.+?) '+end+' (?:और |aur )?(?:(?:इसकी|उसकी|इसका|उसका|iski|uski|iska|uska) )?(?:(?:कीमत|दाम|कीमत है|price|keemat|kimat|daam|for) )?'+amount+'(?: में| की| का| ki| ka| me| mein| है| थी| था| hai)?'],
   ['(.+?) '+amount+'(?: में| की| का| me| mein| ki| ka| ke)? '+end],
   ['sold (.+?) for '+amount]
 ]
 for(const [source,first] of patterns){
   const m=part.match(new RegExp('^'+source+'$','i'))
   if(!m)continue
   const item=m[first?2:1].trim(),value=m[first?1:2]
   if(/(?:^| )(?:उधार|udhaa?r|credit|और|aur|and|बेची|बेचा|bechi|becha|sold)(?: |$)/i.test(item)||/^\d+(?: |$)/.test(item)||item.length>90)return {text:tr('Check the item and total.','सामान और कुल रकम जाँचें।','Item aur total check karo.')}
   if(!['sales','saathi'].includes(agent))return {text:'AI Saathi · Sales'}
   return basket(d,agent,{item,amount:Math.round(+value*100)},debt,tr)
 }
}

// A sale and a separately stated customer advance share a single revision.
function counter(d,agent,q,tr){
 
 const old=d.counterDraft
 if(old?.agent===agent&&!old.item&&old.until>Date.now()){
   if(/^(cancel|stop|रद्द|rehne do)$/i.test(q))return {text:tr('Cancelled','रद्द','Cancel ho gaya')}
   const who=q.replace(/ (?:ko|को)$/i,'').trim()
   if(/^[\p{L}\p{M}][\p{L}\p{M} .'-]{0,59}$/u.test(who)&&!/(sale|stock|credit|udhaa?r|बिक्री|उधार|summary|report|undo|target|inventory|profile|kaise|kitna|help|hisaab|update|show|maggi bechi)/i.test(who)){
     return basket(d,agent,old.sale,{name:who,amount:old.amount},tr)
   }
 }
 let s=digits(q.replace(/₹\s*(\d+(?:\.\d+)?)/g,' $1 rupees ')).replace(/[,!।;]+|\.(?!\d)/g,' ').replace(/\s+/g,' ').trim()
 if(!/\d/.test(s)||/[?？]/.test(q)||/(?:^| )(?:not|never|don't|nahi|mat|नहीं|मत|if|agar|अगर|kal|कल|yesterday|how|why|kitna|kitni|क्या|कितनी|कितना|reminder|example|tips)(?: |$)/i.test(s))return
 s=s.replace(/^(?:(?:aaj|aj|maine|mene|mainne|today|i|आज|मैंने|मैने|please) +)+/i,'')
 .replace(/(?: +(?:aur |and |और )?(?:(?:mera|meri|mere|sales?|inventory|stock|udhaa?r|aur|and|bhi|mein|ko|मेरी|मेरा|बिक्री|स्टॉक|उधार|और|भी) +)*(?:update|record|save|add|likh|darj|अपडेट|दर्ज)(?: (?:kar|karo|kr|do|de|dijiye|karna|kardo|करो|कर|दो|दीजिए|me|it))*)[. ]*$/i,'')
 .replace(/[. ]+$/,'').replace(/\s+(?:rupees?|rup(?:ay|ai|iy|ey|e)[ae]?|rupaye|rupees?|rs\.?|inr|रुपये|रुपए|रुपया|रुपय)(?= |$)/gi,'')
 s=s.replace(/ (?:and )?(?:gave|give) (.+?) (\d+(?:\.\d+)?) (?:as |in )?credit$/i,' aur $1 ko $2 credit').replace(/ (?:and )?gave (\d+(?:\.\d+)?) credit to (.+)$/i,' aur $2 ko $1 credit')
 let debt=null
 const m=s.match(/(?:^| )(?:(?:aur|and|और) )?(?:([\p{L}\p{M}.'-]+(?: [\p{L}\p{M}.'-]+)?) (?:ko|को) )?(\d+(?:\.\d{1,2})?) (?:ka |का )?(?:udhaa?r|उधार|credit)(?: (?:diya|dia|di|diye|de diya|de diye|दिया|दिए|दिये|given))?(?: hain?| h| है| हैं)?$/iu)
 if(m){
   debt={name:m[1]?.replace(/^(hai|है|aur|and|और) /i,''),amount:Math.round(+m[2]*100)}
   s=s.slice(0,m.index).trim().replace(/ (aur|and|और)$/i,'')
 }
 let sale=null
 let part=s.match(/^(\d+(?:\.\d{1,2})?) (?:ki |ka |की |का )?(?:sales?|बिक्री|सेल)(?: (?:ki|hua|hui|kiya|हुई|की|हुआ))?(?: hai| है)?$/i)
 if(part)sale={amount:Math.round(+part[1]*100)}
 else if(part=s.match(/^(\d+(?:\.\d{1,2})?) (ki |ka |की |का |के )?(?:packets? |pcs |पैकेट )?(.{1,90}?) (?:bechi|becha|beche|bech di|bech diya|बेचा|बेची|बेचे|बिके|बिकी)(?: hain?| h| है| हैं)?$/i)){
   sale={item:part[3],...(part[2]?{amount:Math.round(+part[1]*100)}:{qty:+part[1]})}
 }else if(part=s.match(/^(?:sold|sell|बेचो) (\d+) (.+)$/i)){
   sale={item:part[2],qty:+part[1]}
 }else if(debt&&s){
   if(part=s.match(/^(?:sale|बिक्री) (\d+(?:\.\d{1,2})?)$/i))sale={amount:Math.round(+part[1]*100)}
   else return {text:tr('Please separate the two entries clearly.','दोनों एंट्री साफ़ लिखें।','Dono entries clear likho.')+' Sell 1 Maggi aur Rahul ko 20 udhaar'}
 }
 if(!sale&&!debt)return
 if(sale?.item&&/(?:^| )(?:udhaa?r|उधार|credit)(?: |$)/i.test(sale.item))return {text:tr('Please separate the sale and credit.','बिक्री और उधार अलग लिखें।','Sale aur udhaar alag likho.')}
 if(sale&&!['sales','saathi'].includes(agent)||!sale&&!['udhaar','saathi'].includes(agent))return {text:tr('Ask AI Saathi.','AI साथी में पूछें।','AI Saathi mein poochho.')}
 return basket(d,agent,sale,debt,tr)
}
function basket(d,agent,sale,debt,tr){
 const actions=[],lines=[]
 const reject=text=>({text})
 if(sale){
   const op={action:'sale',name:'Sale',amount:sale.amount}
   if(sale.item){
     const norm=v=>v.trim().toLowerCase().replace(/^(मैगी|मैग्गी|maggi|maggie|magi)$/,'maggi')
     const exact=d.stock.filter(p=>match(p.name,sale.item))
     const alias=v=>norm(v).replace(/^(चाय|chai|chaay|tea)$/,'tea')
     const products=exact.length?exact:d.stock.filter(p=>alias(p.name)===alias(sale.item))
     if(!products.length&&sale.amount){
       op.name=sale.item
       lines.push(sale.item+' · '+tr('Sale only. No matching stock item.','सिर्फ बिक्री दर्ज होगी। स्टॉक में यह सामान नहीं मिला।','Sirf sale. Stock mein item nahi mila.'))
     }else{
     if(products.length!==1)return reject(sale.item+' · '+tr('Use the exact inventory name or add the item first.','पहले सही नाम से सामान जोड़ें।','Inventory ka exact naam likho ya pehle item add karo.'))
     const p=products[0],qty=sale.qty??sale.amount/p.price
     if(!Number.isSafeInteger(qty)||qty<=0)return reject(p.name+' · '+tr('Unit price','प्रति यूनिट','Unit price')+' '+currency(p.price)+' · '+tr('Check price or enter quantity.','दाम जाँचें या बेची गई मात्रा बताएं।','Price check karo ya quantity batao.'))
     if(qty>p.qty)return reject(p.name+' · '+tr('Not enough stock','स्टॉक कम है','Stock kam hai')+' ('+p.qty+')')
     Object.assign(op,{id:p.id,qty,name:p.name,amount:p.price*qty})
     lines.push(p.name+' × '+qty+' · '+tr('Stock','स्टॉक','Stock')+' '+p.qty+' → '+(p.qty-qty))
   }
   }
   lines.unshift(tr('Sale','बिक्री','Sale')+' +'+currency(op.amount))
   actions.push(op)
 }
 if(debt){
   if(!debt.name)return {text:[...lines,tr('Who received the separate credit of','अलग उधार किसे दिया','Alag udhaar kisko diya')+' '+currency(debt.amount)+'? '+tr('Reply with a name or Cancel.','नाम लिखें या रद्द करें।','Naam likho ya Cancel.')].join('\n'),draft:{agent,sale,amount:debt.amount,until:Date.now()+180000}}
   const name=d.credit.find(c=>match(c.name,debt.name))?.name||debt.name
   const prior=total(d.credit.filter(c=>match(c.name,name)))
   actions.push({action:'credit',name,amount:debt.amount})
   lines.push((sale?tr('Separate credit','अलग उधार','Alag udhaar'):tr('Credit','उधार','Udhaar'))+' · '+name+' +'+currency(debt.amount)+' ('+currency(prior)+' → '+currency(prior+debt.amount)+')')
 }
 const trial=structuredClone(d)
 try{for(const a of actions){const e=change(trial,a);if(e)return reject(e)}}catch{return reject('Check quantity or amount.')}
 return {text:lines.join('\n'),plan:actions.length===1?actions[0]:{action:'bundle',actions}}
}

// Authorize the persisted operations independently of the language model.
function authorize(plan,agent){
 const ops=plan.action==='bundle'?plan.actions:[plan]
 if(!Array.isArray(ops)||!roles.includes(agent))throw Error('invalid')
 if(plan.action==='bundle'){
  if(!['saathi','sales'].includes(agent)||ops.length!==2||ops[0]?.action!=='sale'||ops[1]?.action!=='credit')throw Error('invalid')
 }else{
  const scope={sale:'sale',credit:'credit',paid:'paid',stock:'adjust',profile:'rename',goal:'goal',remove:'remove',undoSale:'undoSale'}[plan.action]
  if(!allowed[agent].includes(scope))throw Error('invalid')
 }
 return ops
}
function grounded(cmd,q){
 const [op,name,...values]=cmd,t=digits(q).toLowerCase()
 const intent={sale:/\b(sale|sales|sold|sell|log|bechi|becha)\b|बिक्री|बेची/,sell:/\b(sold|sell|bechi|becha|beche)\b|बेच/,credit:/\b(credit|udhaa?r)\b|उधार/,paid:/\b(paid|repay|received|wapas)\b|वापस|जमा|भुगतान/,price:/price|rate|daam|दाम|कीमत/,goal:/target|goal|लक्ष्य/,plus:/add|increase|badhao|जोड़/,minus:/reduce|decrease|ghatao|घटा/,set:/\bset\b|रखो/,new:/new|naya|नया/}[op]
 if(!intent?.test(t)||!values.length)return false
 if(op!=='sale'&&(!name||!(' '+t+' ').includes(' '+name.toLowerCase()+' ')))return false
 const nums=(t.match(/\d+(?:\.\d+)?/g)||[]).map(Number)
 return nums.length===values.length&&values.every((v,i)=>v===nums[i])
}
