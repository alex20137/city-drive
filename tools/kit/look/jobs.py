import json,math,sys
sys.path.insert(0,sys.path[0]); from ways import ways
import os; H=os.path.dirname(os.path.abspath(__file__)); U=os.path.abspath(H+'/../../..'); D=os.environ['KIT_WORK']      # a folder with out/ (kit_build.py), tex/ (kit_textures.py, kit_pictures.py), areas/ (cut.py) and look/ (street lists)
base=dict(kit=D+'/out',tex=D+'/tex',assets=U+'/import/assets',res=[1600,900],samples=64,limit=60,exposure=.35)
def v(x,y,h,side,ahead=45,z=1.27,tz=3.2,lens=24): ex,ey=x+math.sin(h)*side,y-math.cos(h)*side; return dict(eye=[ex,ey,z],target=[ex+math.cos(h)*ahead,ey+math.sin(h)*ahead,tz],lens=lens)
def job(n,**k): json.dump({**base,**k},open(f'{D}/look/{n}.json','w'))
T=[[24,.2,0],[41,3.3,0],[58,-.1,0],[33,-10.,1],[62,-6.6,1]]
open(D+'/look/parts.json','w').write(open(H+'/parts.json').read().replace('$KIT_WORK',D).replace('$UNREAL',U))
job('dorobanti',street=D+'/look/dorobanti.txt',city='bucuresti',parked=.86,trees=.55,sun=[92,36],traffic=[[30,-3.1,0],[44,.1,0],[36,9.3,1],[70,6.2,1],[75,-3.,0]],views=[dict(v(20.7,906.6,-1.228,4.6),out=D+'/look/dorobanti.png')])
job('beller',street=D+'/look/beller.txt',city='bucuresti',parked=.8,trees=.6,sun=[118,40],ways=ways(D+'/areas/buc_dorobanti.json',44.4466,26.0975,-181,1828,400),traffic=[[24,-3.0,0],[43,0,0],[62,-3.,0],[38,3.05,1,'traffic_bus']],views=[dict(v(-181,1828,-1.79,-.2),out=D+'/look/beller.png')])
job('portaromana',street=D+'/look/portaromana.txt',city='milano',sun=[215,52],traffic=[[34,.1,0]],views=[dict(v(-248.3,226.8,-.721+math.pi,1.7),out=D+'/look/portaromana.png')])
