'use strict';
const $ = id => document.getElementById(id);
const palette = { '#':'#1e2c3c', '.':'#344a5e', '~':'#93672d', S:'#6ea9ec', G:'#f1c16f' };
const names = { astar:'A* search', dijkstra:'Dijkstra', bfs:'Breadth-first search' };
let presets = [], active = null, comparison = null, index = 0, timer = null;
function text(id,value) { $(id).textContent = value; }
function drawGrid(rows, path, step=path.length-1) {
  const canvas = $('grid'), ctx = canvas.getContext('2d');
  ctx.fillStyle = '#0c1723'; ctx.fillRect(0,0,canvas.width,canvas.height);
  const size = Math.min((canvas.width-34)/rows[0].length,(canvas.height-28)/rows.length,60);
  const ox = (canvas.width-size*rows[0].length)/2, oy = (canvas.height-size*rows.length)/2;
  const center = cell => [ox+(cell[1]+.5)*size,oy+(cell[0]+.5)*size];
  rows.forEach((row,r) => [...row].forEach((tile,c) => {
    ctx.fillStyle = palette[tile]; ctx.fillRect(ox+c*size+1,oy+r*size+1,size-2,size-2);
    if (tile==='S'||tile==='G') {
      ctx.fillStyle='#101b25'; ctx.font='bold '+Math.max(11,size*.42)+'px system-ui';
      ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(tile,...center([r,c]));
    }
  }));
  function line(points,color,width,dash=[]) {
    ctx.beginPath();points.forEach((p,i)=>{const [x,y]=center(p);i?ctx.lineTo(x,y):ctx.moveTo(x,y);});
    ctx.strokeStyle=color;ctx.lineWidth=width;ctx.lineJoin='round';ctx.lineCap='round';
    ctx.setLineDash(dash);ctx.stroke();ctx.setLineDash([]);
  }
  if (path.length) {
    line(path,'#658c87',Math.max(1,size*.12),[4,5]);
    line(path.slice(0,step+1),'#54e2b9',Math.max(2,size*.2));
    const [x,y]=center(path[step]);ctx.beginPath();ctx.arc(x,y,Math.max(2,size*.27),0,Math.PI*2);
    ctx.fillStyle='#edfff9';ctx.fill();
  }
}
function pause(){
  if(timer!==null){clearInterval(timer);timer=null;}
  text('play','Play');
}
function renderStep(value) {
  if(!active||!active.plan.found)return;
  const max=active.states.length-1;
  index=Math.min(max,Math.max(0,Number(value)||0));
  $('timeline').value=String(index);text('step-label','Step '+index+' / '+max);
  text('step-cost','Cost '+active.states[index].cost_so_far);
  $('previous').disabled=index===0;$('next').disabled=index===max;
  if(index===max)pause();
  drawGrid(active.map,active.plan.path,index);
  $('grid').setAttribute('aria-label','Robot at step '+index+' of '+max+', cost '+active.states[index].cost_so_far);
}
function show(data) {
  pause();active=data;
  const {plan,grid,map}=data;
  text('status',plan.found?'Reached goal':'Unreachable');
  text('steps',plan.steps??'—');text('cost',plan.cost??'—');text('expanded',plan.expanded);
  text('grid-info',grid.height+' rows × '+grid.width+' columns · '+grid.blocked+' blocked');
  text('planner-label',names[plan.algorithm]);
  text('route-summary',plan.found?'Validated route: '+plan.steps+' moves with terrain cost '+plan.cost+'.':'No passable route between start and goal.');
  $('playback').hidden=!plan.found;
  if(plan.found){$('timeline').max=String(data.states.length-1);renderStep(data.states.length-1);}
  else{drawGrid(map,[]);$('grid').setAttribute('aria-label','Map with no reachable route');}
  for(const b of document.querySelectorAll('.view-route')) b.setAttribute('aria-pressed',String(b.dataset.algorithm===plan.algorithm));
}
function clearResult() {
  pause();active=null;comparison=null;$('comparison').hidden=true;$('comparison-rows').replaceChildren();$('playback').hidden=true;
  for (const id of ['status','steps','cost','expanded','planner-label']) text(id,'—');
  text('grid-info','Waiting for a new result');text('route-summary','Run the planner to update the visualization.');
  const c=$('grid');c.getContext('2d').clearRect(0,0,c.width,c.height);
}
function displayComparison(data) {
  comparison=data;
  const tbody=$('comparison-rows');tbody.replaceChildren();
  for(const algorithm of ['bfs','dijkstra','astar']){
    const p=data[algorithm].plan,row=document.createElement('tr');
    for(const value of [names[algorithm],p.found?'Reached':'Unreachable',p.steps??'—',p.cost??'—',p.expanded]){
      const cell=document.createElement('td');cell.textContent=value;row.append(cell);
    }
    const cell=document.createElement('td'),button=document.createElement('button');
    button.type='button';button.className='view-route';button.dataset.algorithm=algorithm;
    button.textContent='View';button.setAttribute('aria-label','View '+names[algorithm]+' route');
    button.addEventListener('click',()=>{if(comparison){$('algorithm').value=algorithm;show(comparison[algorithm]);}});
    cell.append(button);row.append(cell);tbody.append(row);
  }
  $('comparison').hidden=false;show(data[$('algorithm').value]);
}
async function run(all=false) {
  const button=$('run');if(button.disabled)return;
  const controls=['run','compare','preset','algorithm','map'];
  for(const id of controls)$(id).disabled=true;
  $('error').hidden=true;clearResult();
  try {
    const payload={map:$('map').value};if(!all)payload.algorithm=$('algorithm').value;
    const response=await fetch(all?'/api/compare':'/api/plan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    const data=await response.json();
    if(!response.ok)throw new Error(data.error||'Planning request failed.');
    if(all)displayComparison(data);else show(data);
  } catch(e){text('error',e.message);$('error').hidden=false;text('route-summary','Unable to plan; check the input.');}
  finally{for(const id of controls)$(id).disabled=false;}
}
function loadPreset(){const selected=presets.find(p=>p.id===$('preset').value);if(selected){$('map').value=selected.map;clearResult();}}
$('run').addEventListener('click',()=>run(false));
$('compare').addEventListener('click',()=>run(true));
$('preset').addEventListener('change',loadPreset);
$('map').addEventListener('input',clearResult);
$('algorithm').addEventListener('change',clearResult);
$('timeline').addEventListener('input',e=>{pause();renderStep(e.target.value);});
$('previous').addEventListener('click',()=>{pause();renderStep(index-1);});
$('next').addEventListener('click',()=>{pause();renderStep(index+1);});
function startPlayback(){
  if(!active||!active.plan.found)return;
  if(index===active.states.length-1)renderStep(0);
  text('play','Pause');
  timer=setInterval(()=>renderStep(index+1),Number($('speed').value));
}
$('play').addEventListener('click',()=>{if(timer!==null)pause();else startPlayback();});
$('speed').addEventListener('change',()=>{if(timer!==null){pause();startPlayback();}});
async function init(){
  $('run').disabled=true;$('compare').disabled=true;
  try{
    const response=await fetch('/api/presets');if(!response.ok)throw new Error('Could not load scenarios.');
    presets=await response.json();$('preset').replaceChildren();
    for(const p of presets){const o=document.createElement('option');o.value=p.id;o.textContent=p.label;$('preset').append(o);}
    loadPreset();$('run').disabled=false;await run(false);
  }catch(e){text('error',e.message);$('error').hidden=false;$('run').disabled=false;$('compare').disabled=false;}
}
init();
