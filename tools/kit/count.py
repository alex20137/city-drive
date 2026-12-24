import sys; sys.dont_write_bytecode=True
import kit_parts as K, os, re; HERE=os.path.dirname(os.path.abspath(__file__))
B={m[0]:(int(m[1]),int(m[2])) for m in re.findall(r'\{"(\w+)", (\d+), (\d+), [\d.]+, [\d.]+\}',open(os.path.join(HERE,'..','..','core','citygen','Buildings.cpp')).read())}
n=t=0
for D in (K.FIRST,K.MORE):
    for k,c in D.items():
        T=[]
        for v in range(c): g=K.make(k,v); T.append(g.triangles())
        n+=c; t+=sum(T); b=B.get(k,(1,12)); print(f"{k:16} budget {b[1]:5} variants {c} of {b[0]}", T, 'OVER' if max(T)>b[1] else '')
print(n,t)
