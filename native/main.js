const {app,BrowserWindow,session}=require('electron')
const home='https://vyaparmitra-ai.rightghost65536.chatgpt.site'
app.setName('VyaparMitra AI')
function open(){
 const win=new BrowserWindow({width:1250,height:820,minWidth:360,minHeight:500,autoHideMenuBar:true,backgroundColor:'#103e33',icon:require('path').join(__dirname,'icon.ico'),webPreferences:{nodeIntegration:false,contextIsolation:true,sandbox:true,devTools:false}})
 const wc=win.webContents
 wc.on("context-menu",e=>e.preventDefault())
 wc.on("before-input-event",(e,key)=>{if(key.key==="F12")e.preventDefault()})
 wc.setWindowOpenHandler(()=>({action:'deny'}))
 for(const event of ['will-navigate','will-redirect'])wc.on(event,(e,url)=>{if(new URL(url).origin!==home)e.preventDefault()})
 const screen=msg=>win.loadURL('data:text/html;charset=utf-8,'+encodeURIComponent('<body style="color:white;background:#103e33;text-align:center;font:18px system-ui;padding-top:25vh"><h1>VyaparMitra AI</h1>Designed &amp; Developed by Utsav Singh<p>'+msg+'</p>'))
 const load=()=>win.loadURL(home+'/dashboard').catch(()=>{if(!win.isDestroyed())screen('Connection interrupted. <a style="color:#d7f697" href="'+home+'/dashboard">Retry</a>')})
 screen('Opening your shop…').then(()=>setTimeout(load,850))
}
app.whenReady().then(()=>{
 session.defaultSession.setPermissionRequestHandler((wc,permission,cb,details)=>cb(permission==='media'&&details.mediaTypes?.join()==='audio'&&new URL(wc.getURL()).origin===home))
 open()
})
app.on('window-all-closed',()=>app.quit())
