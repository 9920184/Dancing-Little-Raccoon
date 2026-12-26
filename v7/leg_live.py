import os,sys
sys.path.insert(0,os.getcwd())
from guard import *
from PySide6.QtCore import QEventLoop
app=QApplication([])
def wait(ms):
 loop=QEventLoop();QTimer.singleShot(ms,loop.quit);loop.exec()
p=Panel();p.vol.setValue(0);p.words.setChecked(False);p.blood.setChecked(False);p.scenes.setChecked(False)
back=QLabel();back.setStyleSheet('background:#222');back.setWindowFlags(Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
back.setGeometry(0,0,2560,1600);back.setAlignment(Qt.AlignCenter);back.show()
wait(2400);print('ready',p.ready);p.toggle();wait(400)
back.setPixmap(QPixmap('../legs/pose.jpg').scaledToWidth(1500))
wait(950)
print('legs',p.worker.legs.last,'boxes',p.boxes,'sprites',sum(s.isVisible() and s.pic is not None for s in p.layer.sprites),'playing',p.song.playing)
back.clear();wait(500);print('after',p.boxes,p.song.playing)
p.toggle();p.close();back.close()
