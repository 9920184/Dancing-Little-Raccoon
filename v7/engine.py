import os,time,cv2 as cv,numpy as np,onnxruntime as ort
cv.setNumThreads(2)
def area(r):return max(0,r[2]-r[0])*max(0,r[3]-r[1])
def intersect(a,b):return max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])
def overlap(a,b):
 i=area(intersect(a,b));return i/max(1,area(a)+area(b)-i)
def expand(r,f,W,H):
 x,y,u,v=r;dx=(u-x)*f;dy=(v-y)*f
 return max(0,int(x-dx)),max(0,int(y-dy)),min(W,int(u+dx+1)),min(H,int(v+dy+1))
def grid(r,n,m,margin,W,H):
 x,y,u,v=r;w=(u-x)/n;h=(v-y)/m
 return [expand((x+i*w,y+j*h,x+(i+1)*w,y+(j+1)*h),margin,W,H) for j in range(m) for i in range(n)]
class Engine:
 def __init__(self,gpu=True):
  opts=ort.SessionOptions();opts.intra_op_num_threads=4;opts.enable_mem_pattern=False
  opts.add_free_dimension_override_by_name('batch_size',8)
  self.gpu=gpu and 'DmlExecutionProvider' in ort.get_available_providers()
  providers=(['DmlExecutionProvider'] if self.gpu else [])+['CPUExecutionProvider']
  self.safe=ort.InferenceSession('../safety.onnx',opts,providers=providers)
  opts2=ort.SessionOptions();opts2.intra_op_num_threads=3;opts2.enable_mem_pattern=False
  self.local=ort.InferenceSession('../runtime/nudenet/320n.onnx',opts2,providers=providers)
  self.mean=np.array([.485,.456,.406],np.float32)*255
  self.inv=1/(np.array([.229,.224,.225],np.float32)*255)
  self.counter=0
  self.detect(np.zeros((540,960,3),np.uint8),.7)
 def classify(self,img,regions):
  a=np.stack([cv.resize(img[y:v,x:u],(224,224),interpolation=cv.INTER_LINEAR) for x,y,u,v in regions])
  blob=np.ascontiguousarray(((a[:,:, :,::-1]-self.mean)*self.inv).transpose(0,3,1,2))
  return self.safe.run(None,{self.safe.get_inputs()[0].name:blob})[0]
 def exposed(self,img,threshold):
  h,w=img.shape[:2];s=320/max(w,h)
  a=np.zeros((320,320,3),np.uint8)
  w1,h1=max(1,round(w*s)),max(1,round(h*s))
  a[:h1,:w1]=cv.resize(img,(w1,h1))
  blob=cv.dnn.blobFromImage(a,1/255.,(320,320),swapRB=True)
  pred=self.local.run(None,{self.local.get_inputs()[0].name:blob})[0][0].T
  c=pred[:,4:];ids=c.argmax(1);scores=c.max(1)
  cut=max(.105,threshold*.39)
  # Bare feet, breasts and genitalia get priority. Covered feet can be shoes:
  # let the semantic pass distinguish hosiery from ordinary footwear.
  limits=np.full(18,2.,np.float32)
  limits[[2,6]]=cut
  limits[[3,4,5,14]]=max(.085,threshold*.265)
  limits[7]=max(.095,threshold*.30)
  limits[[0,16]]=cut+.035
  keep=np.flatnonzero(scores>limits[ids])
  out=[]
  for i in keep[np.argsort(-scores[keep])]:
   x,y,b,d=pred[i,:4]/s
   r=expand((x-b/2,y-d/2,x+b/2,y+d/2),.18,w,h)
   if area(r)>24 and all(overlap(r,t)<.34 for t in out):out.append(r)
  return out
 def detect(self,img,threshold,blood=True,adult=True,early=None):
  h,w=img.shape[:2];whole=(0,0,w,h)
  out=self.exposed(img,threshold) if adult else []
  if early and out:early(out)
  if adult:
   crops=grid(whole,2,2,.16,w,h)
   for k in [self.counter%4,(self.counter+2)%4]:
    l,t,u,v=crops[k]
    for x,y,x2,y2 in self.exposed(img[t:v,l:u],threshold):
     r=x+l,y+t,x2+l,y2+t
     if not any(overlap(r,z)>.30 for z in out):out.append(r)
   self.counter+=1
  if early and out:early(out)
  if not (adult or blood):return []
  tiles=grid(whole,3,2,.095,w,h)
  tiles+=[whole,(w//4,0,3*w//4,h)]
  probs=self.classify(img,tiles)
  broad=[]
  for k,enabled in enumerate([blood,adult]):
   if not enabled:continue
   gate=max(.66,threshold) if k==1 else threshold
   p=probs[:,k];hits=[i for i in range(6) if p[i]>=gate]
   if not hits:
    if p[7]>=gate:hits=[7]
    elif p[6]>=gate:hits=[6]
   for i in hits:
    r=tiles[i]
    if k==1 and any(area(intersect(r,t))>.35*area(t) for t in out):continue
    broad.append((r,k,float(p[i])))
  for j,(r,k,score) in enumerate(sorted(broad,key=lambda t:-t[2])):
   if j<2:
    subs=grid(r,2,2,.18,w,h)+grid(r,4,1,.10,w,h)
    pr=self.classify(img,subs)[:,k]
    chosen=[t for t,v in zip(subs[:4],pr[:4]) if v>=threshold-.14]
    if chosen:
     r=(min(t[0] for t in chosen),min(t[1] for t in chosen),max(t[2] for t in chosen),max(t[3] for t in chosen))

   if not any(overlap(r,t)>.55 for t in out):out.append(r)
  return out
class Tracker:
 def __init__(self):self.tracks=[]
 def push(self,rects,now,hold=.68):
  past=[(r,t) for r,t in self.tracks if now-t<hold]
  updates=[]
  for r in rects:
   if past:
    idx=max(range(len(past)),key=lambda i:overlap(past[i][0],r))
    if overlap(past[idx][0],r)>.12:
     a,_=past.pop(idx)
     r=tuple(round(.78*n+.22*o) for n,o in zip(r,a))
   updates.append((r,now))
  self.tracks=updates+[(r,t) for r,t in past if not any(overlap(r,q)>.22 for q,_ in updates)]
  return [r for r,t in self.tracks]


