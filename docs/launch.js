const fallback = "https://vyaparmitra-ai.rightghost65536.chatgpt.site"
let origin = fallback
try {
  const target = new URL(window.VYAPAR_WORKSPACE_URL)
  if (target.protocol === "https:" && !target.username && !target.password) origin = target.origin
} catch {}
document.querySelectorAll("[data-workspace-path]").forEach(a => a.href = origin + a.dataset.workspacePath)
const repo = "utsavsinghthc-cmd/VyaparMitra-AI"
fetch("https://api.github.com/repos/"+repo+"/releases/latest")
  .then(r=>r.json()).then(({assets=[]})=>{
    document.querySelectorAll("[data-download]").forEach(a=>{
      const item = assets.find(v=>v.name === a.dataset.download && v.size > 0)
      if(item && item.browser_download_url.startsWith("https://github.com/"+repo+"/releases/download/")){
        a.href=item.browser_download_url
        a.hidden=false
        a.style.display="inline-flex"
      }
    })
  }).catch(()=>{})
