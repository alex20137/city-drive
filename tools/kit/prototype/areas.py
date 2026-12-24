"""The areas this part works on, for the prototype and as input for the C++ assembler."""
import json, os, assign as A
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),*['..']*4,'data',''); Q=os.environ.get('KIT_AREAS','.')+'/'   # KIT_AREAS: where look/cut.py put the two larger areas
O=dict(bucuresti=dict(o=(44.4466,26.0975),centre=(44.4355,26.1025)),milano=dict(o=(45.4518,9.2027),centre=(45.4642,9.1900)))
F={'bucuresti':(P+'osm_bucuresti_raw.json','bucuresti',360),'milano':(P+'osm_milano_raw.json','milano',430),'dorobanti':(Q+'buc_dorobanti.json','bucuresti',9999),'romana':(Q+'mil_romana.json','milano',9999)}
def city(key):
    f,name,R=F[key]; A.CITY[name]=dict(O[name],R=R,E=json.load(open(f))['elements']); return name,A.city(name)
