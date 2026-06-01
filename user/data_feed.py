#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
backtrader A股/ETF 数据源模块

支持两种数据源:
  1. baostock — A股个股数据（免费、无需token、本地化，当前可用）
  2. akshare  — A股/ETF 数据（需访问东方财富 API，偶有网络限制）

使用方法:
    from user.data_feed import get_stock_data, get_etf_data

    # 获取 A 股数据并转为 backtrader 数据源
    df = get_stock_data('600519', '2020-01-01', '2025-06-01')
    data = make_bt_feed(df)

    # 获取 ETF 数据（需要 AKShare 网络可达时）
    df = get_etf_data('510050', '2020-01-01', '2025-06-01')
    data = make_bt_feed(df)
"""
import pandas as pd
from datetime import datetime
import backtrader as bt


# ══════════════════════════════════════════════════════════════════════
# │ 数据获取
# ══════════════════════════════════════════════════════════════════════

def get_stock_data(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    """
    通过 baostock 获取 A 股日线数据（前复权）。

    参数:
        symbol:   股票代码，如 '600519'(贵州茅台), '000001'(平安银行)
        start_date: 起始日期 'YYYY-MM-DD'
        end_date:   截止日期 'YYYY-MM-DD'

    返回:
        DataFrame, 列: [open, high, low, close, volume]
        index: datetime
    """
    import baostock as bs

    bs.login()

    # 自动推断交易所前缀
    if symbol.startswith('6') or symbol.startswith('9'):
        full_symbol = f'sh.{symbol}'
    elif symbol.startswith('0') or symbol.startswith('3') or symbol.startswith('2'):
        full_symbol = f'sz.{symbol}'
    elif symbol.startswith('8') or symbol.startswith('4'):
        full_symbol = f'bj.{symbol}'
    else:
        full_symbol = f'sh.{symbol}'   # fallback

    # 下载日线数据 (前复权 adjustflag=2)
    rs = bs.query_history_k_data_plus(
        full_symbol,
        'date,open,high,low,close,volume',
        start_date=start_date,   # baostock 接受 'YYYY-MM-DD' 格式
        end_date=end_date,
        frequency='d',
        adjustflag='2',
    )

    # 转为 DataFrame
    rows = []
    while rs.next():
        rows.append(rs.get_row_data())

    bs.logout()

    if not rows:
        raise ValueError(f'未获取到数据: {full_symbol}，请检查代码是否正确')

    df = pd.DataFrame(rows, columns=['date', 'open', 'high', 'low', 'close', 'volume'])
    df['date'] = pd.to_datetime(df['date'])
    for col in ['open', 'high', 'low', 'close', 'volume']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    df.set_index('date', inplace=True)
    df.dropna(inplace=True)

    return df


def get_etf_data(symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    """
    通过 AKShare 获取 ETF 日线数据（前复权）。

    注意: 需要网络能访问东方财富 API (push2his.eastmoney.com)。
    如果当前网络受限，请使用 get_stock_data() 替代。

    参数:
        symbol:   ETF代码，如 '510050'(上证50ETF), '159915'(创业板ETF)
        start_date: 起始日期 'YYYYMMDD'
        end_date:   截止日期 'YYYYMMDD'

    返回:
        DataFrame, 列: [open, high, low, close, volume]
        index: datetime
    """
    try:
        import akshare as ak
    except ImportError:
        raise ImportError(
            '请先安装 akshare:  pip install akshare\n'
            '如果网络受限，可改用 get_stock_data() 获取个股数据'
        )

    df = ak.fund_etf_hist_em(
        symbol=symbol,
        period='daily',
        start_date=start_date,
        end_date=end_date,
        adjust='qfq',   # 前复权
    )

    # AKShare 返回的列名
    col_map = {
        '日期': 'date',
        '开盘': 'open',
        '最高': 'high',
        '最低': 'low',
        '收盘': 'close',
        '成交量': 'volume',
    }
    df.rename(columns=col_map, inplace=True)
    df['date'] = pd.to_datetime(df['date'])
    df.set_index('date', inplace=True)
    for col in ['open', 'high', 'low', 'close', 'volume']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    df.dropna(inplace=True)

    return df


# ══════════════════════════════════════════════════════════════════════
# │ 转换为 backtrader 数据源
# ══════════════════════════════════════════════════════════════════════

def make_bt_feed(df: pd.DataFrame, name: str = '') -> bt.feeds.PandasData:
    """
    将标准 OHLCV DataFrame 转换为 backtrader 数据源。

    参数:
        df:   index=datetime, columns=[open, high, low, close, volume]
        name: 数据源名称（可选）

    返回:
        bt.feeds.PandasData 实例
    """
    return bt.feeds.PandasData(
        dataname=df,
        datetime=None,         # 使用 DataFrame index
        open='open',
        high='high',
        low='low',
        close='close',
        volume='volume',
        openinterest=-1,       # A股无持仓量
        name=name,
    )


# ══════════════════════════════════════════════════════════════════════
# │ 常用 ETF / 股票代码速查
# ══════════════════════════════════════════════════════════════════════

# --- A股宽基ETF (需 AKShare) ---
ETF_CODES = {
    '510050': '上证50ETF',
    '510300': '沪深300ETF',
    '510500': '中证500ETF',
    '159915': '创业板ETF',
    '588000': '科创50ETF',
    '510880': '红利ETF',
    '512880': '证券ETF',
    '512100': '1000ETF',
    '159949': '创业板50ETF',
    '513100': '纳指ETF',
    '513050': '中概互联ETF',
}

# --- A股蓝筹个股 (baostock可用) ---
STOCK_CODES = {
    '600519': '贵州茅台',
    '000858': '五粮液',
    '000001': '平安银行',
    '600036': '招商银行',
    '601318': '中国平安',
    '600276': '恒瑞医药',
    '000333': '美的集团',
    '600900': '长江电力',
    '002415': '海康威视',
    '300750': '宁德时代',
}


# ══════════════════════════════════════════════════════════════════════
# │ 测试入口
# ══════════════════════════════════════════════════════════════════════

if __name__ == '__main__':
    print('=' * 50)
    print('  Data Feed Module Test')
    print('=' * 50)

    # 测试 1: baostock A股
    print()
    print('[1] Testing baostock — 贵州茅台(600519)')
    try:
        df = get_stock_data('600519', '2024-06-01', '2024-12-31')
        print(f'    OK: {len(df)} rows, {df.index[0].date()} ~ {df.index[-1].date()}')
        print(f'    Columns: {list(df.columns)}')
        print(f'    Head:\n{df.head(2)}')
        feed = make_bt_feed(df, name='600519')
        print(f'    Backtrader feed: {type(feed).__name__}')
    except Exception as e:
        print(f'    FAILED: {e}')

    # 测试 2: AKShare ETF
    print()
    print('[2] Testing AKShare — 上证50ETF(510050)')
    try:
        df = get_etf_data('510050', '20240601', '20241231')
        print(f'    OK: {len(df)} rows, {df.index[0].date()} ~ {df.index[-1].date()}')
    except Exception as e:
        print(f'    SKIPPED (network): {e}')

    print()
    print('Done!')
