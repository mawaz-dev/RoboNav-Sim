'use strict';
const $ = id => document.getElementById(id);
const palette = { '#':'#1e2c3c', '.':'#344a5e', '~':'#93672d', S:'#6ea9ec', G:'#f1c16f' };
const names = { astar:'A* search', dijkstra:'Dijkstra', bfs:'Breadth-first search' };
let presets = [];
function text(id,value) { $(id).textContent = value; }
function drawGrid(rows, path) {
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
  if (path.length) {
    ctx.beginPath();path.forEach((p,i)=>{const [x,y]=center(p);i?ctx.lineTo(x,y):ctx.moveTo(x,y);});
    ctx.strokeStyle='#54e2b9';ctx.lineWidth=Math.max(2,size*.2);ctx.lineJoin='round';ctx.lineCap='round';ctx.stroke();
    const [x,y]=center(path[path.length-1]);ctx.beginPath();ctx.arc(x,y,Math.max(2,size*.27),0,Math.PI*2);
    ctx.fillStyle='#edfff9';ctx.fill();
  }
}
function show(data) {
  const {plan,grid,map}=data;
  text('status',plan.found?'Reached goal':'Unreachable');
  text('steps',plan.steps??'—');text('cost',plan.cost??'—');text('expanded',plan.expanded);
  text('grid-info',grid.height+' rows × '+grid.width+' columns · '+grid.blocked+' blocked');
  text('planner-label',names[plan.algorithm]);
  text('route-summary',plan.found?'Validated route: '+plan.steps+' moves with terrain cost '+plan.cost+'.':'No passable route between start and goal.');
  $('grid').setAttribute('aria-label',plan.found?'Map with validated '+plan.steps+' step route':'Map with no reachable route');
  drawGrid(map,plan.path);
}
function clearResult() {
  for (const id of ['status','steps','cost','expanded','planner-label']) text(id,'—');
  text('grid-info','Waiting for a new result');text('route-summary','Run the planner to update the visualization.');
  const c=$('grid');c.getContext('2d').clearRect(0,0,c.width,c.height);
}
async function run() {
  const button=$('run');if(button.disabled)return;
  button.disabled=true; for(const id of ['preset','algorithm','map']) $(id).disabled=true; $('error').hidden=true;clearResult();
  try {
    const response=await fetch('/api/plan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({map:$('map').value,algorithm:$('algorithm').value})});
    const data=await response.json();
    if(!response.ok)throw new Error(data.error||'Planning request failed.');
    show(data);
  } catch(e){text('error',e.message);$('error').hidden=false;text('route-summary','Unable to plan; check the input.');}
  finally{button.disabled=false;for(const id of ['preset','algorithm','map']) $(id).disabled=false;}
}
function loadPreset(){const selected=presets.find(p=>p.id===$('preset').value);if(selected){$('map').value=selected.map;clearResult();}}
$('run').addEventListener('click',run);
$('preset').addEventListener('change',loadPreset);
$('map').addEventListener('input',clearResult);
$('algorithm').addEventListener('change',clearResult);
async function init(){
  $('run').disabled=true;
  try{
    const response=await fetch('/api/presets');if(!response.ok)throw new Error('Could not load scenarios.');
    presets=await response.json();$('preset').replaceChildren();
    for(const p of presets){const o=document.createElement('option');o.value=p.id;o.textContent=p.label;$('preset').append(o);}
    loadPreset();$('run').disabled=false;await run();
  }catch(e){text('error',e.message);$('error').hidden=false;$('run').disabled=false;}
}
init();
