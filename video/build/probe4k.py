import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
sys.path.insert(0,"/Volumes/asd/cut-macker")
from cutmacker import theme
theme.set_ui_scale=lambda s: setattr(theme, "_UI_SCALE", float(s))
from cutmacker.app import build_application
app,win,args=build_application(["--size","3840x2160","--ui-scale","2.24"])
win.resize(3840,2160)
win.show(); app.processEvents()
vp=win.viewport
for i in range(3):
    t=time.time(); pm=win.grab(); print("grab",i,pm.size(),round(time.time()-t,3))
pm.save("video/build/probe/4k_test.jpg","JPEG",quality=90)
print("viewport",vp.width(),vp.height(),"scale",theme.ui_scale())
