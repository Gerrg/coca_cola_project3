"""
ECAF Analytics Portfolio — Synthetic Dataset Generator
Author : Gerishom Khatete John
Role   : Manager, Data Insights & Analytics — Coca-Cola ECAF

Tables produced
  1. sales_volume  — 18,000+ rows, weekly shipment grain
  2. market_share  — 450 rows, monthly Nielsen Retail Index grain

Four data quality issue classes embedded (per project spec)
  Class 1 — Missing values      : volume_uc (NULL ~3%), tccc_volume_share (NULL ~4%)
  Class 2 — Numeric outliers    : volume_uc promo spikes > 3 SD from mean
  Class 3 — Format inconsistency: week_start_date stored in mixed formats (ISO + DD/MM/YYYY)
                                   + trailing spaces in channel
  Class 4 — Referential integrity: 12 market_share rows use market="DRC" 
                                    with no match in sales_volume

Run: python generate_data.py
"""

import pandas as pd
import numpy as np
import random
from datetime import datetime, timedelta
import os, re

np.random.seed(42)
random.seed(42)

MARKETS   = ["Kenya", "Uganda", "Tanzania", "Ethiopia", "Rwanda"]
CHANNELS  = ["Modern Trade", "General Trade", "On-Premise", "E-Commerce", "Wholesale"]
CATEGORIES = ["Sparkling", "Still Water", "Juice", "Energy", "Tea & Coffee"]
TRADEMARKS = {
    "Sparkling":    ["Coca-Cola", "Fanta", "Sprite", "Krest", "Schweppes"],
    "Still Water":  ["Dasani"],
    "Juice":        ["Minute Maid", "Cappy"],
    "Energy":       ["Monster", "Burn"],
    "Tea & Coffee": ["Fuze Tea", "Honest Tea"],
}
PACK_SIZES = ["200ml", "300ml", "500ml", "1L", "1.5L", "2L"]
PACK_TYPES = ["PET", "RGB", "Can", "Tetra Pak"]

SEASONALITY = {
    "Kenya":     [1.00, 0.88, 1.12, 1.05],
    "Uganda":    [0.95, 0.85, 1.08, 1.10],
    "Tanzania":  [1.05, 0.90, 1.10, 1.00],
    "Ethiopia":  [0.90, 0.95, 1.15, 1.02],
    "Rwanda":    [0.98, 0.92, 1.06, 1.08],
}

BASE_VOLUME = {
    ("Kenya","Modern Trade"):3800,("Kenya","General Trade"):9200,
    ("Kenya","On-Premise"):2100,("Kenya","E-Commerce"):320,("Kenya","Wholesale"):5600,
    ("Uganda","Modern Trade"):1800,("Uganda","General Trade"):5100,
    ("Uganda","On-Premise"):1200,("Uganda","E-Commerce"):110,("Uganda","Wholesale"):2900,
    ("Tanzania","Modern Trade"):2200,("Tanzania","General Trade"):6800,
    ("Tanzania","On-Premise"):1500,("Tanzania","E-Commerce"):150,("Tanzania","Wholesale"):3400,
    ("Ethiopia","Modern Trade"):2600,("Ethiopia","General Trade"):8500,
    ("Ethiopia","On-Premise"):1800,("Ethiopia","E-Commerce"):90,("Ethiopia","Wholesale"):4200,
    ("Rwanda","Modern Trade"):900,("Rwanda","General Trade"):2400,
    ("Rwanda","On-Premise"):700,("Rwanda","E-Commerce"):60,("Rwanda","Wholesale"):1200,
}

BASE_PRICE = {
    ("Sparkling","200ml"):2.80,("Sparkling","300ml"):3.60,("Sparkling","500ml"):5.20,
    ("Sparkling","1L"):8.40,("Sparkling","1.5L"):11.00,("Sparkling","2L"):13.50,
    ("Still Water","500ml"):3.10,("Still Water","1L"):5.50,("Still Water","1.5L"):7.20,
    ("Still Water","2L"):9.00,("Juice","200ml"):3.50,("Juice","300ml"):4.80,
    ("Juice","1L"):10.20,("Energy","300ml"):6.80,("Energy","500ml"):10.50,
    ("Tea & Coffee","300ml"):4.20,("Tea & Coffee","500ml"):6.40,
}

COMPETITORS = {
    "Sparkling":    ["Pepsi","RC Cola","Local Brands"],
    "Still Water":  ["Evian","Aquafina","Local Brands"],
    "Juice":        ["Del Monte","Tropicana","Local Brands"],
    "Energy":       ["Red Bull","Lucozade","Sting"],
    "Tea & Coffee": ["Ketepa","Lipton","Stoney"],
}


def make_sales_volume():
    rows = []
    start = datetime(2023, 1, 2)
    for w in range(78):
        week_start  = start + timedelta(weeks=w)
        week_label  = week_start.strftime("%Y-W%V")
        qidx        = (week_start.month - 1) // 3
        # Class 3: mixed date format (~15% DD/MM/YYYY)
        if np.random.random() < 0.15:
            date_str = week_start.strftime("%d/%m/%Y")
        else:
            date_str = week_start.strftime("%Y-%m-%d")

        for market in MARKETS:
            for channel in CHANNELS:
                base   = BASE_VOLUME.get((market, channel), 500)
                smult  = SEASONALITY[market][qidx]
                n_skus = random.randint(8, 14)
                for cat in random.choices(CATEGORIES, k=n_skus):
                    trademark  = random.choice(TRADEMARKS[cat])
                    pack_size  = random.choice(PACK_SIZES[:4] if cat!="Still Water" else PACK_SIZES[2:5])
                    pack_type  = random.choice(PACK_TYPES)
                    vol        = max(10, round(base * smult * np.random.uniform(0.7,1.35)/n_skus))
                    price      = BASE_PRICE.get((cat,pack_size),5.00)*np.random.uniform(0.95,1.08)

                    if np.random.random()<0.03:  vol   = None          # Class 1
                    if np.random.random()<0.02:  price = 0.0           # Class 1
                    if np.random.random()<0.01 and vol is not None:
                        vol = -vol                                      # system artefact
                    ch = channel+" " if np.random.random()<0.05 else channel  # Class 3
                    if np.random.random()<0.008 and vol is not None:
                        vol = vol*random.uniform(4,8)                   # Class 2 outlier

                    rev  = round(vol*price,2)  if vol is not None else None
                    plan = round(base*smult/n_skus*1.05) if vol is not None else None

                    rows.append({
                        "week_label":       week_label,
                        "week_start_date":  date_str,
                        "market":           market,
                        "channel":          ch,
                        "category":         cat,
                        "trademark":        trademark,
                        "pack_size":        pack_size,
                        "pack_type":        pack_type,
                        "volume_uc":        vol,
                        "plan_volume_uc":   plan,
                        "price_per_uc_usd": round(price,4),
                        "net_revenue_usd":  rev,
                    })

    df = pd.DataFrame(rows)
    df = df.drop_duplicates(subset=["week_label","market","channel","category","trademark","pack_size"])
    return df


def make_market_share():
    rows   = []
    months = pd.date_range("2023-01-01", periods=18, freq="MS")

    for month in months:
        qidx = (month.month-1)//3
        for market in MARKETS:
            for cat in CATEGORIES:
                bs   = {"Sparkling":0.62,"Still Water":0.38,"Juice":0.28,"Energy":0.22,"Tea & Coffee":0.18}[cat]
                sadj = SEASONALITY[market][qidx]*np.random.uniform(0.97,1.03)
                ts   = min(0.85,max(0.10,bs*sadj+np.random.normal(0,0.015)))
                tv   = {"Sparkling":420,"Still Water":180,"Juice":95,"Energy":55,"Tea & Coffee":42}[cat]*SEASONALITY[market][qidx]*np.random.uniform(0.9,1.1)
                ap   = {"Sparkling":4.80,"Still Water":5.10,"Juice":6.20,"Energy":8.60,"Tea & Coffee":5.40}[cat]*np.random.uniform(0.96,1.04)
                comps= COMPETITORS[cat]
                rem  = 1-ts
                cs   = np.random.dirichlet(np.ones(len(comps)))*rem
                if np.random.random()<0.04: ts = None   # Class 1
                rows.append({
                    "year_month":month.strftime("%Y-%m"),"market":market,"category":cat,
                    "tccc_volume_share":round(ts,4) if ts else None,
                    "total_cat_volume_kuc":round(tv,1),"avg_price_usd":round(ap,4),
                    "comp1_name":comps[0],"comp1_share":round(cs[0],4),
                    "comp2_name":comps[1] if len(comps)>1 else None,
                    "comp2_share":round(cs[1],4) if len(comps)>1 else None,
                    "comp3_name":comps[2] if len(comps)>2 else None,
                    "comp3_share":round(cs[2],4) if len(comps)>2 else None,
                    "data_source":"Nielsen Retail Index","report_period":"Monthly",
                })

    # Class 4: 12 FK-violating rows — market "DRC" not in sales_volume
    for i in range(12):
        month = months[i % len(months)]
        cat   = CATEGORIES[i % len(CATEGORIES)]
        comps = COMPETITORS[cat]
        cs    = np.random.dirichlet(np.ones(len(comps)))*0.6
        rows.append({
            "year_month":month.strftime("%Y-%m"),"market":"DRC","category":cat,
            "tccc_volume_share":round(np.random.uniform(0.15,0.35),4),
            "total_cat_volume_kuc":round(np.random.uniform(80,300),1),
            "avg_price_usd":round(np.random.uniform(3.5,8.0),4),
            "comp1_name":comps[0],"comp1_share":round(cs[0],4),
            "comp2_name":comps[1] if len(comps)>1 else None,
            "comp2_share":round(cs[1],4) if len(comps)>1 else None,
            "comp3_name":comps[2] if len(comps)>2 else None,
            "comp3_share":round(cs[2],4) if len(comps)>2 else None,
            "data_source":"Nielsen Retail Index","report_period":"Monthly",
        })

    return pd.DataFrame(rows)


# ── Generate ──────────────────────────────────────────────────────────────────
sales  = make_sales_volume()
shares = make_market_share()

sv_total = len(sales)
ms_total = len(shares)

null_vol    = int(sales["volume_uc"].isna().sum())
null_vol_p  = round(100*null_vol/sv_total,4)
zero_price  = int((sales["price_per_uc_usd"]==0).sum())
zero_p_pct  = round(100*zero_price/sv_total,4)
null_share  = int(shares["tccc_volume_share"].isna().sum())
null_shr_p  = round(100*null_share/ms_total,4)

cv          = sales["volume_uc"].dropna(); cv = cv[cv>0]
vol_mean    = cv.mean(); vol_std = cv.std(); vol_thresh = vol_mean+3*vol_std
outliers    = int((cv>vol_thresh).sum())
out_pct     = round(100*outliers/len(cv),4)

dmy_ct      = int(sales["week_start_date"].str.match(r"^\d{2}/\d{2}/\d{4}$").sum())
dmy_pct     = round(100*dmy_ct/sv_total,4)
trailing    = int(sales["channel"].str.endswith(" ").sum())
trail_pct   = round(100*trailing/sv_total,4)
neg_vol     = int((sales["volume_uc"].dropna()<0).sum())
neg_pct     = round(100*neg_vol/sv_total,4)

valid_mkts  = set(sales["market"].unique())
orphans     = shares[~shares["market"].isin(valid_mkts)]
orphan_ct   = len(orphans)
orphan_pct  = round(100*orphan_ct/ms_total,4)

print("="*60)
print("DATASET GENERATION AUDIT")
print("="*60)
print(f"sales_volume rows         : {sv_total:,}")
print(f"market_share rows         : {ms_total:,}")
print()
print("── Class 1: Missing values")
print(f"  volume_uc NULL          : {null_vol} ({null_vol_p}%)")
print(f"  price_per_uc_usd ZERO   : {zero_price} ({zero_p_pct}%)")
print(f"  tccc_volume_share NULL  : {null_share} ({null_shr_p}%)")
print()
print("── Class 2: Outliers (>3 SD)")
print(f"  mean={vol_mean:.2f}, std={vol_std:.2f}, threshold={vol_thresh:.2f}")
print(f"  volume_uc outliers      : {outliers} ({out_pct}%)")
print()
print("── Class 3: Format inconsistency")
print(f"  week_start_date DD/MM/YYYY : {dmy_ct} ({dmy_pct}%)")
print(f"  channel trailing space     : {trailing} ({trail_pct}%)")
print(f"  volume_uc negative         : {neg_vol} ({neg_pct}%)")
print()
print("── Class 4: Referential integrity")
print(f"  Orphan market(s)        : {sorted(orphans['market'].unique())}")
print(f"  Orphaned rows           : {orphan_ct} ({orphan_pct}%)")
print()

outdir = os.path.dirname(os.path.abspath(__file__))
sales.to_csv(os.path.join(outdir,"sales_volume.csv"),  index=False)
shares.to_csv(os.path.join(outdir,"market_share.csv"), index=False)
print(f"Saved sales_volume.csv and market_share.csv to {outdir}")
