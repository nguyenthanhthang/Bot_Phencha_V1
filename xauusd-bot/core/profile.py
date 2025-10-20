import numpy as np

def volume_profile(df_m1, bins=150, value_area=0.70, lvn_th=0.35, hvn_th=1.6):
    lo, hi = df_m1["low"].min(), df_m1["high"].max()
    edges = np.linspace(lo, hi, bins+1)
    vol = np.zeros(bins, dtype=float)
    for _, r in df_m1.iterrows():
        a,b = sorted([r.low, r.high])
        if b<=a: continue
        i0,i1 = np.searchsorted(edges,[a,b])-1
        i0=max(0,i0); i1=min(bins-1,i1)
        vol[i0:i1+1] += r.tick_volume
    poc_idx = int(vol.argmax()); poc = (edges[poc_idx]+edges[poc_idx+1])/2
    order = np.argsort(vol)[::-1]; total=vol.sum() or 1.0; take=set(); acc=0.0
    for i in order:
        if acc/total>=value_area: break
        take.add(i); acc += vol[i]
    if take:
        val = (edges[min(take)]+edges[min(take)+1])/2
        vah = (edges[max(take)]+edges[max(take)+1])/2
    else:
        val = vah = poc
    mean = vol.mean() or 1.0
    hvn = [float((edges[i]+edges[i+1])/2) for i in (vol>=hvn_th*mean).nonzero()[0]]
    lvn = [float((edges[i]+edges[i+1])/2) for i in (vol<=lvn_th*mean).nonzero()[0]]
    return {"poc":float(poc),"vah":float(vah),"val":float(val),"hvn":hvn,"lvn":lvn}

