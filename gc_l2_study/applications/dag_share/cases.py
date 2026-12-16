ct=['wh','tm','tl']
others=['mt','mx','lm','qw']
original='abcdefghijklmnop'
reverse='bcdeghijklmnop'
assert set(reverse)==set(original)-set('af')
groups=[]
for tag in ct+others:
    groups.append([tag+'_'+s for s in original[:8]])
    if tag in ct:
        groups.append([tag+'_'+s for s in original[8:]])
        groups.append([tag+'_'+s+'r' for s in reverse])
