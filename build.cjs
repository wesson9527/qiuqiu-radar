const fs = require("fs"),
  build = require("esbuild").buildSync;
const src = "app/",
  root = "plugin/";
const read = (f) => fs.readFileSync(src + f, "utf8");
const opts = { bundle: true, minify: true, legalComments: "eof" };
build({
  ...opts,
  entryPoints: ["server.js"],
  platform: "node",
  target: "node20",
  outfile: root + "dist/server.cjs",
});
let html = read("desk.html")
  .replace(
    /<link rel="icon".*?<\/head>/,
    "<style>" +
      read("desk.css") +
      " body{overflow:auto}.wrap{max-width:1460px} #detail{scroll-margin:8px} .classic{display:none} @media(max-width:480px){main.wrap{width:97%}.top{padding-inline:6px}#field{height:321px} #list{max-height:310px;overflow:auto}}</style></head>",
  )
  .replace(
    "/mark.svg",
    "data:image/svg+xml;base64," +
      Buffer.from(read("mark.svg")).toString("base64"),
  )
  .replace(/<a href="\/classic".*?<\/a>/, "");
const code =
  `
import {App} from '@modelcontextprotocol/ext-apps'
const app=new App({name:'球球雷达',version:'3.0.0'},{},{autoResize:false})
window.qqRequest=async body=>{
 const res=await app.callServerTool({name:body?.policy?'save_qiuqiu_policy':body?'save_qiuqiu_watch':'refresh_qiuqiu_radar',arguments:body||{}})
 if(res.isError)throw Error()
 return res.structuredContent
}
window.qqOpen=async()=>{const res=await app.openLink({url:"http://127.0.0.1:18766/"});if(res?.isError)throw Error()}
document.addEventListener('click',e=>{const a=e.target.closest('a[target]');if(a){e.preventDefault();app.openLink({url:a.href})}})
window.qqReady=app.connect().then(()=>{
 const ctx=app.getHostContext()
 if(ctx?.availableDisplayModes?.includes('fullscreen')&&ctx?.displayMode!=='fullscreen'){
  const btn=document.createElement('button')
  btn.textContent='全屏'
  btn.onclick=async()=>{try{await app.requestDisplayMode({mode:'fullscreen'})}catch{await window.qqOpen()}}
  document.getElementById('wide').before(btn)
 }
})
` +
  read("scope.js") +
  "\n" +
  read("desk.js");
const script = build({
  ...opts,
  stdin: { contents: code, resolveDir: process.cwd() },
  platform: "browser",
  format: "iife",
  target: "chrome125",
  write: false,
}).outputFiles[0].text;
html = html.replace(
  /<script src="\/scope.js".*<\/script>/,
  () => "<script>" + script.replace(/<\/script/gi, "<\\/script") + "</script>",
);
fs.writeFileSync(root + "dist/app.html", html);
