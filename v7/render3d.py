import moderngl as gl,glob,numpy as np,cv2,time
from PySide6.QtGui import QImage
class Dance:
 def __init__(self):
  data=np.load('rocket.npz');self.poses=data['pose'];self.center=data['anchor'];self.phase=0.;self.last=0
  ctx=self.ctx=gl.create_standalone_context(require=330)
  pr=self.pr=ctx.program(vertex_shader="""#version 330
  in vec3 pos,normal; in vec2 uv;in float slot;in vec4 ids,weight;
  uniform mat4 bone[69];uniform vec3 anchor;
  out vec3 N;out vec2 tex;out float material;
  void main(){
    mat4 m=bone[int(ids.x)]*weight.x+bone[int(ids.y)]*weight.y+bone[int(ids.z)]*weight.z+bone[int(ids.w)]*weight.w;
    vec3 p=(m*vec4(pos,1.)).xyz-anchor;
    float z=1.-p.x*.235;
    gl_Position=vec4(p.y*1.34,(-p.z+p.x*.13)*1.34,-p.x,z);
    N=mat3(m)*normal;tex=vec2(uv.x,1.-uv.y);material=slot;
  }""",fragment_shader="""#version 330
  uniform sampler2D face,body;in vec3 N;in vec2 tex;in float material;out vec4 color;
  void main(){
    vec3 base=material>.5?texture(body,tex).rgb:texture(face,tex).rgb;
    vec3 n=normalize(N);
    float key=max(0.,dot(n,normalize(vec3(.76,-.43,.64))));
    float rim=pow(1.-abs(n.x),3.)*max(0.,n.z);
    float shine=pow(max(0.,dot(n,normalize(vec3(1.,-.23,.35)))),26.);
    vec3 result=base*(1.01+.24*key)+vec3(.029,.022,.020)+.085*rim+.046*shine;
    color=vec4(result,1.);
  }""")
  self.mesh=ctx.buffer(data['mesh'].tobytes())
  self.vao=ctx.vertex_array(pr,[(self.mesh,'3f 3f 2f 1f 4f 4f','pos','normal','uv','slot','ids','weight')])
  self.textures=[]
  for i,name in enumerate(('Face','Body')):
   im=cv2.cvtColor(cv2.imread(glob.glob('*_'+name+'_C.png')[0]),cv2.COLOR_BGR2RGB)
   t=ctx.texture((im.shape[1],im.shape[0]),3,im.tobytes());t.build_mipmaps();t.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR);t.anisotropy=8;t.use(i)
   self.textures.append(t);pr[name.lower()].value=i
  self.res=0
 def frame(self,size=720):
  now=time.perf_counter();dt=now-self.last;self.last=now
  self.phase=(self.phase+min(dt,.08)*29.97)%len(self.poses)
  i=int(self.phase);n=768 if size<=768 else 1280 if size<=1280 else 1792
  ctx=self.ctx
  if self.res!=n:
   if self.res:
    for o in [self.fbo,self.dest,self.color,self.depth,self.resolve]:o.release()
   self.color=ctx.renderbuffer((n,n),4,samples=4);self.depth=ctx.depth_renderbuffer((n,n),samples=4)
   self.fbo=ctx.framebuffer([self.color],self.depth);self.resolve=ctx.renderbuffer((n,n),4);self.dest=ctx.framebuffer([self.resolve]);self.res=n
  self.fbo.use();ctx.enable_only(gl.DEPTH_TEST);self.fbo.clear(0,0,0,0,depth=1)
  self.pr['bone'].write(self.poses[i].tobytes());self.pr['anchor'].value=tuple(self.center[i])
  self.vao.render();ctx.copy_framebuffer(self.dest,self.fbo)
  buf=self.dest.read(components=4,alignment=1)
  return QImage(buf,n,n,4*n,QImage.Format_RGBA8888_Premultiplied).copy()
