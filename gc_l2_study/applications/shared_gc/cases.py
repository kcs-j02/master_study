ct=['wh','tm','tl']
others=['mt','mx','lm','qw']
sets={'q':[144,112],'r':[104,96,56],'s':[88,48,80,40],'t':[80,24,40,64,48],
      'u':[208,48],'v':[160,56,40],'w':[136,56,32,32],'x':[128,40,32,24,32]}
groups=[]
for tag in ct+others:
    for batch in (['qrst','uvwx'] if tag in ct else ['qrst']):
        groups.append([f'{tag}_{s}{i}' for s in batch for i in range(len(sets[s]))])
def split(job):
    r=sets[job[3]]
    i=int(job[4])
    return r[-i:]+r[:-i]
