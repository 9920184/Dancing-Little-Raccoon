import sys,os,ctypes as C,traceback,time,threading,math
os.chdir(os.path.dirname(os.path.abspath(__file__)))
os.environ['PYGAME_HIDE_SUPPORT_PROMPT']='1'
os.environ['QT_ENABLE_HIGHDPI_SCALING']='0'
user=C.windll.user32
try:user.SetProcessDpiAwarenessContext(C.c_void_p(-4))
except:pass
def fail(tp,val,tb):
 with open('error.log','a',encoding='utf8') as f:traceback.print_exception(tp,val,tb,file=f)
 user.MessageBoxW(None,str(val),'我真的特别爱你 · 运行异常',16)
sys.path.insert(0,os.getcwd())
from engine import *
from PySide6.QtCore import Qt,QTimer,QPoint,QRect,QThread,Signal
from PySide6.QtGui import QImage,QPixmap,QPainter,QIcon,QFont
from PySide6.QtWidgets import QApplication,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QSlider,QCheckBox,QComboBox

import mss,pygame
clock=time.perf_counter;gpu_lock=threading.Lock()
class Song:
 def __init__(self):
  self.playing=False;self.loaded=False;self.music=None
  try:
   pygame.mixer.init(44100,-16,2,512)
   self.music=pygame.mixer.music;self.music.load('song.wav');self.music.set_volume(.45)
  except pygame.error:self.music=None
 def toggle(self,want):
  if want==self.playing or self.music is None:return
  if want:
   if self.loaded:self.music.unpause()
   else:self.music.play(-1);self.loaded=True
  else:self.music.pause()
  self.playing=want
from render3d import Dance
from context_detect import Words,Scenes
def placements(r,scale):
 x,y,u,v=r;w=u-x;h=v-y
 if w<=0 or h<=0:return
 nx=min(7,max(1,math.ceil(w/max(105,h*1.14))))
 ny=min(4,max(1,math.ceil(h/max(310,w*2.8))))
 if max(w,h)>740:
  nx=max(nx,math.ceil(w/500));ny=max(ny,math.ceil(h/650))
 size=round(max(155,w/nx*4.55,h/ny*2.75)*scale)
 for i in range(nx):
  for j in range(ny):
   cx=x+(i+.5)*w/nx;cy=y+(j+.5)*h/ny
   yield QRect(round(cx-size/2),round(cy-size/2),size,size)
from motion import Follow
import dxcam
import queue
class Sprite(QWidget):
 def __init__(self):
  super().__init__(None,Qt.FramelessWindowHint|Qt.Tool|Qt.WindowStaysOnTopHint|Qt.WindowTransparentForInput|Qt.WindowDoesNotAcceptFocus)
  for attr in (Qt.WA_TranslucentBackground,Qt.WA_ShowWithoutActivating,Qt.WA_TransparentForMouseEvents):self.setAttribute(attr)
  self.pic=None;self.excluded=False
 def paintEvent(self,event):
  p=QPainter(self);p.setCompositionMode(QPainter.CompositionMode_Source)
  if self.pic is not None:p.drawImage(0,0,self.pic)
  else:p.fillRect(self.rect(),Qt.transparent)
  p.end()
class Animation(threading.Thread):
 def __init__(self):
  super().__init__(daemon=True);self.sizes=();self.cache={};self.done=False;self.failed=False;self.start()
 def run(self):
  try:
   draw=Dance()
   while not self.done:
    sizes=self.sizes
    if not sizes:time.sleep(.012);continue
    t=clock()
    frame=draw.frame(max(sizes))
    self.cache={s:frame.scaled(s,s,Qt.IgnoreAspectRatio,Qt.SmoothTransformation) for s in set(sizes)}
    time.sleep(max(.001,.033-(clock()-t)))
  except Exception:
   self.failed=True
   with open('error.log','a',encoding='utf8') as f:traceback.print_exc(file=f)
class Layer:
 def __init__(self):
  self.scale=1.12;self.sprites=[];self.anim=Animation();self.first=None;self.targets=[];self.geometry=(0,0,2560,1600)
 def setGeometry(self,*args):self.geometry=args
 def width(self):return self.geometry[2]
 def height(self):return self.geometry[3]
 def isVisible(self):return bool(self.targets)
 def hide(self):
  self.targets=[];self.anim.sizes=()
  for sp in self.sprites:sp.hide()
 def close(self):
  self.hide();self.anim.done=True;self.anim.join(2)
  for sp in self.sprites:sp.close()
 def present(self,rects):
  self.targets=rects;lx,ly,w,h=self.geometry
  boxes=[]
  for r in rects:
   for box in placements(r,self.scale):
    size=min(2048,max(160,round(box.width()/32)*32))
    x,y=box.center().x(),box.center().y()
    if any(abs(x-a)+abs(y-b)<.095*min(size,c) for a,b,c in boxes):continue
    boxes.append((x,y,size))
  # Assign windows to the closest previous screen location, not detection order.
  boxes=boxes[:30]
  free=set(range(len(self.sprites)))
  matched=[]
  for x,y,size in boxes:
   if free:
    j=min(free,key=lambda i:abs(self.sprites[i].x()+self.sprites[i].width()/2-lx-x)+abs(self.sprites[i].y()+self.sprites[i].height()/2-ly-y)+.2*abs(self.sprites[i].width()-size))
    free.remove(j);sp=self.sprites[j]
    if sp.isVisible():
     ox=sp.x()+sp.width()//2-lx;oy=sp.y()+sp.height()//2-ly
     if abs(ox-x)<=2 and abs(oy-y)<=2:x,y=ox,oy
     if abs(sp.width()-size)<max(35,sp.width()*.145):size=sp.width()
   else:sp=Sprite()
   matched.append((sp,(x,y,size)))
  self.sprites=[sp for sp,box in matched]+[self.sprites[j] for j in sorted(free)]
  boxes=[box for sp,box in matched]
  self.anim.sizes=tuple(sorted(set(s for _,_,s in boxes)))
  pics=self.anim.cache
  while len(self.sprites)<len(boxes):self.sprites.append(Sprite())
  for sp in self.sprites[len(boxes):]:
   if sp.isVisible():sp.hide()
  for sp,(x,y,size) in zip(self.sprites,boxes):
   pic=pics.get(size)
   if pic is None:
    if sp.pic is not None and sp.isVisible():pic=sp.pic
    else:pic=self.first.scaled(size,size,Qt.IgnoreAspectRatio,Qt.FastTransformation)
   size=pic.width()
   xx=lx+x-size//2;yy=ly+y-size//2
   if sp.width()!=size or sp.height()!=size:sp.setGeometry(xx,yy,size,size)
   elif sp.x()!=xx or sp.y()!=yy:sp.move(xx,yy)
   if not sp.isVisible():
    sp.pic=pic;sp.show();sp.excluded=bool(user.SetWindowDisplayAffinity(int(sp.winId()),0x11))
   if sp.pic is not pic:sp.pic=pic;sp.update()
class OCR(threading.Thread):
 def __init__(self,sink):
  super().__init__(daemon=True);self.sink=sink;self.err=False;self.done=False;self.pending=None;self.start()
 def run(self):
  try:
   o=Words();previous=None;lastfull=0;prev_ep=-1
   while not self.done:
    packet=self.pending
    if packet is None:time.sleep(.002);continue
    self.pending=None
    ep,raw,g,scale,stamp=packet
    # Fast path for new text in a small changed area. Still rescan full page periodically.
    quick=False
    if previous is not None and ep==prev_ep:
     delta=cv.absdiff(g,previous)
     x,y,w,h=cv.boundingRect(cv.threshold(delta,23,255,cv.THRESH_BINARY)[1])
     if cv.countNonZero(cv.threshold(delta,23,255,cv.THRESH_BINARY)[1])<12 and clock()-lastfull<1.5:continue
     if w>=6 and h>=4 and 0<w*h<.22*g.size:
      l=max(0,int((x-45)/scale));t=max(0,int((y-21)/scale))
      roi=raw[t:int((y+h+21)/scale),l:int((x+w+45)/scale)]
      if min(roi.shape[:2])>=32:
       rects=o.detect(cv.cvtColor(roi,cv.COLOR_BGRA2BGR))
       self.sink.put((ep,stamp,g,[((x+l)*scale,(y+t)*scale,(u+l)*scale,(v+t)*scale) for x,y,u,v in rects]))
       quick=True
    previous=g;prev_ep=ep
    if quick and clock()-lastfull<.7:continue
    if not quick and cv.meanStdDev(g)[1][0,0]<1.0:continue
    lastfull=clock()
    rects=o.detect(cv.cvtColor(raw,cv.COLOR_BGRA2BGR))
    self.sink.put((ep,stamp,g,[tuple(a*scale for a in r) for r in rects]))
  except Exception:
   self.err=True
   with open('error.log','a',encoding='utf8') as f:traceback.print_exc(file=f)
class LegWorker(threading.Thread):
 def __init__(self,sink):
  super().__init__(daemon=True);self.sink=sink;self.done=False;self.err=False;self.pending=None;self.last=[];self.start()
 def run(self):
  try:
   from leg_detect import Legs
   net=Legs()
   while not self.done:
    packet=self.pending
    if packet is None:time.sleep(.003);continue
    self.pending=None
    cfg,img,g,stamp=packet
    rects=net.detect(img,cfg[-1])
    ratio=g.shape[1]/img.shape[1]
    self.last=rects
    if rects:self.sink.put((cfg[0],stamp,g,[tuple(a*ratio for a in r) for r in rects]))
  except Exception:
   self.err=True
   with open('error.log','a',encoding='utf8') as f:traceback.print_exc(file=f)
class Infer(threading.Thread):
 def __init__(self,w):
  super().__init__(daemon=True);self.w=w;self.done=False;self.err=False;self.pending=None;self.ready=False;self.latency=0;self.start()
 def run(self):
  w=self.w
  try:
   try:model=Engine(True)
   except Exception:model=Engine(False)
   try:vision=Scenes()
   except Exception:self.err=True
   self.ready=True;w.message.emit('就绪  ·  '+('DirectML' if model.gpu else 'CPU'))
   lastvision=0
   while not self.done:
    packet=self.pending
    if packet is None:time.sleep(.002);continue
    self.pending=None
    cfg,small,g,stamp=packet
    epoch,mon,th,gore,adult,words,politics,sens=cfg
    t=clock()
    img=cv.cvtColor(small,cv.COLOR_BGRA2BGR)
    ratio=g.shape[1]/img.shape[1]
    def send(hits):
     if hits:w.sink.put((epoch,stamp,g,[tuple(a*ratio for a in r) for r in hits]))
    if adult or gore:
     hits=model.detect(img,th,gore,adult,send)
     send(hits)
    if (politics or adult) and not self.err and clock()-lastvision>.075:
     try:
      extra=vision.detect(img,sens)
      if politics:send(extra)
      if adult:send(vision.body)
      lastvision=clock()
     except Exception:self.err=True
    self.latency=(clock()-t)*1000
  except Exception:
   with open('error.log','a',encoding='utf8') as f:traceback.print_exc(file=f)
   w.message.emit('识别异常，请检查 error.log');w.quitflag=True
class HalfCapture:
 # Downsample the mapped desktop before leaving the DXGI map/unmap scope.
 def __init__(self):
  from dxcam.processor.cv2_processor import Cv2Processor
  self.converter=Cv2Processor('BGRA')
 def process(self,rect,width,height,region,rotation_angle):
  img=self.converter._prepare_image(rect,width,height,region,rotation_angle)
  return cv.resize(img,(img.shape[1]//2,img.shape[0]//2),interpolation=cv.INTER_LINEAR)
class Worker(QThread):
 message=Signal(str)
 def __init__(self):
  super().__init__();self.cfg=None;self.quitflag=False;self.sink=queue.SimpleQueue()
  self.legs=LegWorker(self.sink);self.ocr=OCR(self.sink);self.infer=Infer(self);self.live=(-1,[],0.);self.hold=.20
  self.stats='等待首帧';self.samples=0;self.fresh=0;self.moves=0;self.source='';self.pushed=0
 def run(self):
  sys.setswitchinterval(.001)
  C.windll.kernel32.SetThreadPriority(C.windll.kernel32.GetCurrentThread(),1)
  cam=None;grab=None;lastmon=None;epoch=-1
  try:
   while not self.quitflag:
    settings=self.cfg
    if settings is None:
     self.legs.pending=self.infer.pending=self.ocr.pending=None
     if cam is not None:cam.release();cam=None
     if grab is not None:grab.close();grab=None
     lastmon=None;raw=g=small=tracker=aigray=ocrgray=None;self.msleep(20);continue
    ep,mon,th,gore,adult,words,politics,sens=settings
    if lastmon!=mon:
     if cam is not None:cam.release();cam=None
     if grab is not None:grab.close();grab=None
     W,H=mon['width'],mon['height'];lastmon=mon
     try:
      if mon['left'] or mon['top']:raise RuntimeError('secondary')
      cam=dxcam.create(output_color='BGRA',max_buffer_len=2)
      if (cam.width,cam.height)!=(W,H):raise RuntimeError('geometry')
      if W>=2400 and W%2==0 and H%2==0:cam._processor=HalfCapture()
      self.source='DXGI'
     except Exception:
      if cam is not None:cam.release();cam=None
      grab=mss.MSS();self.source='GDI'
     s=min(1,640/W);dims=(round(W*s),round(H*s));sz=(min(W,1024),round(H*min(1,1024/W)))
    if epoch!=ep:
     epoch=ep;tracker=Follow();mark=deadline=clock();g=None;raw=None;aigray=ocrgray=None;lastai=lastocr=0;frames=0;cost=0;count=0;lastimg=0
    now=clock()
    if now<deadline:time.sleep(deadline-now)
    start=clock();deadline=max(deadline+.0048,start+.001)
    try:new=cam.grab_view() if cam is not None else np.asarray(grab.grab(mon))
    except Exception:
     if cam is None:raise
     cam.release();cam=None;grab=mss.MSS();self.source='GDI';continue
    if new is not None:
     raw=new;stamp=clock();self.fresh+=1;frames+=1
     # DXGI maps the buffer only until the following grab.
     scaled=cv.resize(raw,dims,interpolation=cv.INTER_LINEAR)
     g=cv.cvtColor(scaled,cv.COLOR_BGRA2GRAY)
     t=clock();tracker.step(g,t,self.hold);cost+=clock()-t;count+=1
     if tracker.items:self.moves+=1
     lastimg=t
    if g is None:continue
    now=clock()
    if (gore or adult or politics) and now-lastai>(.014 if g is not aigray else .105):
     small=cv.resize(raw,sz,interpolation=cv.INTER_LINEAR)
     if adult:self.legs.pending=(settings,small,g,now)
     self.infer.pending=(settings,small,g,now);lastai=now;aigray=g
    if words and now-lastocr>(.055 if g is not ocrgray else .55):
     self.ocr.pending=(epoch,raw.copy(),g,dims[0]/raw.shape[1],now);lastocr=now;ocrgray=g
    while not self.sink.empty():
     oid,ts,gray,rects=self.sink.get()
     if oid==epoch and clock()-ts<.75:tracker.update(rects,gray,clock(),ts)
    if new is None and tracker.items and now-lastimg>.012:
     tracker.step(g,now,self.hold);lastimg=now
    self.live=(epoch,tracker.boxes(s),clock());self.samples+=1
    if now-mark>.65:
     self.stats='%s  ·  新帧 %d Hz  ·  跟踪 %.2f ms  ·  AI %.0f ms'%(self.source,round(frames/(now-mark)),cost*1000/max(1,count),self.infer.latency)
     mark=now;frames=count=0;cost=0
  except Exception:
   with open('error.log','a',encoding='utf8') as f:traceback.print_exc(file=f)
   self.message.emit('跟踪异常，请检查 error.log')
  finally:
   if cam is not None:cam.release()
   if grab is not None:grab.close()
   self.legs.done=self.ocr.done=self.infer.done=True

class Panel(QWidget):
 def __init__(self):
  super().__init__()
  self.setWindowTitle('我真的特别爱你');self.setFixedWidth(492);self.setWindowIcon(QIcon('raccoon.ico'))
  self.setStyleSheet("""
  QWidget {background:#f6f6fa;color:#262636;font:15px "Microsoft YaHei UI"}
  QWidget#card{background:#ffffff;border:1px solid #e6e6ee;border-radius:16px}
  QLabel,QCheckBox{background:transparent}
  QLabel#section{font-size:16px;font-weight:600}
  QLabel#hint{font-size:13px;color:#65647b}
  QLabel#value{font-size:14px;color:#675b91;font-weight:600}
  QLabel#state{font-size:13px;font-weight:600;background:#eeebfb;color:#63529f;border-radius:12px;padding:5px 12px}
  QComboBox {border:1px solid #dedde9;border-radius:10px;padding:9px 14px;background:white;min-width:192px}
  QComboBox::drop-down {border:0;width:28px}
  QComboBox::down-arrow {image:url(down.png);width:12px;height:8px}
  QPushButton {border:1px solid #dfdfea;border-radius:12px;background:white;padding:12px 16px;color:#36334b;font-weight:600}
  QPushButton:hover {background:#efedff}
  QPushButton#main {background:#6652cd;color:white;border:1px solid #6652cd}
  QPushButton#main:hover {background:#5640bf}
  QPushButton#main:disabled {background:#aaa2d7;border-color:#aaa2d7}
  QPushButton#edit {padding:4px 0;color:#6452c6;font-size:13px;border:0;background:transparent}
  QPushButton#edit:hover {color:#453289}
  QCheckBox {spacing:9px;padding:5px 0}
  QCheckBox::indicator {width:19px;height:19px;border:1px solid #d6d5e2;border-radius:6px;background:#fafaff}
  QCheckBox::indicator:checked {image:url(check.png);background:#6855ce;border-color:#6855ce}
  QSlider{background:transparent} QSlider::groove:horizontal{height:5px;background:#eae9f0;border-radius:2px}
  QSlider::sub-page:horizontal{background:#8070db;border-radius:2px}
  QSlider::handle:horizontal{background:#6552cc;border:2px solid #fff;margin:-7px 0;width:15px;border-radius:9px}
  """)
  self.layer=Layer();self.layer.first=Dance().frame();self.song=Song()
  self.boxes=[];self.active=False;self.demo=0;self.epoch=0;self.last=0
  with mss.MSS() as g:self.mons=[{k:m[k] for k in ('left','top','width','height')} for m in g.monitors[1:]]
  v=QVBoxLayout(self);v.setContentsMargins(22,20,22,21);v.setSpacing(15)
  def label(text,name='hint'):
   q=QLabel(text);q.setObjectName(name);return q
  def row(container):
   l=QHBoxLayout();l.setSpacing(12);container.addLayout(l);return l
  def card():
   box=QWidget();box.setObjectName('card');lay=QVBoxLayout(box);lay.setContentsMargins(19,14,19,15);lay.setSpacing(12);v.addWidget(box);return lay
  top=row(v);self.state=label('准备中','state');top.addWidget(self.state);top.addStretch()
  self.screens=QComboBox()
  for i,m in enumerate(self.mons):self.screens.addItem('显示器 %d     %d × %d'%(i+1,m['width'],m['height']))
  top.addWidget(self.screens)
  opts=card();r=row(opts);r.addWidget(label('过滤内容','section'));r.addStretch()
  edit=QPushButton('编辑词库  ›');edit.setObjectName('edit');edit.clicked.connect(lambda:os.startfile(os.path.abspath('keywords.txt')));r.addWidget(edit)
  self.blood=QCheckBox('血腥画面');self.adult=QCheckBox('裸露与腿部');self.words=QCheckBox('敏感文字');self.scenes=QCheckBox('敏感画面')
  self.adult.setToolTip("重点识别：裸腿、丝袜腿、裸足、丝袜脚、胸部、阴部（含阴茎和外阴）")
  for pair in [(self.blood,self.adult),(self.words,self.scenes)]:
   r=row(opts)
   for c in pair:c.setChecked(True);r.addWidget(c,1)
  cfg=card();cfg.addWidget(label('效果设置','section'));cfg.setSpacing(17)
  def slider(name,lo,hi,x,unit='%'):
   r=row(cfg);q=QLabel(name);q.setFixedWidth(78);r.addWidget(q)
   s=QSlider(Qt.Horizontal);s.setRange(lo,hi);s.setValue(x);r.addWidget(s)
   val=label('','value');val.setFixedWidth(72);val.setAlignment(Qt.AlignRight|Qt.AlignVCenter);r.addWidget(val)
   def setval(k):val.setText(str(k)+'%' if unit=='%' else '%d ms'%(k*10))
   setval(x);s.valueChanged.connect(setval);return s
  self.sense=slider('灵敏度',10,98,82);self.sizebar=slider('动画大小',60,190,112);self.delay=slider('丢失延时',4,100,20,'ms');self.vol=slider('音乐音量',0,100,45)
  self.sizebar.valueChanged.connect(lambda x:setattr(self.layer,'scale',x/100))
  if self.song.music:self.vol.valueChanged.connect(lambda x:self.song.music.set_volume(x/100))
  else:self.vol.setEnabled(False);cfg.addWidget(label('未连接音频设备'))
  self.status=label('正在准备本地模型…');self.status.setAlignment(Qt.AlignCenter);v.addWidget(self.status)
  r=row(v);self.test=QPushButton('预览效果');self.test.clicked.connect(self.preview);r.addWidget(self.test,2)
  self.btn=QPushButton('开启过滤');self.btn.setObjectName('main');self.btn.clicked.connect(self.toggle);r.addWidget(self.btn,3)
  for c in (self.btn,self.test,edit,self.screens,self.blood,self.adult,self.words,self.scenes):c.setCursor(Qt.PointingHandCursor)
  self.worker=Worker();self.worker.message.connect(self.message)
  self.worker.hold=.20;self.delay.valueChanged.connect(lambda x:setattr(self.worker,'hold',x/100))
  self.ready=False;self.btn.setEnabled(False);self.worker.start()
  for item in (self.blood,self.adult,self.words,self.scenes):item.toggled.connect(self.reconfigure)
  self.sense.valueChanged.connect(self.reconfigure)
  self.timer=QTimer(self);self.timer.setTimerType(Qt.PreciseTimer);self.timer.timeout.connect(self.tick);self.timer.start(5)
 def showEvent(self,event):
  super().showEvent(event)
  user.SetWindowDisplayAffinity(int(self.winId()),0x11)
 def message(self,s):
  self.ready='就绪' in s;self.btn.setEnabled(self.ready)
  if not self.ready and self.active:self.toggle()
  self.state.setText('未开启' if self.ready else '异常')
  self.status.setText('仅在本机处理，开启后可最小化窗口' if self.ready else s)
 def monitor(self):
  m=self.mons[self.screens.currentIndex()];self.layer.setGeometry(m['left'],m['top'],m['width'],m['height']);return m
 def clear(self):
  self.boxes=[];self.layer.hide();self.song.toggle(False)
 def reconfigure(self,*args):
  self.epoch+=1;self.worker.cfg=None;self.clear()
  if self.active:
   if not(self.blood.isChecked() or self.adult.isChecked() or self.words.isChecked() or self.scenes.isChecked()):
    self.clear();self.status.setText('请选择至少一类内容');return
   self.worker.cfg=(self.epoch,self.monitor(),.93-self.sense.value()*.006,self.blood.isChecked(),self.adult.isChecked(),self.words.isChecked(),self.scenes.isChecked(),self.sense.value())
 def toggle(self):
  self.demo=0;self.active=not self.active;self.clear()
  self.screens.setEnabled(not self.active);self.test.setEnabled(not self.active);self.test.setText('预览效果')
  self.btn.setText('暂停过滤' if self.active else '开启过滤')
  self.state.setText('过滤中' if self.active else '已暂停')
  self.status.setText('正在检测…' if self.active else '已暂停  ·  未采集屏幕')
  self.reconfigure()
 def preview(self):
  if self.demo:self.demo=0;self.test.setText('预览效果');self.clear();self.screens.setEnabled(True);return
  self.monitor();self.demo=clock()+8;self.screens.setEnabled(False);self.test.setText('停止预览');self.tick()
 def tick(self):
  if self.layer.anim.failed:
   self.status.setText('渲染线程异常，请重启');self.clear();return
  if self.active:
   epoch,boxes,ts=self.worker.live
   if epoch==self.epoch:self.boxes=boxes if clock()-ts<.55 else []
   if clock()-self.last>.38 and self.worker.cfg:
    self.last=clock()
    self.status.setText(('部分识别异常' if self.worker.legs.err or self.worker.ocr.err or self.worker.infer.err else '正在检测所选屏幕')+'  ·  当前 %d 处'%len(self.boxes))
  if self.demo:
   if clock()>self.demo:self.preview();return
   w,h=self.layer.width(),self.layer.height()
   self.boxes=[(int(w*x),int(h*y),int(w*x+h*d*.72),int(h*(y+d))) for x,y,d in [(.12,.32,.119),(.79,.21,.075),(.68,.63,.096)]]
  want=bool(self.boxes)
  self.song.toggle(want)
  if want:self.layer.present(self.boxes)
  elif self.layer.isVisible():self.layer.hide()
 def closeEvent(self,e):
  self.worker.quitflag=True;self.worker.cfg=None;self.timer.stop();self.clear();self.layer.close();self.worker.wait()
  self.worker.legs.join();self.worker.infer.join();self.worker.ocr.join();pygame.mixer.quit();e.accept()
if __name__=='__main__':
 C.windll.shell32.SetCurrentProcessExplicitAppUserModelID('LoveYou.9920184.Desktop')
 sys.excepthook=fail
 k=C.windll.kernel32;k.CreateMutexW.restype=C.c_void_p
 mutex=k.CreateMutexW(None,False,'Local\\RaccoonGuard_single_v1')
 if k.GetLastError()==183:user.MessageBoxW(None,'我真的特别爱你已经打开，请从任务栏切换。','我真的特别爱你',64);sys.exit(0)
 app=QApplication(sys.argv);app.setOrganizationName("9920184");app.setApplicationName('我真的特别爱你');app.setWindowIcon(QIcon('raccoon.ico'));main=Panel();main.show();sys.exit(app.exec())





