import os, sys, time, math
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, "/Volumes/asd/cut-macker")
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer, QPoint, Qt
from PyQt6.QtTest import QTest
from cutmacker.app import build_application
from cutmacker.geometry import Scene, build_sample_scene

app, win, args = build_application(["--size", "1920x1080", "--ui-scale", "1.0"])
win.resize(1920, 1080)
win.show()
app.processEvents()
vp = win.viewport
vp._anim_timer.stop()
t0=time.time()
for i in range(3):
    pm = win.grab()
    print("grab", i, pm.size(), round(time.time()-t0,3))
pm.save("video/build/probe/hero.png")
# orbit
vp.camera.yaw = -20.0
vp.camera.pitch = 14.0
vp.camera.distance = 700
vp.fit_view(animate=False)
app.processEvents()
win.grab().save("video/build/probe/hero2.png")
print("viewport", vp.width(), vp.height(), "cam", vp.camera.yaw, vp.camera.pitch, vp.camera.distance)
