import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import bpy,sys,numpy as np
for i in range(8):
    im=bpy.data.images.load(ROOT+f'/build/tex/win/c{i}.exr'); im.colorspace_settings.name='Non-Color'; w,h=im.size
    a=np.empty(w*h*4,np.float32); im.pixels.foreach_get(a); np.save(ROOT+f'/build/tex/win/c{i}.npy',a.reshape(h,w,4)[::-1,:,:3])
