const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../assets/app.js'),'utf8');
const scene=source.slice(source.indexOf('function startScene(){'),source.lastIndexOf('\nif(window.TRACEFORGE_PREVIEW)'));
for(const mode of ['animated','reduced','shader-failure'])test('scene draw-path logic: '+mode,()=>{
 let draws=0,queue=[],nodes=new Map(),now=1000;
 const gl=new Proxy({getShaderParameter:()=>mode!=='shader-failure',getProgramParameter:()=>true,getShaderInfoLog:()=>'',getAttribLocation:()=>1,getUniformLocation:()=>1,createShader:()=>({}),createProgram:()=>({}),createBuffer:()=>({}),drawArrays:()=>draws++,uniformMatrix4fv:(u,t,m)=>assert.ok([...m].every(Number.isFinite)),uniform3fv:(u,c)=>assert.ok(c.every(Number.isFinite))},{get:(o,k)=>k in o?o[k]:(k.toUpperCase()===k?1:()=>{})});
 const $=s=>{if(!nodes.has(s))nodes.set(s,{style:{},classList:{add(){}},textContent:'',innerHTML:'',clientWidth:640,clientHeight:490,addEventListener(){},setPointerCapture(){},setAttribute(){}});return nodes.get(s)};
 const context={$,gl,console,Math,Float32Array,currentPage:'landing',sceneGeneration:0,selected:1,paused:mode==='reduced',reduced:mode==='reduced',film:false,filmElapsed:0,filmTimer:0,manualUntil:0,innerWidth:1400,innerHeight:900,scrollY:0,devicePixelRatio:1,document:{hidden:false},performance:{now:()=>now},requestAnimationFrame:f=>queue.push(f),chooseStage(){},announce(){},icon(){return''},onScroll(){}};
 vm.createContext(context);vm.runInContext(scene+'\nstartScene()',context);
 if(mode==='shader-failure'){assert.equal($('#loading').style.display,'block');assert.equal(draws,0)}else{for(let i=0;i<5;i++){now+=16;queue.shift()(now)}assert.ok(draws>1000);assert.match($('#modelTag').innerHTML,/FURNACE/);context.currentPage='dashboard';queue.shift()(now+16);assert.equal(queue.length,0)}
});
