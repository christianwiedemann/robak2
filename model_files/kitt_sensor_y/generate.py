"""Y tower with two VL53L1X pockets on its back. Frame: car assembly frame, front tower (mm)."""
import json, math
TAU=math.radians(14); ZC=37.0; W=19.4; T=3.4; BX,BY=-19.63,0.95
CX=4.5
C=[]
def c(cmd,**p): C.append({"command":cmd,"params":p})
def m(x,s): return round(x if s>0 else 2*CX-x,4)
def prism(pts,z0,h,name,op,s,body=None,targets=None):
    c("sketch.create",plane="XY",offset=z0,name=name+" sketch")
    c("sketch.line",points=[[m(x,s),round(y,4)] for x,y in pts],closed=True)
    n=len(pts); c("sketch.constraint.fix",entities=[f"l{i+1}" for i in range(n)],fixed=True)
    c("sketch.finish")
    p=dict(sketch=name+" sketch",distance=h,operation=op,name=name)
    if body:p["body_name"]=body
    if targets:p["targets"]=targets
    c("solid.extrude",**p)
rect=lambda x0,x1,y0,y1:[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
c("file.insert_mesh",path="../v2.2.0/tower.stl")
c("mesh.convert",body="tower",tolerance=0.005)
c("solid.move",bodies=["tower"],axis=[0,1,0],origin=[CX,0,0],angle=180)
u=(math.cos(TAU),math.sin(TAU)); n=(math.sin(TAU),-math.cos(TAU))
P=lambda a,b:(BX+a*u[0]+b*n[0],BY+a*u[1]+b*n[1])
for s,t in((1,"R"),(-1,"L")):
    prism([(-36,3.3),(-36,-5.5),(-33,-8.5),(-9,-8.5),(-9,3.3)],26.1,22.9,"Sensor pad "+t,"join",s,targets=["tower"])
    prism([P(-W/2,T),P(W/2,T),P(W/2,-8),P(-W/2,-8)],ZC-W/2,W,"Sensor pocket "+t,"cut",s,targets=["tower"])
    q=P(0,T-1)
    c("solid.cylinder",diameter=9.5,height=14,base=[m(q[0],s),round(q[1],4),ZC],axis=[round(n[0]*s,6),round(n[1],6),0],operation="cut",targets=["tower"],name="Window "+t)
    for z in(30.5,43.5):
        c("solid.cylinder",diameter=2.1,height=9,base=[m(-32.6,s),3.3,z],axis=[0,-1,0],operation="cut",targets=["tower"],name=f"Pilot {t} {z}")
    b="Cover "+t
    prism(rect(-36,-12.2,3.35,5.35),26.1,22.9,b,"new",s,body=b)
    for z0 in(28,43):
        prism([(-28.3,3.4),(-28.3,-1.0),(-24.3,0.0),(-24.3,3.4)],z0,3,f"Clamp {t} {z0}","join",s,targets=[b])
    prism(rect(-30,-23.3,3,6),32.5,9,"Cable opening "+t,"cut",s,targets=[b])
    for z in(30.5,43.5):
        c("solid.cylinder",diameter=2.8,height=4,base=[m(-32.6,s),2.5,z],axis=[0,1,0],operation="cut",targets=[b],name=f"Screw {t} {z}")
json.dump({"commands":C},open("script.json","w"),indent=1)
