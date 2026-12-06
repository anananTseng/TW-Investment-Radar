"""Official statement ingestion; missing or ambiguous fields stay null."""
from update import get, BASE, code, field, num, pct, read, write
from pathlib import Path
import re

def pick(r,*names):
    return num(field(r,*names))
def ratio(a,b):
    return round(a/b*100,2) if a is not None and b is not None and b>0 else None
def period(r):
    y=str(field(r,'年度','Year') or '')
    q=str(field(r,'季別','Quarter') or '')
    if not y.isdigit() or q not in ('1','2','3','4','01','02','03','04'):return None
    y=int(y);return f'{y+1911 if y<1911 else y}Q{int(q)}'
def parse(r,kind):
    if kind=='income':
        return dict(revenue=pick(r,'營業收入','營業收入合計','收入合計'),gross=pick(r,'營業毛利（毛損）','營業毛利（毛損）淨額','營業毛利(毛損)','營業毛利（毛損）合計'),operating=pick(r,'營業利益（損失）','營業利益(損失)','營業利益'),net=pick(r,'本期淨利（淨損）','本期淨利（淨損）合計','本期淨利(淨損)'),cost=pick(r,'營業成本','營業成本合計'))
    if kind=='balance':
        return dict(assets=pick(r,'資產總計','資產總額'),liabilities=pick(r,'負債總計','負債總額'),equity=pick(r,'權益總計','權益總額'),cash=pick(r,'現金及約當現金'),inventory=pick(r,'存貨'),current_liabilities=pick(r,'流動負債合計'))
    return dict(cfo=pick(r,'營業活動之淨現金流入（流出）','營業活動之淨現金流入(流出)'),capex=pick(r,'取得不動產、廠房及設備','取得不動產廠房及設備'))
def metrics(h,p):
    a=h[p]; y=int(p[:4]);q=int(p[-1]);prev=h.get(f'{y-1}Q{q}',{})
    # Income and cash flow may be cumulative: compare only identical reporting quarters.
    i=a.get('income',{}); b=a.get('balance',{}); c=a.get('cashflow',{}); old=prev.get('income',{})
    gm=ratio(i.get('gross'),i.get('revenue')); om=ratio(i.get('operating'),i.get('revenue'))
    og=ratio(old.get('gross'),old.get('revenue')); oo=ratio(old.get('operating'),old.get('revenue'))
    rg=pct(i.get('revenue'),old.get('revenue')); opg=pct(i.get('operating'),old.get('operating'))
    fcf=None # cash flow sign convention must be verified before calculating
    signals=[]
    if om is not None and oo is not None and om-oo>=2:signals.append('營業利益率年增至少2個百分點')
    if rg is not None and opg is not None and rg>0 and opg>rg:signals.append('營業利益成長快於營收')
    return dict(period=p,gross_margin=gm,operating_margin=om,gross_margin_delta=round(gm-og,2) if gm is not None and og is not None else None,operating_margin_delta=round(om-oo,2) if om is not None and oo is not None else None,revenue_growth=rg,operating_growth=opg,debt_ratio=ratio(b.get('liabilities'),b.get('assets')),cfo=c.get('cfo'),fcf=fcf,roic=None,inventory_turnover=None,signals=signals)
def main():
    path=Path('financial_history.json');history=read(path,{});warnings=[]
    for market,base in BASE.items():
        suffix='L' if market=='上市' else 'O'
        for kind,stem in [('income','t187ap06'),('balance','t187ap07'),('cashflow','t187ap08')]:
            ep=('opendata/' if market=='上市' else 'mopsfin_')+stem+'_'+suffix+'_ci'
            try:
                rows=get(base+ep); count=0
                for r in rows:
                    c=code(r);p=period(r);v=parse(r,kind)
                    if not re.fullmatch(r'[1-9][0-9]{3}',c) or not p or all(x is None for x in v.values()):continue
                    history.setdefault(market+':'+c,{}).setdefault(p,{})[kind]=v;count+=1
                if count<100: warnings.append(f'{market} {kind}: only {count} usable records; schema needs verification')
            except Exception as e:warnings.append(f'{market} {kind}: {e}')
    result={}
    for k,h in history.items():
        periods=sorted(p for p,v in h.items() if 'income' in v)
        if periods:result[k]=metrics(h,periods[-1])
    write(path,history);write(Path('fundamentals.json'),dict(rows=result,warnings=warnings,scope='一般產業；金融業未納入；同季比較；ROIC、FCF及週轉率待驗證'))
if __name__=='__main__':main()
