// Builds the architecture PDF. Run from career-ops, which has Playwright.
const fs=require('fs'),path=require('path');const {chromium}=require(require.resolve('playwright',{paths:[process.cwd()]}));
(async()=>{const b=await chromium.launch();const p=await b.newPage();
await p.setContent(fs.readFileSync(path.join(__dirname,'architecture-document.html'),'utf8').replace('<!--SVG-->',()=>fs.readFileSync(path.join(__dirname,'architecture.svg'),'utf8')));
await p.pdf({path:path.join(__dirname,'Namratha_A_Agent_Architecture.pdf'),format:'A4',printBackground:true,margin:{top:'16mm',bottom:'16mm',left:'16mm',right:'16mm'},displayHeaderFooter:true,headerTemplate:'<span></span>',footerTemplate:'<div style="width:100%;text-align:center;font:8px Arial;color:#667">Namratha A · Alumnx AI Assistant · page <span class="pageNumber"></span> of <span class="totalPages"></span></div>'});
await b.close()})();
