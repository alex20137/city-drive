import sys, os, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, lib as t, cars, finish
try: import others
except ImportError: others = None
A = sys.argv[sys.argv.index('--') + 1:]
if 'tex' in A: import plates; bpy.ops.wm.read_factory_settings(use_empty=True); finish.palette_pictures(); plates.pictures(); print('PICTURES'); A.remove('tex')
for n in A:
    try:
        bpy.ops.wm.read_factory_settings(use_empty=True); t.LENS.clear(); s = time.time(); t.PAINT = None
        if n in cars.CARS: c = cars.CARS[n]; t.car(c); L, W = c['L'], c['W']
        else: L, W = others.MADE[n]()
        print('   shape %.1f s' % (time.time() - s)); finish.finish(n, L, W)
    except Exception as e: import traceback; traceback.print_exc(); print('FAILED', n, e, flush=True)
