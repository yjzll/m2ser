# -*- coding: utf-8 -*-

from pathlib import Path
import pandas as pd
import akshare as ak
from datetime import datetime
import numpy as np
import json as json
ROOT = Path(__file__).resolve().parent
M2_SOURCEFILE = ROOT / "m2ser.csv"
SZZS_FILE = ROOT / "szzsser.csv"
DAY_20_120 = 160
SSE_LASTDATE = "20211231"

def main(force=False, verbose=True):
    akshare_bz = False
    bond = []
    szzs_source = []
    szzs_df = []
    macro_df = []
    if ak is None:
        raise RuntimeError("尚未安装 AkShare。请执行：pip install -r requirements.txt")
    try:
        bond = ak.bond_zh_us_yield_em(start_date="20010601")
        szzs_source = ak.index_zh_daily_sina(symbol="sh000001")
        szzs_df = ak.stock_zh_a_hist_sina(symbol="sh000001", period='monthly', start_date="19970101")
        macro_df = ak.macro_china_money_supply_sina()
        akshare_bz = True
    except Exception as e:
        print(f"akShare接口获取行情失败，程序结束")
    if akshare_bz:
        #删除其他列
        bond = bond.drop(labels=["中国国债收益率2年","中国国债收益率5年","中国国债收益率10年-2年","美国国债收益率2年"],axis=1)
        bond = bond.drop(labels=["美国国债收益率10年","美国国债收益率10年-2年","美国国债收益率30年"],axis=1)
        bond = bond.drop(labels=["中国GDP年增率","美国GDP年增率","美国国债收益率5年","中国国债收益率10年"],axis=1)
        #清理无效行
        bond = pd.DataFrame.dropna(bond)
        #改标签名称 "date"
        bond = bond.rename(columns={"日期":"date", "中国国债收益率30年":"bond"})
        #date格式化 将 20260505 改为 2026-05-05
        bond["date"] = pd.to_datetime(bond["date"],format='%Y-%m-%d')
        bond["date"] = pd.to_datetime(bond["date"], errors="coerce").dt.normalize()
        # 按时间倒排序， 1991年第一行
        bond = bond.drop_duplicates("date", keep="last").sort_values("date", ascending=True)

        szzs_df['date'] = pd.to_datetime(szzs_df['date'].values, format='mixed')
        szzs_df = szzs_df[['date', 'close']].copy()
        szzs_df = szzs_df.dropna()
        szzs_datebak = szzs_df['date']
        for i in szzs_df.index: szzs_df.loc[i, 'date'] = szzs_df.loc[i, 'date'].strftime("%Y-%m")+ "-01"

        szzs_source = szzs_source.drop(labels=["open","high","low","volume"],axis=1)
        szzs_source = szzs_source.rename(columns={"date":"date", "close":"上证指数"})
        szzs_source["date"] = pd.to_datetime(szzs_source["date"],format='%Y-%m-%d', errors="coerce").dt.normalize()
        szzs_source = szzs_source.drop_duplicates("date", keep="last").sort_values("date", ascending=True)
        szzs_source = pd.DataFrame.dropna(szzs_source)
        szzs_source['SMA20'] = round(szzs_source["上证指数"].rolling(window=20).mean(), 2)
        szzs_source['SMA120'] = round(szzs_source['上证指数'].rolling(window=120).mean(), 2)
        szzs_source = szzs_source.dropna(subset="SMA120", axis=0)
        szzs_source = szzs_source.reset_index()
        szzs_source = szzs_source.drop(labels=["index"],axis=1)

        
        if "货币和准货币（广义货币M2）同比增长" in macro_df.columns:
            macro_df = macro_df.rename(columns={'统计时间':'date','货币和准货币（广义货币M2）':'M2','货币和准货币（广义货币M2）同比增长': 'M2同比'})
            macro_df['date'] = pd.to_datetime(macro_df['date'].values, format='mixed')
            macro_df = macro_df[['date', 'M2', 'M2同比']].copy()
            for i in macro_df.index: macro_df.loc[i, 'date'] = macro_df.loc[i, 'date'].strftime("%Y-%m")+ "-01"
        m2_szzs = pd.merge(macro_df, szzs_df, on="date",how="inner")
        m2_source = pd.read_csv(M2_SOURCEFILE, encoding="utf-8")
        m2_source["date"] = m2_source["date"].astype(str)
        m2_source_lastdate = m2_source["date"].tail(1).values[0]
        bond = bond[bond["date"] <= m2_source_lastdate]
        bond["date"] = bond["date"].astype(str)
        m2_source = pd.merge(m2_source, bond, on="date",how="inner")

        m2_source_lastdate_show =m2_source_lastdate[0:4] + "年" + m2_source_lastdate[5:7] +"月"
        
        need_date = szzs_datebak[szzs_datebak > m2_source_lastdate]

        m2_szzs_lastdate = szzs_datebak.tail(1).values[0]
        need_date = need_date[need_date < m2_szzs_lastdate]
        if len(need_date) > 0:
            need_date = need_date.astype(str)
            m2_szzs_need = m2_szzs[m2_szzs['date'] < m2_szzs_lastdate]
            m2_szzs_need = m2_szzs_need[m2_szzs_need['date'] > m2_source_lastdate]
            m2_szzs_need= m2_szzs_need.sort_values('date',ascending=True)
            m2_szzs_need = m2_szzs_need.drop('date', axis=1)
            m2_szzs_need['date'] = need_date.values
            m2_szzs_need = m2_szzs_need.rename(columns={"close":"上证指数"})
            m2_szzs_need['date'] = m2_szzs_need['date'].astype(str)
            m2_source = pd.concat([m2_source, m2_szzs_need], axis=0)
            m2_source = m2_source.set_index('date')
            for i in need_date.index:
                dd1 = need_date[i]
                dd2 = dd1[0:4]+dd1[5:7]+dd1[8:10]
                sh_ltsz_df = ak.stock_deal_daily_sse(dd1)
                sz_ltsz_df = ak.stock_summary_szse(dd2)
                sh_ltsz_df = sh_ltsz_df["股票"].copy()
                sh_ltsz_df_value = int(sh_ltsz_df[2])
                m2_source.loc[dd1, "上海流通"] = sh_ltsz_df_value
                sz_ltsz_df = sz_ltsz_df["流通市值"].copy()
                sz_ltsz_df_value = int(sz_ltsz_df[0] / 100000000)
                m2_source.loc[dd1, "深圳流通"] = sz_ltsz_df_value
            m2_source["流通市值"] = round(m2_source["上海流通"] + m2_source["深圳流通"], 1)
            szzs_source['交叉'] = 0
            szzs_20 = szzs_source['SMA20']
            szzs_120 = szzs_source['SMA120']
            sp = np.log(szzs_20 / szzs_120)
            sg = np.sign(sp)
            cr = sp.index[(sg.shift(1) * sg) < 0]
            eps = []
            prev = cr[0]
            for d in cr:
                if (d - prev) > DAY_20_120:
                    eps.append([d])
                prev = d
            jc = []
            for e in eps:
                seg = sp.loc[e[0]:e[-1]]
                if seg.min() >= 0:
                    continue
                d = seg.idxmin()
                jc.append(d)
            m2_source['交叉'] = 0
            szzs_source['交叉'] = 0
            m2_source = m2_source.reset_index()
            for i in jc:
                jcd = szzs_source.loc[i, 'date']
                if jcd > datetime(2008, 1, 1):
                    jcd = jcd.strftime("%Y-%m-%d")
                    jcd_year = int(jcd[0:4])
                    jcd_month = int(jcd[5:7])
                    for j in range(1,len(m2_source) - 1):
                        m2_date = m2_source.loc[j, "date"]
                        m2_date_year = int(m2_date[0:4])
                        m2_date_month = int(m2_date[5:7])
                        if jcd_year == m2_date_year and jcd_month == m2_date_month:
                            m2_source.loc[j,'交叉'] = 1
                            szzs_source.loc[j,'交叉'] = 1
                            continue
            #szzs_source.to_csv(SZZS_FILE, index=False, header=True, encoding="utf-8")
            m2_source.to_csv(M2_SOURCEFILE, index=False, header=True, encoding="utf-8")
        else:
            print(f"没有需要更新的数据， {m2_source_lastdate_show}已是最新月度日期")
    else:
        print("akShare接口获取行情失败，程序结束")    

if __name__ == "__main__":
    main()