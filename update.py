import json, urllib.request, datetime, pathlib, math, re, statistics
BASE={'上市':'https://openapi.twse.com.tw/v1/','上櫃':'https://www.tpex.org.tw/openapi/v1/'}
ENDPOINTS={'上市':('exchangeReport/STOCK_DAY_ALL','opendata/t187ap03_L','exchangeReport/BWIBBU_ALL','opendata/t187ap05_L'),'上櫃':('tpex_mainboard_daily_close_quotes','mopsfin_t187ap03_O','tpex_mainboard_peratio_analysis','mopsfin_t187ap05_O')}
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'InvestmentRadar/0.2'}),timeout=60) as r:
        x=json.load(r)
    if not isinstance(x,list) or not x: raise ValueError('empty or unexpected response: '+url)
    return x
def field(r,*keys):
    return next((r[k] for k in keys if k in r and r[k] not in ('',None)),None)
def num(x):
    try:
        v=float(str(x).replace(',','').replace('%','').strip())
        return v if math.isfinite(v) else None
    except (ValueError,TypeError): return None
def code(r): return str(field(r,'Code','SecuritiesCompanyCode','SecuritiesCode','公司代號','股票代號','代號') or '').strip()
def date(x):
    s=re.sub(r'[^0-9]','',str(x or ''))
    try:
        if len(s)==7:s=str(int(s[:3])+1911)+s[3:]
        return datetime.datetime.strptime(s,'%Y%m%d').date().isoformat()
    except ValueError:return None
def pct(a,b):return round((a/b-1)*100,2) if a is not None and b is not None and b>0 else None
def read(p,default):
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else default
def write(p,x):
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':')),encoding='utf-8');tmp.replace(p)
def main():
    hp=pathlib.Path('history.json');hist=read(hp,{})
    rows=[];warnings=[];now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8)))
    for market,base in BASE.items():
        q,m,v,r=ENDPOINTS[market]
        quotes=get(base+q); master={code(x):x for x in get(base+m)}
        if len(master)<100:raise ValueError('company master schema mismatch '+market)
        extras=[]
        for ep in (v,r):
            try:extras.append({code(x):x for x in get(base+ep)})
            except Exception as e: warnings.append(market+' '+ep+': '+str(e));extras.append({})
        vals,revs=extras
        count=0
        for x in quotes:
            c=code(x)
            if not re.fullmatch(r'[1-9][0-9]{3}',c) or c not in master:continue
            p=num(field(x,'ClosingPrice','Close','收盤價'))
            if p is None or p<=0:continue
            d=date(field(x,'Date','日期','交易日期'))
            delta=num(field(x,'Change','ChangeAmount','漲跌價差','漲跌'))
            volume=num(field(x,'TradeVolume','TradingShares','成交股數'))
            val=vals.get(c,{});rev=revs.get(c,{})
            pe=num(field(val,'PEratio','PERatio','本益比'))
            pb=num(field(val,'PBratio','PBRatio','股價淨值比'))
            yoy=num(field(rev,'營業收入-去年同月增減(%)','營業收入-去年同月增減（%）','RevenueIncreaseDecreaseComparedWithSameMonthLastYear'))
            month=field(rev,'資料年月','RevenueMonth')
            key=market+':'+c
            h=hist.get(key,[])
            if d:
                h=[z for z in h if z['date']!=d]+[{'date':d,'price':p,'volume':volume,'pe':pe,'pb':pb}]
                h=sorted(h,key=lambda z:z['date'])[-260:];hist[key]=h
            prior=[z for z in h if d and z['date']<d]
            high60=len(prior)>=60 and p>=max(z['price'] for z in prior[-60:])
            dd=pct(p,max(z['price'] for z in prior[-120:])) if len(prior)>=120 else None
            ret20=pct(p,prior[-20]['price']) if len(prior)>=20 else None
            change=pct(p,p-delta) if delta is not None else None
            signals=[]
            if change is not None and abs(change)>=3:signals.append('單日價格異常')
            if high60:signals.append('60日新高')
            if dd is not None and dd<=-20:signals.append('高點回落待驗證')
            if yoy is not None and yoy>=20:signals.append('月營收年增20%以上')
            if yoy is not None and yoy>=20 and ret20 is not None and ret20<=5:signals.append('營收與價格落差待研究')
            rows.append(dict(code=c,name=field(x,'Name','CompanyName','SecuritiesCompanyName','股票名稱','名稱') or field(master[c],'公司簡稱','CompanyAbbreviation') or c,market=market,price=p,change=change,volume=volume,date=d,pe=pe,pb=pb,revenue_yoy=yoy,revenue_month=month,history_days=len(h),return20=ret20,drawdown=dd,signals=signals))
            count+=1
        if count<100:raise ValueError('quote schema mismatch '+market)
    if any(not r['date'] for r in rows):warnings.append('部分行情無官方交易日期，不納入歷史計算')
    write(hp,hist)
    write(pathlib.Path('data.json'),dict(date='擷取時間 '+now.isoformat(timespec='minutes'),source='TWSE / TPEx；交易日期見各股',warnings=warnings,rows=rows))
if __name__=='__main__':main()
