import cv2 as cv,numpy as np,time,math
from engine import area,overlap,intersect
clock=time.perf_counter
def shift(r,dx,dy):
 return (r[0]+dx,r[1]+dy,r[2]+dx,r[3]+dy)
def sample(gray,r):
 x,y,u,v=r
 return cv.getRectSubPix(gray,(max(8,min(62,int(u-x))),max(8,min(52,int(v-y)))),((x+u)*.5,(y+v)*.5))
def same(a,b):
 if a.shape!=b.shape:return False
 return cv.mean(cv.absdiff(a,b))[0]<6 or (cv.meanStdDev(a)[1][0,0]>8 and cv.matchTemplate(a,b,cv.TM_CCOEFF_NORMED)[0,0]>.78 and cv.meanStdDev(b)[1][0,0]>5)
def flow(prev,gray,rects,radius=13):
 out=[]
 for r in rects:
  x,y,u,v=r
  cx,cy=round((x+u)/2),round((y+v)/2)
  w,h=min(32,max(7,round((u-x)*.47))),min(28,max(7,round((v-y)*.47)))
  X=max(0,cx-w);Y=max(0,cy-h)
  pat=prev[Y:cy+h,X:cx+w]
  if pat.size<16 or cv.meanStdDev(pat)[1][0,0]<3:
   out.append((0,0));continue
  l,t=max(0,X-radius),max(0,Y-radius)
  roi=gray[t:cy+h+radius,l:cx+w+radius]
  if roi.shape[0]<pat.shape[0] or roi.shape[1]<pat.shape[1]:out.append((0,0));continue
  # Test zero shift first. Near-identical lines must not attract a stationary target.
  orig=gray[Y:cy+h,X:cx+w]
  if orig.shape==pat.shape and cv.mean(cv.absdiff(orig,pat))[0]<2.6:
   out.append((0,0));continue
  scoremap=cv.matchTemplate(roi,pat,cv.TM_CCOEFF_NORMED)
  _,score,_,(i,j)=cv.minMaxLoc(scoremap)
  if score<.51 and radius<20:
   l,t=max(0,X-48),max(0,Y-48)
   roi=gray[t:cy+h+48,l:cx+w+48]
   _,score,_,(i,j)=cv.minMaxLoc(cv.matchTemplate(roi,pat,cv.TM_CCOEFF_NORMED))
  if i+l!=X or j+t!=Y:
   baseline=cv.matchTemplate(orig,pat,cv.TM_CCOEFF_NORMED)[0,0]
   if baseline>.76 and score-baseline<.10:out.append((0,0));continue
  if score<.62:out.append((0,0));continue
  out.append((i+l-X,j+t-Y))
 return out
def tile(gray,r):
 x,y,u,v=map(round,r)
 crop=gray[max(0,y):max(0,v),max(0,x):max(0,u)]
 if crop.size<4:return np.zeros((18,18),np.uint8)
 return cv.resize(crop,(18,18),interpolation=cv.INTER_AREA)
def visible(a,b):
 delta=cv.mean(cv.absdiff(a,b))[0]
 if delta<=5:return True
 if delta>38:return False
 if cv.meanStdDev(a)[1][0,0]<4 or cv.meanStdDev(b)[1][0,0]<4:return False
 return cv.matchTemplate(a,b,cv.TM_CCOEFF_NORMED)[0,0]>.68
class Lock:
 def __init__(self,r,t,gray):
  self.r=r;self.seen=t;self.last=t;self.template=sample(gray,r);self.reference=tile(gray,r);self.gone=None;self.stamp=t
  self.vx=self.vy=0.;self.confirm=1;self.check=t
class Follow:
 def __init__(self):
  self.items=[];self.gray=None;self.t=None
 def step(self,gray,now,hold):
  dt=max(.003,now-(self.t or now))
  isstill=self.gray is not None and cv.norm(self.gray,gray,cv.NORM_INF)<3
  movement=[(0,0)]*len(self.items) if isstill else flow(self.gray,gray,[l.r for l in self.items])
  for tr,(dx,dy) in zip(self.items,movement):
   tr.r=shift(tr.r,dx,dy)
   tr.vx=.4*tr.vx+.6*dx/dt;tr.vy=.4*tr.vy+.6*dy/dt
   if now-tr.check>.014 or tr.gone is not None:
    tr.check=now
    patch=sample(gray,tr.r);thumb=tile(gray,tr.r)
    contrast=cv.meanStdDev(patch)[1][0,0]
    clear=contrast<3 and cv.meanStdDev(thumb)[1][0,0]<4
    strong=clear or (cv.mean(cv.absdiff(tr.reference,thumb))[0]>43 and not same(tr.template,patch))
    keep=not clear and visible(tr.reference,thumb) and (same(tr.template,patch) or cv.mean(cv.absdiff(tr.reference,thumb))[0]<3)
    if not keep and not clear and contrast>4 and cv.meanStdDev(tr.template)[1][0,0]>5:
     # Reacquire the original texture locally to tolerate subpixel drift during motion.
     ph,pw=tr.template.shape
     x,y,u,v=tr.r
     search=cv.getRectSubPix(gray,(pw+18,ph+18),((x+u)/2,(y+v)/2))
     _,quality,_,pos=cv.minMaxLoc(cv.matchTemplate(search,tr.template,cv.TM_CCOEFF_NORMED))
     if quality>.64:
      ox,oy=pos[0]-9,pos[1]-9
      if abs(ox)>1 or abs(oy)>1:tr.r=shift(tr.r,ox,oy)
      keep=True
    if keep:
     tr.last=now;tr.gone=None
    elif strong:
     if tr.gone is None:tr.gone=now
    else:tr.gone=None
  self.gray=gray;self.t=now
  kept=[]
  for l in self.items:
   if (l.gone is None or now-l.gone<min(.055,hold)) and now-l.last<hold and area(intersect(l.r,(0,0,gray.shape[1],gray.shape[0])))>0 and not any(overlap(l.r,a.r)>.53 for a in kept):kept.append(l)
  self.items=kept
 def update(self,detections,old,now,stamp=None):
  if not detections:return
  if stamp is None:stamp=now
  if old is not self.gray:
   moved=flow(old,self.gray,detections,112)
   fresh=[]
   for src,d in zip(detections,moved):
    r=shift(src,*d)
    before=tile(old,src);after=tile(self.gray,r)
    if cv.meanStdDev(after)[1][0,0]<3 and cv.meanStdDev(before)[1][0,0]>6:continue
    if now-stamp>.055 and not visible(before,after) and not same(sample(old,src),sample(self.gray,r)):continue
    fresh.append(r)
   detections=fresh
  used=set()
  for r in detections:
   if area(r)<3:continue
   best=None;score=.13
   for l in self.items:
    a=l.r;v=overlap(a,r)
    if v>score and min(area(a),area(r))>.38*max(area(a),area(r)):score=v;best=l
   if best is None and any(area(intersect(r,l.r))>.78*area(r) and area(l.r)>3*area(r) for l in self.items):continue
   if best is None and old is not self.gray and area(r)<5000 and cv.meanStdDev(sample(self.gray,r))[1][0,0]<2:continue
   if best is None:
    if len(self.items)<32:
     item=Lock(r,now,self.gray);item.stamp=stamp;self.items.append(item);used.add(item)
    continue
   l=best
   if l in used or stamp<l.stamp:continue
   used.add(l)
   # Keep optical-flow position when a delayed classifier observes a moving target.
   k=.12 if abs(l.vx)+abs(l.vy)>60 else .43
   if score>.74 or (score>.46 and abs(l.vx)+abs(l.vy)<12 and same(l.template,sample(self.gray,l.r))):k=0.
   if k and score>.40:
    ax,ay,au,av=l.r
    x,y,u,v=r
    if abs((u-x)-(au-ax))<max(3,.14*(au-ax)):
     cx=(x+u)*.5;x=cx-(au-ax)*.5;u=cx+(au-ax)*.5
    if abs((v-y)-(av-ay))<max(3,.14*(av-ay)):
     cy=(y+v)*.5;y=cy-(av-ay)*.5;v=cy+(av-ay)*.5
    r=(x,y,u,v)
   l.r=tuple(x+(y-x)*k for x,y in zip(l.r,r))
   l.last=l.seen=now;l.confirm+=1;l.template=sample(self.gray,l.r);l.reference=tile(self.gray,l.r);l.stamp=stamp;l.gone=None
 def boxes(self,scale,predict=.009):
  return [tuple(round(x/scale) for x in shift(l.r,min(12,max(-12,l.vx*predict)),min(12,max(-12,l.vy*predict)))) for l in self.items]

