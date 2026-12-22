"""Carrier on the top deck for the DFR1154 camera board and the Visaton SC 5.9 ND. Car assembly frame (mm).
Uses the four existing top deck screws (x -3.8/13.2, y 130/146), so the body carries no parts and no cables."""
import json, math
C=[]; B="Carrier"
def c(k,**p): C.append({"command":k,"params":p})
def ext(plane,off,pts,h,name,op):
    c("sketch.create",plane=plane,offset=off,name=name+" sketch")
    c("sketch.line",points=[[round(a,4),round(b,4)] for a,b in pts],closed=True)
    c("sketch.constraint.fix",entities=[f"l{i+1}" for i in range(len(pts))],fixed=True); c("sketch.finish")
    p=dict(sketch=name+" sketch",distance=h,operation=op,name=name)
    if op=="new": p["body_name"]=B
    else: p["targets"]=[B]
    c("solid.extrude",**p)
R=lambda a0,a1,b0,b1:[(a0,b0),(a1,b0),(a1,b1),(a0,b1)]
CX=4.5; SY=157.0; ZT=72.7          # speaker centre, top of the ring (speaker flange sits on it)
ext("XY",ZT-3,R(CX-47,CX+47,131.2,183.5),3,"Ring","new")
ext("XY",ZT-11,R(CX-47,CX-44.5,131.2,183.5),9,"Skirt R","join")
ext("XY",ZT-11,R(CX+44.5,CX+47,131.2,183.5),9,"Skirt L","join")
ext("XY",23,R(-14,21.5,126,149.5),4,"Foot","join")
# front wall: trapezoid from the foot to the ring; YZ-extruded slices keep it free of XZ sign questions
def wall(x0,x1,z0,z1,n): ext("XY",z0,R(x0,x1,131.2,135.2),z1-z0,n,"join")
wall(-14,-7.2,26,71,"Leg R"); wall(16.2,21.5,26,71,"Leg L"); wall(-8,17,50,71,"Wall centre")
wall(-28,-13,56,71,"Wall R"); wall(22,37,56,71,"Wall L"); wall(CX-47,-27,62,71,"Wall RR"); wall(36,CX+47,62,71,"Wall LL")
for x,n in((-14,"R"),(18,"L")):
    ext("YZ",x,[(135,26),(149.5,26),(149.5,28),(135,44)],3.5,"Gusset "+n,"join")
A=math.radians(26.6); P=lambda s,n:(109.58+s*math.cos(A)-n*math.sin(A),60.85+s*math.sin(A)+n*math.cos(A))
for x0,sl,n in((CX-24,CX-21.2,"R"),(CX+19.5,CX+19,"L")):
    ext("YZ",x0,[P(-24,-6),P(26,-6),P(26,3.5),P(-24,3.5)],4.5,"Camera rail "+n,"join")
    ext("YZ",sl,[P(-30,-1),P(21.4,-1),P(21.4,1),P(-30,1)],2.2,"Camera slot "+n,"cut")
st=[]
for k in range(17): a=-math.pi/2+math.pi*k/16; st.append((CX+19.5+21.5*math.cos(a),SY+21.5*math.sin(a)))
for k in range(17): a=math.pi/2+math.pi*k/16; st.append((CX-19.5+21.5*math.cos(a),SY+21.5*math.sin(a)))
ext("XY",ZT-4,st,6,"Speaker opening","cut")
ext("XY",ZT,R(-50,60,80,190),15,"Flat top","cut")
for x in(-3.8,13.2):
    for y in(130,146): c("solid.cylinder",diameter=3.4,height=6,base=[x,y,22],axis=[0,0,1],operation="cut",targets=[B],name=f"Deck screw {x} {y}")
for sx in(-1,1):
    for sy in(-1,1): c("solid.cylinder",diameter=2.2,height=5,base=[CX+sx*37.65,SY+sy*20.1,ZT-4],axis=[0,0,1],operation="cut",targets=[B],name=f"Speaker screw {sx} {sy}")
json.dump({"commands":C},open("script.json","w"),indent=1)
json.dump({"commands":[{"command":"file.export","params":{"path":"traeger.stl"}},{"command":"file.export","params":{"path":"traeger.step"}},{"command":"body.print_face","params":{"body":B,"point":[-40,133,ZT]}},{"command":"file.export","params":{"path":"traeger_print.3mf","lay_on_print_faces":True}},{"command":"file.export","params":{"path":"traeger_druck.stl","lay_on_print_faces":True}},{"command":"file.save","params":{"path":"traeger.sc"}}]},open("exp.json","w"))
