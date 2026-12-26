import json,base64,pathlib
P=pathlib.Path
files={'/icon.png':['image/png',base64.b64encode(P('icon.png').read_bytes()).decode()],'/manifest.webmanifest':['application/manifest+json',json.dumps(dict(name='VyaparMitra AI',short_name='VyaparMitra',start_url='/dashboard',display='standalone',theme_color='#103e33',background_color='#103e33',icons=[dict(src='/icon.png',sizes='512x512',type='image/png')]))],'/sw.js':['application/javascript',"""self.addEventListener('fetch',e=>{if(e.request.mode==='navigate')e.respondWith(fetch(e.request).catch(()=>new Response('<h1>VyaparMitra AI</h1>Offline. Reconnect and refresh to access your shop.',{headers:{'content-type':'text/html'}})))})"""]}
files['/']=['text/html;charset=utf-8',P('home.html').read_text()]
kb=[[p.stem,t] for p in sorted(P('knowledge_base').glob('*.txt')) for t in p.read_text().split('\n\n') if t.strip()]
with open('dist/server/index.js','a') as f:
 for k,v in [('files',files),('html',P('app.html').read_text()),('kb',kb)]:f.write('\nconst '+k+'='+json.dumps(v)+';\n')
P('dist/client.js').write_text(P('app.html').read_text().split('<script>')[1].split('</script>')[0])
