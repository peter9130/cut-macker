import os, sys, time
os.environ["QT_QPA_PLATFORM"]="offscreen"
os.environ["QT_SCALE_FACTOR"]=sys.argv[1] if len(sys.argv)>1 else "2"
sys.path.insert(0,"/Volumes/asd/cut-macker")
from cutmacker.app import build_application
app,win,args=build_application(["--size","1920x1080","--ui-scale","1.12"])
win.show(); win.resize(1920,1080); app.processEvents()
vp=win.viewport; vp._anim_timer.stop()
cam=vp.camera
for i in range(6):
    cam.yaw = -20 + i*2
    vp.view_cube.refresh(); vp.update(); app.processEvents()
    t=time.time(); pm=win.grab(); g=time.time()-t
    t=time.time(); pm.save("/tmp/probe4k.jpg","JPEG",quality=90); s=time.time()-t
    print(i, pm.size(), "grab %.3f save %.3f"%(g,s))
