// Снимки для страниц с правилами: node tools/promo/site/shots.js <папка>  → long-board.png, short-board.png, gravura.png, mars.png, puzzle.png
// Потом в 1200×552 webp (Pillow, quality 82) → img/. Нужен Playwright; сервер поднимается сам.
const {chromium}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path');
const root=path.join(__dirname,'..','..','..'),out=process.argv[2]||'.';
const ty={html:'text/html',js:'text/javascript',webp:'image/webp',png:'image/png',jpg:'image/jpeg',json:'application/json'};
const pos=(w,b,x={})=>{const o=Array(24).fill(0),n=Array(24).fill(0);for(const i in w)n[i]=w[i];for(const i in b){n[i]=b[i];o[i]=1}return {o,n,off:[0,0],...x}};
const G=(v,level,s,dice)=>({mode:'ai',v,s,turn:0,phase:'move',dice,diceAt:null,rem:dice[0]===dice[1]?[dice[0],dice[0],dice[0],dice[0]]:dice,headUsed:0,headLimit:1,head2:false,first:[false,false],level,turns:[8,8],undos:0,tour:false,rec:null});
const SHOTS={
 'long-board':[{skin:'ararat'},G('long','medium',pos({0:8,2:1,6:2,7:1,8:1,9:1,10:1},{4:1,12:8,16:1,20:1,21:2,22:1,23:1}),[6,3]),'G.sel=6;render()'],
 'gravura':[{skin:'gravura'},G('long','medium',pos({0:10,2:1,7:1,8:1,9:1,10:1},{12:10,16:1,17:1,20:1,21:1,22:1}),[5,2]),'G.sel=2;render()'],
 'short-board':[{skin:'sevan',variant:'short'},G('short','medium',pos({5:3,3:3,8:2,7:3,6:2,20:1,21:1},{2:2,0:2,16:2,17:3,18:3,22:1,23:2},{bar:[0,0]}),[4,4]),'G.sel=8;render()'],
 'mars':[{skin:'pomegranate'},G('long','medium',{...pos({},{12:15}),off:[15,0]},[6,2]),"clearDice();gameOver(0)"],
 'puzzle':[{skin:'yerevan'},null,null]};
(async()=>{const s=http.createServer((q,r)=>{fs.readFile(path.join(root,decodeURIComponent(q.url.split('?')[0]).replace(/\/$/,'/index.html')),(e,d)=>{if(e){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':ty[path.extname(q.url.split('?')[0]).slice(1)||'html']||'application/octet-stream'});r.end(d)})}).listen(0);
const b=await chromium.launch(),url=`http://localhost:${s.address().port}/?mock`;
await Promise.all(Object.entries(SHOTS).map(async([name,[st,g,ev]])=>{
 const c=await b.newContext({viewport:{width:900,height:414},deviceScaleFactor:2,serviceWorkers:'block',locale:'ru-RU',...(name==='mars'?{}:{reducedMotion:'reduce'})}),p=await c.newPage();p.on('pageerror',e=>console.log(name,e.message));
 await p.goto(url);await p.evaluate(([st,g])=>{for(const k of ['','-short'])localStorage.setItem(`nardy-tutorial${k}-v1`,'1');localStorage.setItem('nardy-settings-v1',JSON.stringify({sound:false,lang:'ru',tod:'day',level:'medium',...st}));if(g)localStorage.setItem('nardy-game-v1',JSON.stringify(g))},[st,g]);
 await p.reload();await p.waitForTimeout(1200);await p.click(name==='puzzle'?'#mPuz':'#mContinue');await p.waitForTimeout(name==='puzzle'?3000:1800);
 if(ev)await p.evaluate(e=>{__t.ev(e)},ev);await p.waitForTimeout(name==='mars'?1750:900);
 await p.screenshot({path:path.join(out,name+'.png')});await c.close()}));
await b.close();s.close()})();
