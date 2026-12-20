#!/usr/bin/env python3
"""Generate a native SolidCraft command script. Run from kitt-alt.
No external Python packages needed. All dimensions millimetres, stock body frame.
"""
import json, math
from pathlib import Path
OUT=Path(__file__).resolve().parent
commands=[]
def cmd(command,**params): commands.append(dict(command=command,params=params))
def poly(name,plane,points,offset=0):
    cmd('sketch.create',plane=plane,offset=offset,name=name)
    cmd('sketch.line',points=points,closed=True)
    cmd('sketch.constraint.fix',entities=['l'+str(i+1) for i in range(len(points))],fixed=True)
    cmd('sketch.finish')
    return name
def ext(name,plane,points,distance,operation='cut',offset=0,**kw):
    s=poly(name+' profile',plane,points,offset)
    cmd('solid.extrude',sketch=s,distance=distance,operation=operation,name=name,**kw)
# The outer envelope is an intersection of three editable planar profiles.
# Planar faces permit an exact constant-normal-distance shell, unlike a mesh offset.
top=[[-21,101.6745],[18,108.0315],[30,111.2],[82,126.2],[125,145],[177,145],
     [239,131.3],[246,128.03],[250,125.8],[255,122.92],[260,119.98],
     [265,117],[268,115.2],[269.9,114.06]]
cmd('parameters.add',name='skin',expression='2.2 mm',comment='Normal wall thickness; allowed 2.16 to 2.20 mm, leaving >=2.0 mm below the 0.16 mm cosmetic recesses. Stock mounting tongues are fixed thinner exceptions.')
ext('Long hood and fastback silhouette','YZ',[[-21,30]]+top+[[269.9,30]],148,'new',-74,body_name='KITT Alt')
section=[[-72,30],[-74,65],[-74,106],[-55,145],[55,145],[74,106],[74,65],[72,30]]
ext('Tucked sills and tapered greenhouse','XZ',[[x,-z] for x,z in section],310,'intersect',-30,targets=['KITT Alt'])
plan=[[-66,-21],[-70,32],[-74,65],[-74,227],[-64,250],[-58,269.9],
      [58,269.9],[64,250],[74,227],[74,65],[70,32],[66,-21]]
ext('Tapered nose and short tail','XY',plan,180,'intersect',0,targets=['KITT Alt'])
cmd('solid.fillet',body='KITT Alt',edges=[[0,125,145],[0,177,145]],radius=3.0,name='Soft windshield and hatch roof transitions')
cmd('solid.shell',body='KITT Alt',faces=[[0,120,30]],thickness='skin',direction='inside')
# Side cut-outs rise toward both axles; underside stays open.
bottom=[[-23,102],[-21,99.3],[7,96],[30,94],[59,41],[220,41],[242,59],[255,95],[269.9,111.85],[272,115]]
ext('Open underside and exposed wheel shoulders','YZ',[[-23,0]]+bottom+[[272,0]],160,'cut',-80,targets=['KITT Alt'])
# The shock front opening extends completely to y=7.1 (0.1 mm clearance).
cmd('solid.box',corner=[-52.5,-23,0],length=105,width=30.1,height=160,operation='cut',targets=['KITT Alt'],name='Front tower and scanner opening')
# Reduce ONLY the front mount underside to the stock 1.28 mm vertical skin.
# At y7.5: outer106.32, inner105.04; exact slope0.163.
front_inner=[[6.99,90],[6.99,104.9569],[17.0,106.5885],[19.0,106.0],[19.0,90]]
ext('Stock groove tongue underside','YZ',front_inner,34,'cut',-17,targets=['KITT Alt'])
# Front mount must start at stock y7.232, after the tower keepout.
cmd('solid.box',corner=[-17,7.0,95],length=34,width=0.232,height=20,operation='cut',targets=['KITT Alt'],name='Groove tongue lead edge')
# Match measured stock inner line at the rear clip, retaining the outside fastback line.
rearinner=[[245.8,90],[245.8,126.42],[246,126.32],[250,124.14],[255,121.31],
           [260,118.42],[265,115.5],[268,113.74],[269.9,112.63],[271,112.0],[271,90]]
ext('Stock rear latch tongue underside','YZ',rearinner,16,'cut',-8,targets=['KITT Alt'])
# Recesses are 0.16 mm deep normal to the surface: 2.04 mm skin remains.
cmd('appearance.assign',bodies=['KITT Alt'],color='#171c24',pbr=dict(metallic=0.32,roughness=0.28,dielectric_ior=1.5))
def panel(name,plane,pts,pick,normal,color=None,ring=None,sign=-1):
    s=poly(name+' outline',plane,pts)
    if ring:
        # Add an inner loop, leaving the centre in place and cutting only its seam.
        cmd('sketch.edit',sketch=s)
        cmd('sketch.line',points=ring,closed=True)
        cmd('sketch.constraint.fix',entities=['l'+str(len(pts)+i+1) for i in range(len(ring))],fixed=True)
        cmd('sketch.finish')
    cmd('solid.extrude',sketch=s,distance=0.16,direction='negative' if sign<0 else 'positive',
        operation='cut',targets=['KITT Alt'],name=name)
    if color:
        at=[pick[i]+normal[i]*sign*0.16 for i in range(3)]
        cmd('appearance.assign',body='KITT Alt',faces=[at],color=color,
            pbr=dict(metallic=0.24,roughness=0.18,dielectric_ior=1.5))
def top_panel(name,points,y0,z0,slope,color=None,inner=None):
    q=math.sqrt(1+slope*slope)
    plane=dict(origin=[0,y0,z0],x_dir=[1,0,0],y_dir=[0,1/q,slope/q])
    pts=[[x,(y-y0)*q] for x,y in points]
    ring=[[x,(y-y0)*q] for x,y in inner] if inner else None
    x=sum(p[0] for p in points)/len(points);y=sum(p[1] for p in points)/len(points)
    panel(name,plane,pts,[x,y,z0+(y-y0)*slope],[0,-slope/q,1/q],color,ring)
top_panel('Recessed windshield',[[-59,87],[59,87],[50,120],[-50,120]],82,126.2,18.8/43,'#35434f')
top_panel('Fastback rear glass',[[-47,183],[47,183],[54,234],[-54,234]],177,145,-13.7/62,'#303c48')
for side in [-1,1]:
    label='Left' if side<0 else 'Right'
    q=math.hypot(19,39)
    plane=dict(origin=[side*74,0,106],x_dir=[0,1,0],y_dir=[-side*19/q,0,39/q])
    for desc,yz in [('door glass',[[94,117],[127,140.5],[170,140.5],[170,117]]),
                    ('rear quarter glass',[[175,117],[175,140.2],[208,132.5],[214,117]])]:
        pts=[[y,(z-106)*q/39] for y,z in yz]
        y=sum(p[0] for p in yz)/len(yz);z=sum(p[1] for p in yz)/len(yz)
        pick=[side*(74-(z-106)*19/39),y,z]
        panel(label+' '+desc,plane,pts,pick,[39/q,0,side*19/q],'#35434f',sign=-side)
    xlo,xhi=sorted([side*4,side*49])
    top_panel(label+' T-top',[[xlo,132],[xhi,132],[xhi,171],[xlo,171]],0,145,0,'#27323d')
    xlo,xhi=sorted([side*36,side*59])
    outer=[[xlo,36],[xhi,36],[xhi,57],[xlo,57]]
    inner=[[xlo+0.65,36.65],[xhi-0.65,36.65],[xhi-0.65,56.35],[xlo+0.65,56.35]]
    top_panel(label+' pop-up headlamp seam',outer,30,111.2,15/52,inner=inner)
    # Subtle door outline on the vertical belt-side panel.
    plane=dict(origin=[side*74,0,0],x_dir=[0,1,0],y_dir=[0,0,1])
    yz=[[95,72],[202,72],[202,103],[95,103]]
    inn=[[95.6,72.6],[201.4,72.6],[201.4,102.4],[95.6,102.4]]
    panel(label+' door seam',plane,yz,[side*74,150,87.5],[1,0,0],ring=inn,sign=-side)
    # Smoked tail-light panel split around the central latch tongue.
    xlo,xhi=sorted([side*12,side*49])
    top_panel(label+' smoked tail lamp',[[xlo,251],[xhi,251],[xhi,254],[xlo,254]],250,125.8,-2.88/5,'#401b24')
# A narrow hood crease makes the long centre panel legible even in a single-colour print.
top_panel('Hood centre crease',[[-23,34],[23,34],[19,77],[-19,77]],30,111.2,15/52,
          inner=[[-22.4,34.65],[22.4,34.65],[18.45,76.35],[-18.45,76.35]])
cmd('body.print_face',body='KITT Alt',point=[71.5,145,41])
cmd('body.print_faces')
cmd('document.inspect',measure=True,sketch_counts=True,timeline='summary')
(OUT/'script.json').write_text(json.dumps({'commands':commands},indent=2)+'\n')
print(f'{len(commands)} commands -> {OUT / "script.json"}')
