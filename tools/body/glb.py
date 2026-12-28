"""Writes meshes as a binary glTF file."""
import json,struct
import numpy as np
def write(path,nodes,materials,shift=(0,0,0)):
    """nodes: [(name, [(material name, Mesh)], extras or None, matrix or None)]; materials: {name: glTF material}. All stand in one node moved by `shift`."""
    names=list(materials);buf=bytearray();views=[];acc=[];meshes=[];out=[]
    def put(a,target,kind,ct,**k):
        while len(buf)%4:buf.append(0)
        views.append(dict(buffer=0,byteOffset=len(buf),byteLength=a.nbytes,target=target));buf.extend(a.tobytes());acc.append(dict(bufferView=len(views)-1,componentType=ct,count=len(a) if kind!='SCALAR' else a.size,type=kind,**k));return len(acc)-1
    for name,prims,*more in nodes:
        ps=[]
        for mat,m in prims:
            if not len(m.F):continue
            P=m.P.astype('<f4');at=dict(POSITION=put(P,34962,'VEC3',5126,min=[float(x) for x in P.min(0)],max=[float(x) for x in P.max(0)]),NORMAL=put(m.N.astype('<f4'),34962,'VEC3',5126))
            if getattr(m,'U',None) is not None:at['TEXCOORD_0']=put(m.U.astype('<f4'),34962,'VEC2',5126)
            ps.append(dict(attributes=at,indices=put(m.F.astype('<u4').reshape(-1),34963,'SCALAR',5125),material=names.index(mat)))
        if ps:
            meshes.append(dict(primitives=ps));n=dict(name=name,mesh=len(meshes)-1)
            if more and more[0]:n['extras']=more[0]
            if len(more)>1 and more[1] is not None:n['matrix']=[float(v) for v in np.asarray(more[1]).T.reshape(-1)]
            out.append(n)
    top=len(out);out.append(dict(name='car',children=list(range(top)),translation=list(shift)))
    j=dict(asset=dict(version='2.0',generator='tools/body'),scene=0,scenes=[dict(nodes=[top])],nodes=out,meshes=meshes,materials=[dict(name=n,**materials[n]) for n in names],accessors=acc,bufferViews=views,buffers=[dict(byteLength=len(buf))])
    t=json.dumps(j,separators=(',',':')).encode();t+=b' '*(-len(t)%4);buf.extend(b'\0'*(-len(buf)%4))
    with open(path,'wb') as h:h.write(struct.pack('<4sII',b'glTF',2,28+len(t)+len(buf))+struct.pack('<I4s',len(t),b'JSON')+t+struct.pack('<I4s',len(buf),b'BIN\0')+bytes(buf))
