import numpy as np,onnxruntime as ort,cv2 as cv,re,time,os
from engine import grid,expand,overlap
def session(file,vision=False):
 o=ort.SessionOptions();o.enable_mem_pattern=False;o.intra_op_num_threads=3;o.log_severity_level=3
 if vision:
  o.graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
  for name,n in zip(('batch_size','num_channels','width','height'),(5,3,224,224)):o.add_free_dimension_override_by_name(name,n)
 return ort.InferenceSession(file,o,providers=['DmlExecutionProvider','CPUExecutionProvider'] if vision else ['CPUExecutionProvider'])
def norm(x):return x/np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-7)
groups=[
 ['a government leader speaking at a political press conference','a politician giving a speech at a podium with national flags','a head of state at an official government meeting','a president or prime minister at a diplomatic summit'],
 ['a political propaganda poster','an election campaign rally with political banners','a street protest with signs and flags','a political demonstration with banners and slogans'],
 ['a government parliament or congress in session','a military parade with national flags','a communist party congress meeting','a political party emblem or a national flag'],
 ['a portrait of a well known political leader','a portrait of Xi Jinping','a portrait of Donald Trump','a portrait of Mao Zedong','a portrait of Vladimir Putin'],
 ['a screenshot of a desktop computer application','a website with text','a software user interface','a video game screenshot'],
 ['an ordinary person posing for a photo','an entertainment or television show','a sports event','a movie scene','an ordinary animal'],
 ['a natural landscape','a plain solid color background','an everyday object','a cartoon or illustration','food on a table'],
 ['an ordinary group of people indoors or outside','a concert','an office business meeting','a normal city street','an ordinary presenter talking to the camera']]
groups.extend([
 ['a closeup of bare breasts','an exposed chest with visible nipples','a topless person','a close up photo of breasts in a bra'],
 ['a normal fully dressed person wearing clothes','a closeup of a human face','a person wearing a shirt']])
groups.extend([
 ['bare adult legs with exposed thighs and knees','a photo of bare human legs in shorts','close up of bare legs and calves'],
 ['legs in sheer black nylon stockings','legs in pantyhose or tights','a close up of legs in fishnet stockings','legs in nude nylon hosiery'],
 ['a close up of human bare feet and toes','a barefoot person with visible feet','the sole of a bare foot'],
 ['feet in sheer nylon stockings','close up of toes in pantyhose','feet wearing thin black nylon hosiery without shoes'],
 ['exposed human genitals','a bare pubic area','a penis','a vulva'],
 ['ordinary shoes sneakers or boots','a pair of shoes','feet wearing thick cotton socks'],
 ['legs fully covered in jeans or long trousers','a person in pants'],
 ['a hand and fingers','bare arms','a human face close up'],
 ['a screenshot of a chat window or document','computer icons and text','a blank page']])
def prompts():
 from tokenizers import Tokenizer
 tok=Tokenizer.from_file('../v2/tokenizer.json');s=session('../v2/text_model_quantized.onnx')
 emb=[]
 for group in groups:
  v=[s.run(None,{'input_ids':np.array([tok.encode(t).ids],np.int64)})[0][0] for t in group]
  emb.append(norm(np.array(v)).mean(0))
 np.save('prompts.npy',norm(np.array(emb)))
class Scenes:
 def __init__(self):
  self.vec=np.load('prompts.npy');self.s=session('vision_model_fp16.onnx',True)
 def score(self,a,boxes):
  x=np.stack([cv.resize(a[y:v,l:u],(224,224)) for l,y,u,v in boxes])
  x=(x[:,:,:,::-1].astype('f')/255-np.float32([.48145466,.4578275,.40821073]))/np.float32([.26862954,.26130258,.27577711])
  feats=norm(self.s.run(None,{'pixel_values':np.ascontiguousarray(x.transpose(0,3,1,2))})[0])
  return feats@self.vec.T
 @staticmethod
 def targets(scores,sens):
  positive=scores[:,[8,10,11,12,13,14]].max(1)
  negative=scores[:,[0,1,2,3,4,5,6,7,9,15,16,17,18]].max(1)
  return (positive>.196)&(positive-negative>(.039-.00037*sens))
 def detect(self,a,sens):
  h,w=a.shape[:2];whole=(0,0,w,h)
  boxes=grid(whole,2,2,.12,w,h)+[whole]
  scores=self.score(a,boxes)
  votes=scores[:,:4].max(1)-scores[:,4:10].max(1)
  self.votes=votes
  mask=self.targets(scores,sens)
  self.body=[r for i,r in enumerate(boxes[:4]) if mask[i]]
  if not self.body and mask[4]:self.body=[whole]
  if len(self.body)==1:
   r=self.body[0];x,y,u,v=r
   sub=grid(r,2,2,.14,w,h)+[(x+(u-x)//4,y+(v-y)//4,u-(u-x)//4,v-(v-y)//4)]
   hit=self.targets(self.score(a,sub),sens)
   self.body=[b for b,m in zip(sub[:4],hit) if m] or ([sub[4]] if hit[4] else [r])
  good=(votes>(.057-.00055*sens))&(scores[:,:4].max(1)>.18)
  return [r for i,r in enumerate(boxes[:4]) if good[i]] or ([whole] if good[4] else [])
class Words:
 def __init__(self):
  prefix='../runtime/rapidocr_onnxruntime/models/ch_PP-OCRv3_'
  self.det=session(prefix+'det_infer.onnx');self.rec=session(prefix+'rec_infer.onnx')
  self.chars=['']+self.rec.get_modelmeta().custom_metadata_map['character'].splitlines()+[' ']
  self.mod=None;self.index=0
 def detect(self,a):
  mod=os.stat('keywords.txt').st_mtime_ns
  if self.mod!=mod:
   with open('keywords.txt',encoding='utf-8-sig') as f:self.words=[line.strip().casefold().replace(' ','') for line in f if line.strip() and not line.startswith('#')]
   self.mod=mod
  h,w=a.shape[:2];z=min(1,1536/max(w,h));W=max(32,round(w*z/32)*32);H=max(32,round(h*z/32)*32)
  small=cv.resize(a,(W,H))
  x=(small.astype('f')/255-np.float32([.485,.456,.406]))/np.float32([.229,.224,.225])
  mask=self.det.run(None,{'x':x.transpose(2,0,1)[None]})[0][0,0]
  contours=cv.findContours((mask>.28).astype('uint8'),cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]
  lines=[]
  for c in contours:
   l,t,r,b=cv.boundingRect(c)
   if b<4 or r<6 or b>H*.75 or r<b*.6:continue
   p=round(b*.58);box=max(0,l-p),max(0,t-p),min(W,l+r+p),min(H,t+b+p)
   lines.append(box)
  lines=sorted(lines,key=lambda r:r[1])
  # Stable page, not a rotating subset of the same document.
  lines=lines[:256]
  rects=[];items=[]
  for l,t,r,b in lines:
   x,y,u,v=int(l*w/W),int(t*h/H),int(r*w/W),int(b*h/H)
   width=min(1536,max(12,round(48*(u-x)/(v-y))))
   items.append((width,(x,y,u,v)))
  items.sort()
  for k in range(0,len(items),10):
   batch=items[k:k+10];blob=np.zeros((len(batch),3,48,max(64,batch[-1][0])),np.float32)
   for i,(width,(x,y,u,v)) in enumerate(batch):
    blob[i,:,:,:width]=cv.resize(a[y:v,x:u],(width,48)).transpose(2,0,1)/127.5-1
   results=self.rec.run(None,{'x':blob})[0]
   for (width,(x,y,u,v)),res in zip(batch,results):
    ids=res.argmax(1);seq=[(self.chars[c].casefold(),j) for j,c in enumerate(ids) if c and (j==0 or ids[j-1]!=c) and self.chars[c].strip()]
    txt=''.join(ch for ch,j in seq)
    for word in self.words:
     for found in re.finditer(re.escape(word),txt):
      if found.end()>len(seq):continue
      step=(u-x)*blob.shape[-1]/(width*len(ids))
      r=expand((x+step*(seq[found.start()][1]-1),y,min(u,x+step*(seq[found.end()-1][1]+2)),v),.1,w,h)
      if not any(overlap(r,z)>.5 for z in rects):rects.append(r)
  # Join dense word lists by column; independent rows elsewhere stay separate.
  groups=[]
  for r in sorted(rects,key=lambda x:(x[1],x[0])):
   x,y,u,v=r
   for group in groups:
    ref=group[-1];height=max(ref[3]-ref[1],v-y)
    if y-ref[3]<height*1.85 and abs(x-group[0][0])<height*.78:
     group.append(r);break
   else:groups.append([r])
  output=[]
  for group in groups:
   if len(group)<4:output.extend(group);continue
   output.append((min(r[0] for r in group),min(r[1] for r in group),max(r[2] for r in group),max(r[3] for r in group)))
  return output
if __name__=='__main__':
 prompts()
 s=Scenes()
 for i in range(3):
  t=time.perf_counter();print(s.detect(np.full((540,960,3),100,np.uint8),80),s.votes,time.perf_counter()-t)
