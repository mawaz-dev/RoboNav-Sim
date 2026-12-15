"""Render actual validated simulation states to PNG, GIF and trace JSON."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from robonav.grid import Grid
from robonav.planner import Plan
from robonav.simulation import simulate

MAX_FRAMES=60
BG="#111923"
PANEL="#192737"
FLOOR="#34495c"
WALL="#182230"
ROUGH="#8a612b"
TRAIL="#52d9b6"
GOAL="#edbe64"
START="#75a9ee"


def _font(size):
    return ImageFont.load_default(size=size)


def render_frame(grid, states, index, algorithm):
    size=max(4,min(28,640//grid.width,400//grid.height))
    width=max(680,grid.width*size+56)
    height=grid.height*size+170
    image=Image.new("RGB",(width,height),BG)
    d=ImageDraw.Draw(image)
    d.text((26,18),"ROBONAV-SIM  |  GRID NAVIGATION",fill=TRAIL,font=_font(17))
    d.text((26,48),f"{'A*' if algorithm=='astar' else algorithm.upper()} route playback",fill="#e7edf4",font=_font(24))
    ox=(width-grid.width*size)//2;oy=84
    def center(cell):
        r,c=cell
        return (ox+c*size+size//2,oy+r*size+size//2)
    for r,row in enumerate(grid.rows):
        for c,tile in enumerate(row):
            x=ox+c*size;y=oy+r*size
            color={"#":WALL,"~":ROUGH,"S":START,"G":GOAL,".":FLOOR}[tile]
            d.rectangle((x,y,x+size-1,y+size-1),fill=color,outline=BG)
    points=[center(s.position) for s in states[:index+1]]
    if len(points)>1:
        d.line(points,fill=TRAIL,width=max(2,size//5),joint="curve")
    x,y=points[-1];radius=max(2,size//3)
    d.ellipse((x-radius,y-radius,x+radius,y+radius),fill="#f5ffff",outline=TRAIL,width=max(1,size//9))
    state=states[index];last=states[-1]
    bottom=oy+grid.height*size
    d.text((26,bottom+12),f"Step {state.step}/{last.step}  |  Terrain cost {state.cost_so_far}/{last.cost_so_far}",fill="#e7edf4",font=_font(17))
    d.text((26,bottom+42),"Blue: start  Gold: goal  Brown: rough  Dark: blocked  Teal: route",fill="#aabace",font=_font(13))
    return image


def export_playback(grid: Grid, result: Plan, destination: str | Path):
    states=simulate(grid,result)
    output=Path(destination)
    output.mkdir(parents=True,exist_ok=True)
    # Bound rendering memory on large grids while retaining every state in JSON.
    frames=min(MAX_FRAMES,len(states))
    indices=[round(i*(len(states)-1)/max(1,frames-1)) for i in range(frames)]
    images=[render_frame(grid,states,i,result.algorithm) for i in indices]
    images[-1].save(output/"route.png",optimize=True)
    durations=[220]*len(images);durations[-1]=1200
    images[0].save(output/"route.gif",save_all=True,append_images=images[1:],duration=durations,
                   loop=0,optimize=True,disposal=2)
    trace={"algorithm":result.algorithm,"grid":grid.summary(),"plan":result.to_dict(),
           "states":[state.to_dict() for state in states],"rendered_state_indices":indices}
    (output/"trace.json").write_text(json.dumps(trace,indent=2)+"\n",encoding="utf-8")
    return trace
