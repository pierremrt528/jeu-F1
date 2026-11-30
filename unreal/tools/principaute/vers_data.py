"""points.json -> js/data.js (entrée principaute : points, start, tunnel)"""
import json, re
P=json.load(open('points.json')); f='../../../js/data.js'; s=open(f).read()
i=s.find("id: 'principaute'"); j=s.find('\n  },',i)
b=s[i:j]
b=re.sub(r"tunnel: \[\[.*?\]\],",'tunnel: '+json.dumps(P['tunnel'],separators=(', ',', '))+',',b,count=1)
b=re.sub(r"start: \[.*?\],",'start: '+json.dumps(P['start'],separators=(', ',', '))+',',b,count=1)
b=re.sub(r"points: \[\[.*?\]\],",'points: '+json.dumps(P['points'],separators=(',',','))+',',b,count=1,flags=re.S)
s=s[:i]+b+s[j:]
s=re.sub(r"(// vrai tracé du circuit de la Principauté \(exception voulue par le joueur\) : )\d+ points",r"\g<1>%d points"%len(P['points']),s)
open(f,'w').write(s); print('data.js mis à jour',len(P['points']),'points')
