import pandas as pd

def swings(df, k=3, min_body_mult=0.8):
    highs, lows = [], []
    body = (df["close"]-df["open"]).abs()
    atr_body = body.rolling(14).mean().iloc[-1] or 0.0
    for i in range(k, len(df)-k):
        if df.high.iloc[i] == df.high.iloc[i-k:i+k+1].max() and body.iloc[i] >= min_body_mult*atr_body:
            highs.append(float(df.high.iloc[i]))
        if df.low.iloc[i]  == df.low.iloc[i-k:i+k+1].min() and body.iloc[i] >= min_body_mult*atr_body:
            lows.append(float(df.low.iloc[i]))
    return highs, lows

def pdh_pdl(df_d1):
    y = df_d1.iloc[-2]; return float(y.high), float(y.low)

def weekly_hl(df_h4):
    last = df_h4.tail(30); return float(last.high.max()), float(last.low.min())

def confluence(sr_levels, profile, max_dist_usd=1.2):
    nodes = [("POC",profile["poc"])] + [("HVN",x) for x in profile["hvn"]] + [("LVN",x) for x in profile["lvn"]]
    zones=[]
    for s in sr_levels:
        for t,p in nodes:
            if abs(s-p)<=max_dist_usd:
                zones.append({"price": round((s+p)/2,2), "type": f"SR+{t}", "sr": s, "node": p, "score": 1})
    zones = sorted(zones, key=lambda z: z["price"])
    merged=[]
    for z in zones:
        if not merged or abs(z["price"]-merged[-1]["price"])>0.4:
            merged.append(z)
        else:
            merged[-1]["score"] += z["score"]
    return merged