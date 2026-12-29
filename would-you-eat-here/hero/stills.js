// node stills.js <out.png> : quick look at the word layer over grey, using the R&B timing
const {chromium}=require('playwright'),fs=require('fs'),path=require('path');(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1080,height:1920}});await p.goto('file://'+path.join(__dirname,'words.html'));
const logo=fs.readFileSync(path.join(__dirname,'../../film/assets/logo.svg'),'utf8').replace(/#14335C/gi,'#ffffff').replace(/#CE501D/gi,'#ff9d73');
await p.evaluate(l=>{document.getElementById('lg').innerHTML=l;document.body.style.background='#7a8591';return document.fonts.load('850 100px "Public Sans"')},logo);
await p.evaluate(()=>window.setTimes([0,3,5.4,7.8,10.8,13.2,16.8,19.8,23.4],.6));let i=0;for(const t of [2,4.5,7,10,12.5,14,16.4,19.5,23]){await p.evaluate(t=>window.seek(t),t);await p.screenshot({path:process.argv[2]+'/'+(i++)+'.png'})}await b.close()})()
