"""Adapazarı RES: zaman sıralı GÖP geriye dönük simülasyonu."""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
RAW=ROOT/'veriler'/'ham'; OUT=ROOT/'sonuclar'; FIG=ROOT/'grafikler'
OUT.mkdir(exist_ok=True); FIG.mkdir(exist_ok=True)
CAP=92.8; K=L=0.03

def read(path, col, numeric=True):
    d=pd.read_csv(path,sep=';',dtype=str,encoding='utf-8-sig')
    dates=d['Tarih'].str.split().str[0].str.replace('/','.',regex=False)
    idx=pd.to_datetime(dates+' '+d['Saat'],format='%d.%m.%Y %H:%M')
    v=d[col]
    if numeric: v=pd.to_numeric(v.str.replace('.','',regex=False).str.replace(',','.',regex=False),errors='raise')
    s=pd.Series(v.to_numpy(),index=idx,name=col).sort_index()
    assert not s.index.has_duplicates and not s.isna().any(), path
    return s

def check(s,year):
    assert s.index.equals(pd.date_range(f'{year}-01-01',f'{year}-12-31 23:00',freq='h')), s.name
    return s

def production(year):
    paths=sorted(RAW.glob(f'Gercek_Zamanli_Uretim-*{year}-*{year}.csv'))
    assert len(paths)==4
    return check(pd.concat([read(p,'Rüzgar') for p in paths]).sort_index(),year)

def market(prefix,col,numeric=True):
    return check(read(next(RAW.glob(prefix+'*.csv')),col,numeric),2025)

y24=production(2024); y25=production(2025)
y=pd.concat([y24,y25]).rename('uretim_mwh'); assert y.between(0,CAP).all()
d=pd.concat([y25.rename('uretim_mwh'),market('Piyasa_Takas','PTF (TL/MWh)').rename('ptf'),market('Sistem_Marjinal','SMF (TL/MWh)').rename('smf'),market('Sistem_Yonu','Sistem Yönü',False).rename('sistem_yonu'),market('Kesinlesmis','Rüzgar').rename('kgup')],axis=1)
assert len(d)==8760 and not d.isna().any().any() and d.kgup.between(0,CAP).all()
# Saatlik verilerin yayımlanma gecikmesi için önceki gün 09:59'a kadar biten saatler.
# Her teslim günü 12:30 öncesi verilen 24 teklif aynı bilgi kesitini kullanır.
X=pd.DataFrame(index=y.index); h=y.index.hour; day=y.index.dayofyear
for name,period,arr in [('saat',24,h),('yil',365.25,day)]:
    X[name+'_sin']=np.sin(2*np.pi*arr/period); X[name+'_cos']=np.cos(2*np.pi*arr/period)
for lag in [48,72,96,168]: X[f'lag{lag}']=y.shift(lag)
cutoff=y.index.normalize()-pd.Timedelta(hours=15) # D-1 09:00 saatinin bitişi 10:00
for w in [1,3,6,12,24,48,72,168]:
    X[f'ort{w}']=y.rolling(w).mean().reindex(cutoff).to_numpy()
for w in [24,72]: X[f'std{w}']=y.rolling(w).std().reindex(cutoff).to_numpy()
X['trend']=X.ort3-X.ort24
train=(X.index.year==2024)&(X.index<pd.Timestamp('2024-12-31 10:00')); ok=X.notna().all(axis=1)
model=RandomForestRegressor(n_estimators=160,min_samples_leaf=20,max_features=.8,random_state=42,n_jobs=2)
model.fit(X.loc[train&ok],y.loc[train&ok]); assert X.loc[d.index].notna().all().all()
d['rf']=np.clip(model.predict(X.loc[d.index]),0,CAP)
d['basit']=X.loc[d.index,'lag48']; d['ideal']=d.uretim_mwh
# 2025 tarihi fiyatları: 2026'da başlayan yön-bağımlı katsayılar uygulanmaz.
d['poz_fiyat']=d[['ptf','smf']].min(axis=1)*(1-L); d['neg_fiyat']=d[['ptf','smf']].max(axis=1)*(1+K)
d['fazla_birim_kayip']=d.ptf-d.poz_fiyat; d['eksik_birim_kayip']=d.neg_fiyat-d.ptf
# Geçmiş 60 günün aynı 6 saatlik dilimindeki RF hataları ve gerçekleşmiş maliyetlerle
# olası teklif düzeltmelerinin ortalama kaybını minimize et. Yalnızca D-2 ve öncesi.
# İlk 14 tamamlanmış gün için RF, 0.1 MWh lot çözünürlüğü.
d['opt']=d.rf
for date in d.index.normalize().unique():
    prev=d.loc[(d.index>=date-pd.Timedelta(days=61))&(d.index<date-pd.Timedelta(days=1))]
    if len(prev)<14*24: continue
    for group in range(4):
        p=prev.loc[prev.index.hour//6==group]; mask=(d.index.normalize()==date)&(d.index.hour//6==group)
        grid=np.arange(-30,30.1,1); bids=np.clip(p.rf.to_numpy()[:,None]+grid,0,CAP)
        err=p.uretim_mwh.to_numpy()[:,None]-bids
        loss=(np.maximum(err,0)*p.fazla_birim_kayip.to_numpy()[:,None]+np.maximum(-err,0)*p.eksik_birim_kayip.to_numpy()[:,None]).mean(axis=0)
        delta=grid[np.argmin(loss)]; d.loc[mask,'opt']=np.clip(d.loc[mask,'rf']+delta,0,CAP)
# Fiyat-alıcı, 0 TL/MWh satış fiyatı ve tam eşleşme varsayımı. KGÜP yalnız karşılaştırma.
strategies=['basit','rf','opt','kgup','ideal']; summaries=[]; monthly=[]
for s in strategies:
    if s not in ['kgup','ideal']: d[s]=(d[s]*10).round()/10
    e=d.uretim_mwh-d[s]; pos=e.clip(lower=0); neg=(-e).clip(lower=0)
    d[s+'_poz_mwh']=pos; d[s+'_neg_mwh']=neg
    d[s+'_gop_tl']=d[s]*d.ptf; d[s+'_poz_alacak_tl']=pos*d.poz_fiyat; d[s+'_neg_borc_tl']=neg*d.neg_fiyat
    d[s+'_net_tl']=d[s+'_gop_tl']+d[s+'_poz_alacak_tl']-d[s+'_neg_borc_tl']
    d[s+'_kayip_tl']=pos*d.fazla_birim_kayip+neg*d.eksik_birim_kayip
    assert np.allclose(d[s+'_net_tl']+d[s+'_kayip_tl'],d.uretim_mwh*d.ptf)
    summaries.append(dict(yontem=s,teklif_mwh=d[s].sum(),mae_mwh=e.abs().mean(),rmse_mwh=np.sqrt((e**2).mean()),poz_mwh=pos.sum(),neg_mwh=neg.sum(),gop_tl=d[s+'_gop_tl'].sum(),poz_alacak_tl=d[s+'_poz_alacak_tl'].sum(),neg_borc_tl=d[s+'_neg_borc_tl'].sum(),kayip_tl=d[s+'_kayip_tl'].sum(),net_tl=d[s+'_net_tl'].sum()))
    for m,g in d.groupby(d.index.month): monthly.append(dict(ay=m,yontem=s,net_tl=g[s+'_net_tl'].sum(),kayip_tl=g[s+'_kayip_tl'].sum(),mae_mwh=(g.uretim_mwh-g[s]).abs().mean()))
sumdf=pd.DataFrame(summaries).set_index('yontem'); month=pd.DataFrame(monthly)
y.to_csv(OUT/'uretim_2024_2025.csv',index_label='tarih_saat'); d.to_csv(OUT/'saatlik_2025.csv',index_label='tarih_saat',float_format='%.6f'); sumdf.to_csv(OUT/'yillik_ozet.csv',float_format='%.6f'); month.to_csv(OUT/'aylik_ozet.csv',index=False,float_format='%.6f')
print('Üretim:',y24.sum(),y25.sum(),'max',y25.max(),'KGÜP',d.kgup.sum()); print('Sistem yönü:',d.sistem_yonu.value_counts().to_dict()); print(sumdf.to_string())
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':160})
labels={'basit':'48 saat önce','rf':'Random Forest','opt':'Optimize teklif','kgup':'KGÜP ilk','ideal':'İdeal'}
fig,ax=plt.subplots(figsize=(8,3.4)); z=d.loc['2025-02-01':'2025-02-07']; ax.plot(z.index,z.uretim_mwh,label='Gerçekleşen',lw=1.8); ax.plot(z.index,z.rf,label='Random Forest',lw=1.2); ax.plot(z.index,z.opt,label='Optimize teklif',lw=1.2); ax.plot(z.index,z.kgup,label='KGÜP ilk',lw=1,alpha=.7); ax.set_ylabel('MWh'); ax.legend(ncol=2,frameon=False); fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(FIG/'tahmin.png'); plt.close(fig)
fig,ax=plt.subplots(figsize=(8,3.1)); p=sumdf.loc[strategies[:-1],'kayip_tl']/1e6; ax.bar([labels[i] for i in p.index],p); ax.set_ylabel('Dengesizlik kaybı (milyon TL)'); ax.bar_label(ax.containers[0],fmt='%.2f',padding=3); ax.set_ylim(0,max(p)*1.18); fig.tight_layout(); fig.savefig(FIG/'kayip.png'); plt.close(fig)
fig,ax=plt.subplots(figsize=(8,3.2));
for s in strategies[:-1]:
    m=month[month.yontem==s]; ax.plot(m.ay,m.kayip_tl/1e6,marker='o',ms=3,label=labels[s])
ax.set_xticks(range(1,13)); ax.set_xlabel('Ay'); ax.set_ylabel('Kayıp (milyon TL)'); ax.legend(ncol=2,frameon=False); fig.tight_layout(); fig.savefig(FIG/'aylik.png'); plt.close(fig)
fig,ax=plt.subplots(figsize=(8,3.1)); m=y.groupby([y.index.year,y.index.month]).sum().unstack(0)/1000; m.plot.bar(ax=ax,rot=0); ax.set_xlabel('Ay'); ax.set_ylabel('Üretim (GWh)'); ax.legend(title='Yıl',frameon=False); fig.tight_layout(); fig.savefig(FIG/'uretim.png'); plt.close(fig)
# Seçilen RF ve alternatif optimize strateji için saatlik teklif tablosu.
offers=d[['basit','rf','opt']].copy()
offers.insert(0,'teklif_son_zaman',d.index.normalize()-pd.Timedelta(days=1)+pd.Timedelta(hours=12,minutes=30))
offers.insert(1,'satis_fiyati_tl_mwh',0.0)
offers.to_csv(OUT/'gop_teklifleri_2025.csv',index_label='teslim_saati',float_format='%.1f')
print('Eğitim örneği:',int((train&ok).sum()))
