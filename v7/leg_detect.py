import cv2 as cv,numpy as np,onnxruntime as ort,time
class Legs:
 def __init__(self):
  opts=ort.SessionOptions();opts.intra_op_num_threads=4;opts.add_session_config_entry("session.intra_op.allow_spinning","0")
  self.s=ort.InferenceSession('legs.onnx',opts,providers=['CPUExecutionProvider'])
  self.mean=np.float32([.485,.456,.406])*255
  self.inv=1/(np.float32([.229,.224,.225])*255)
 def detect(self,img,sens=82):
  h,w=img.shape[:2]
  a=cv.resize(img,(512,384),interpolation=cv.INTER_LINEAR)[:,:,2::-1]
  inp=np.ascontiguousarray(((a-self.mean)*self.inv).transpose(2,0,1)[None])
  z=self.s.run(None,{self.s.get_inputs()[0].name:inp})[0][0]
  leg=np.maximum(z[12],z[13]);rival=np.maximum(z[:12].max(0),z[14:].max(0))
  mask=(leg>rival-(sens-48)*.032).astype('uint8')
  mh,mw=mask.shape
  n,labels,stats,_=cv.connectedComponentsWithStats(cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((3,3),np.uint8)))
  out=[]
  for j,(x,y,b,d,count) in enumerate(stats[1:],1):
   if count<10 or max(b,d)<5 or np.count_nonzero((labels==j)&(leg>rival))<4:continue
   # Split long or bent regions into overlapping boxes along their principal screen axis.
   rows,cols=np.where(labels==j)
   axis=rows if d>=b else cols
   parts=min(4,max(1,round(max(b,d)/max(12,min(b,d)*1.65))))
   for chunk in np.array_split(np.arange(axis.min(),axis.max()+1),parts):
    ok=(axis>=chunk[0])&(axis<=chunk[-1])
    if not ok.any():continue
    xx,yy=cols[ok],rows[ok]
    out.append((max(0,int((xx.min()-2)*w/mw)),max(0,int((yy.min()-2)*h/mh)),min(w,int((xx.max()+3)*w/mw)),min(h,int((yy.max()+3)*h/mh))))
  return out

