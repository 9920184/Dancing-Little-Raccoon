from pathlib import Path
import zipfile
with zipfile.ZipFile('single7/app.zip','w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
 def add(p):
  if p.is_file() and not set(p.parts)&{'__pycache__','tests','test','examples','include'} and p.suffix not in ['.pyc','.pyi','.lib','.h']:
   z.write(p)
 for p in Path('python').iterdir():add(p)
 for p in Path('runtime/PySide6').glob('msvcp*.dll'):z.write(p,'python/'+p.name)
 for p in Path('runtime').iterdir():
  if p.name.startswith(('PyQt','pyqt','tokenizers','bin','PySide6','rapidocr_','nudenet','moderngl-stubs')):continue
  if p.is_dir():
   for f in p.rglob('*'):add(f)
  else:add(p)
 for pat in ['*.py','Qt6Core.dll','Qt6Gui.dll','Qt6Widgets.dll','QtCore.pyd','QtGui.pyd','QtWidgets.pyd','pyside6.abi3.dll','plugins/platforms/qwindows.dll','plugins/imageformats/*.dll','plugins/styles/*.dll','opengl32sw.dll']:
  for f in Path('runtime/PySide6').glob(pat):add(f)
 for p in Path('runtime/rapidocr_onnxruntime/models').glob('*.onnx'):add(p)
 for p in ['runtime/nudenet/320n.onnx','safety.onnx','classifier-LICENSE.txt','SwiftFormer-LICENSE.txt']:add(Path(p))
 for pat in ['legs.onnx','leg_detect.py','engine.py','motion.py','render3d.py','raccoon.ico','down.png','check.png','Seq*.png','song.wav','rocket.npz','prompts.npy','vision_model_fp16.onnx','keywords.txt']:
  for f in Path('v7').glob(pat):add(f)
 for name in ('guard.py','context_detect.py'):
  s=Path('v7',name).read_text(encoding='utf8').replace("'keywords.txt'","os.environ['LOVE_KEYWORDS']")
  z.writestr('v7/'+name,s)
 z.writestr('v7/start.py',Path('single7/start.py').read_bytes())
 print(len(z.filelist),sum(i.file_size for i in z.filelist))

