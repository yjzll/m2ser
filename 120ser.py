# -*- coding: utf-8 -*-
from pathlib import Path
import pandas as pd
import akshare as ak
import json as json
import numpy as np
ROOT = Path(__file__).resolve().parent
M2_SOURCEFILE = ROOT / "120ser.csv"
DAY_20_120 = 160   #20天均线和120天均线的交叉点，前后两个交叉点间隔160个交易日，为有效交叉点，过滤出大波段，2008年之前的交叉点忽略

def load_csv(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.tz_localize(None).dt.normalize()
    return df

def ensure_akshare():
    if ak is None:
        raise RuntimeError("尚未安装 AkShare。请执行：pip install -r requirements.txt")
    
def main(force=False, verbose=True):

    ensure_akshare()
    akshare_bz = False
    #---------------------------------------------------------------------------------------
    try:
        #获取新浪网 上证指数，日，主要是有效交易日，以此推断出月末交易日和月末收盘指数
        szzs_source = []
        szzs_source = ak.index_zh_daily_sina(symbol="sh000001")
        bond = []
        bond = ak.bond_zh_us_yield_em(start_date="19901219")
        akshare_bz = True
    except Exception as e:
        szzs_source = {"error": f"{type(e).__name__}: {e}"}
        print(f"AkShare接口未连通，行情未获取！")
    if akshare_bz:
        #删除其他列
        szzs_source = szzs_source.drop(labels=["open","high","low","volume"],axis=1)
        #改标签名称 "date" "上证指数"
        szzs_source = szzs_source.rename(columns={"date":"date", "close":"上证指数"})
        #date格式化 将 2026-05-05 改为 2026-05-05
        szzs_source["date"] = pd.to_datetime(szzs_source["date"],format='%Y-%m-%d', errors="coerce").dt.normalize()
        # 按时间倒排序， 1991年第一行
        szzs_source = szzs_source.drop_duplicates("date", keep="last").sort_values("date", ascending=True)
        #清理无效行
        szzs_source = pd.DataFrame.dropna(szzs_source)
        #20天线交叉120天线，szzs_source2是日K线，计算20天和120天交叉，得到各时间段
        szzs_source['SMA20'] = round(szzs_source['上证指数'].rolling(window=20).mean(), 2)
        szzs_source['SMA120'] = round(szzs_source['上证指数'].rolling(window=120).mean(), 2)
        szzs_source = szzs_source.dropna(subset="SMA120", axis=0)  #清理无效行后，原来的索引值跟随删除，出现不连续，重建成连续
        szzs_source = szzs_source.reset_index()
        szzs_source = szzs_source.drop(labels=["index"],axis=1) #会多出一列index，是原来的索引行号，已不需要

        #删除其他列
        bond = bond.drop(labels=["中国国债收益率2年","中国国债收益率5年","中国国债收益率10年-2年","美国国债收益率2年"],axis=1)
        bond = bond.drop(labels=["美国国债收益率10年","美国国债收益率10年-2年","美国国债收益率30年"],axis=1)
        bond = bond.drop(labels=["中国GDP年增率","美国GDP年增率","美国国债收益率5年","中国国债收益率10年"],axis=1)
        #清理无效行
        bond = pd.DataFrame.dropna(bond)
        #改标签名称 "date"
        bond = bond.rename(columns={"日期":"date"})
        #date格式化 将 2026-05-05 改为 2026-05-05
        bond["date"] = pd.to_datetime(bond["date"],format='%Y-%m-%d')
        bond["date"] = pd.to_datetime(bond["date"], errors="coerce").dt.normalize()
        # 按时间倒排序， 1991年第一行
        bond = bond.drop_duplicates("date", keep="last").sort_values("date", ascending=True)

        #加载M2表格
        m2_source = pd.read_csv(M2_SOURCEFILE, encoding="utf-8")
        m2_source["date"] = pd.to_datetime(m2_source["date"], format="%Y-%m-%d")
        m2_source["date"] = pd.to_datetime(m2_source["date"], errors="coerce").dt.normalize()
        #合并 m2_source 和 need_date_list表，写入文件
        m2_bond = pd.merge(m2_source, bond, on="date", how="inner")
        m2_bond = m2_bond.drop(labels=["上海流通","深圳流通","流通市值","M2"],axis=1)
        m2_bond = m2_bond.drop(labels=["M2同比"],axis=1)
        m2_bond = m2_bond.sort_values("date")
        m2_bond = m2_bond.drop_duplicates()
        m2_bond.to_csv(M2_SOURCEFILE, index=False, header=True, encoding="utf-8")  
if __name__ == "__main__":
    main()