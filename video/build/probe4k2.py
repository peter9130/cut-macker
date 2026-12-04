import os, sys, time
os.environ["QT_QPA_PLATFORM"]="offscreen"
os.environ["QT_SCALE_FACTOR"]="2"
os.environ["QT_ENABLE_HIGHDPI_SCALING"]="1"
sys.path.insert(0,"/Volumes/asd/cut-macker")
from cutmacker.app import build_application
app,win,args=build_application(["--size","1920x1080","--ui-scale","1.12"])
print("dpr",app.devicePixelRatio(), "win",win.size())
win.show()
win.resize(1920,1080); app.processEvents()
t=time.time(); pm=win.grab(); print("grab",pm.size(),pm.devicePixelRatio(),round(time.time()-t,3))
pm.save("video/build/probe/4k_dpr.jpg","JPEG",quality=90)
print("vp",win.viewport.size())
