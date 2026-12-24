import io,contextlib,numpy as np,sys
sys.path.insert(0,'scripts')
with contextlib.redirect_stdout(io.StringIO()): import seam_exploratory as s
def m(run,key='S'): d=s.load(run,key)[0]; return s.margins(d,d)
c=m(s.CLEAN['M2']); b=m(s.ORIG_BLUR['M2']); f=m('EXPL_M2_ipdev_seamfix_s1'); fb=m('EXPL_M2_ipdev_seamfix-blurmid_s1'); k2=m('EXPL_M2_ipdev_seamfix-blurmid_s1','B2')
q=lambda x:(x.sum(1)>0)*100.; p=lambda x:(x>0).mean(1)*100.
def d(n,a,e):
    for l,g in(('quad',q),('pair',p)):
        x=g(a)-g(e); print(f"{n:42s} {l} {x.mean():+.1f} [{', '.join('%+.1f'%y for y in np.percentile(x[s.IDX].mean(1),[2.5,97.5]))}]")
d('original - noise removed',c,f); d('blur: gain on original clips',b,c); d('blur: gain once noise removed',fb,f); d('noise share of blurred score',b,fb); d('V-JEPA2 - copy-last (removed+blur)',fb,k2)
for i,n in enumerate(('O1','O2','O3')): print(n,*[f"{l} {q(x[30*i:30*i+30]).mean():.0f}" for l,x in(('orig',c),('removed',f),('orig+blur',b),('removed+blur',fb))])
