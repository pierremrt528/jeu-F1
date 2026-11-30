# Extrait courbure et altitude des 23 circuits (Content/Data/tracks) pour le banc d'essai des réglages (banc.cpp) :
# une ligne « id N bosses », puis la courbure C et l'altitude Y. Bosses : comme FGPMTrackData::Bumpy (GPMDataSubsystem.cpp).
import os, json, glob
ICI = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(ICI, '..', '..', 'GrandPrixManager', 'Content', 'Data')
meta = {c['id']: c for c in json.load(open(os.path.join(D, 'data.json')))['CIRCUITS']}
with open(os.path.join(ICI, 'tracks.txt'), 'w') as out:
    for f in sorted(glob.glob(os.path.join(D, 'tracks', '*.json'))):
        if '_deco' in f:
            continue
        d = json.load(open(f))
        ty = meta[d['id']]['type']
        bumpy = 1.0 if d.get('street') else (0.8 if 'rbain' in ty else 0.35)
        out.write('%s %d %.2f\n' % (d['id'], d['N'], bumpy))
        out.write(' '.join('%.6g' % c for c in d['C']) + '\n')
        out.write(' '.join('%.4g' % y for y in d['Y']) + '\n')
print('tracks.txt écrit')
