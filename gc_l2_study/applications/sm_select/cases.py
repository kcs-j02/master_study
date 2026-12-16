ct=['wh','tm','tl']
others=['mt','mx','lm','qw']
base={'q':[144,112],'r':[104,96,56],'s':[88,48,80,40],'t':[80,24,40,64,48],
      'u':[208,48],'v':[160,56,40],'w':[136,56,32,32],'x':[128,40,32,24,32],
      'z2':[184,72],'z3':[136,80,40],'z4':[104,72,56,24],'z5':[96,56,48,32,24]}
screen='q0 q1 r0 r2 s1 s3 t0 t4 u0 u1 v1 v2 w0 w3 x1 x4'.split()
confirm=[f'z{n}{i}' for n in range(2,6) for i in range(n)]
def split(j):
    r=base[j[3:-1]]
    i=int(j[-1])
    return r[-i:]+r[:-i]
def groups(stage):
    return [[t+'_'+s for s in (screen if stage=='screen' else confirm)] for t in (ct if stage=='screen' else ct+others)]
