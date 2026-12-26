import os,sys,runpy,traceback
sys.path.insert(0,os.getcwd())
try:
 if '--check' not in sys.argv:
  runpy.run_path('guard.py',run_name='__main__')
 else:
  from guard import *
  app=QApplication([])
  img=np.zeros((360,640,3),np.uint8)
  from leg_detect import Legs
  assert not Legs().detect(img)
  print('Leg segmentation OK')
  model=Engine(True)
  print('Detection',model.gpu,model.detect(img,.438))
  s=Scenes();print('Vision',s.detect(img,82),s.body)
  print('OCR',Words().detect(img))
  song=Song();assert song.music is not None
  song.music.set_volume(0);song.toggle(True);assert song.music.get_busy();song.toggle(False)
  frame=Dance().frame(384)
  assert not frame.isNull() and not QIcon('raccoon.ico').isNull()
  print('Audio and 3D OK',frame.size())
  pygame.mixer.quit()
except Exception:
 traceback.print_exc()
 sys.exit(1)

