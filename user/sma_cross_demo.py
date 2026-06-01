#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
最简双均线策略演示 —— backtrader SMA Crossover
使用本地 CSV 数据 (ORCL 2003-2005)

运行方式:
    python user/sma_cross_demo.py
"""
import matplotlib
matplotlib.use('Agg')          # 非交互后端，避免弹窗

from datetime import datetime
import backtrader as bt
import matplotlib.pyplot as plt


# ══════════════════════════════════════════════════════════════════════
# 1. 定义策略: 10日均线上穿30日均线 → 买入；下穿 → 卖出
# ══════════════════════════════════════════════════════════════════════
class SmaCross(bt.SignalStrategy):
    def __init__(self):
        sma1 = bt.ind.SMA(period=10)          # 10日快线
        sma2 = bt.ind.SMA(period=30)          # 30日慢线
        crossover = bt.ind.CrossOver(sma1, sma2)
        self.signal_add(bt.SIGNAL_LONG, crossover)   # 金叉做多,死叉平仓


# ══════════════════════════════════════════════════════════════════════
# 2. 创建回测引擎并配置
# ══════════════════════════════════════════════════════════════════════
cerebro = bt.Cerebro(stdstats=True, runonce=True)

# -- 添加策略 --
cerebro.addstrategy(SmaCross)

# -- 加载数据 (本地 CSV 替代不稳定的 Yahoo 在线 API) --
data = bt.feeds.YahooFinanceCSVData(
    dataname='datas/orcl-2003-2005.txt',
    fromdate=datetime(2003, 1, 1),
    todate=datetime(2005, 12, 31),
)
cerebro.adddata(data)

# -- 初始资金 --
INIT_CASH = 100000.0
cerebro.broker.setcash(INIT_CASH)

# -- 佣金 (美股: 0.1% 双向) --
cerebro.broker.setcommission(commission=0.001)

# -- 分析器 --
cerebro.addanalyzer(bt.analyzers.SharpeRatio,  _name='sharpe')
cerebro.addanalyzer(bt.analyzers.DrawDown,     _name='dd')
cerebro.addanalyzer(bt.analyzers.Returns,      _name='returns')
cerebro.addanalyzer(bt.analyzers.TradeAnalyzer,_name='trades')


# ══════════════════════════════════════════════════════════════════════
# 3. 运行回测
# ══════════════════════════════════════════════════════════════════════
print('=' * 56)
print('  backtrader SMA Crossover Backtest')
print('  Strategy: 10/30 SMA  |  Symbol: ORCL  |  2003-2005')
print('=' * 56)
print(f'  Initial Cash: $ {cerebro.broker.getvalue():,.2f}')

results = cerebro.run()
strat = results[0]

final_value = cerebro.broker.getvalue()
print(f'  Final Cash:   $ {final_value:,.2f}')
print(f'  Total Return: {(final_value / INIT_CASH - 1) * 100:.2f}%')
print()


# ══════════════════════════════════════════════════════════════════════
# 4. 分析结果
# ══════════════════════════════════════════════════════════════════════
sharpe = strat.analyzers.sharpe.get_analysis()
dd     = strat.analyzers.dd.get_analysis()
rets   = strat.analyzers.returns.get_analysis()
trades = strat.analyzers.trades.get_analysis()

print('-' * 56)
print('  PERFORMANCE METRICS')
print('-' * 56)
sr = sharpe.get('sharperatio')
print(f'  Sharpe Ratio:     {sr if sr else "N/A"}')
print(f'  Annual Return:    {rets.get("rnorm100", 0):.2f}%')
print(f'  Max Drawdown:     {dd.max.drawdown:.2f}%')
print(f'  Max DD Duration:  {dd.max.len} days')
print()

# 交易统计
print('-' * 56)
print('  TRADE STATISTICS')
print('-' * 56)
if hasattr(trades, 'total') and hasattr(trades.total, 'closed'):
    total  = trades.total.closed
    won    = trades.won.total
    lost   = trades.lost.total
    print(f'  Total Trades:     {total}')
    print(f'  Winning Trades:   {won}')
    print(f'  Losing Trades:    {lost}')
    if total > 0:
        print(f'  Win Rate:         {won/total*100:.1f}%')
        if hasattr(trades.won, 'pnl') and hasattr(trades.lost, 'pnl'):
            print(f'  Avg Win:          $ {trades.won.pnl.average:,.2f}')
            print(f'  Avg Loss:         $ {trades.lost.pnl.average:,.2f}')
            if trades.lost.pnl.average != 0:
                print(f'  Profit Factor:    {abs(trades.won.pnl.average/trades.lost.pnl.average):.2f}')
else:
    print('  (no trades or unexpected format)')


# ══════════════════════════════════════════════════════════════════════
# 5. 绘制并保存图表 (绕过 plt.show() 避免在后台环境挂起)
# ══════════════════════════════════════════════════════════════════════
print()
print('-' * 56)
print('  Generating chart...')

# 禁止 show()
_original_show = plt.show
plt.show = lambda *a, **kw: None

try:
    figs = cerebro.plot(
        style='candlestick',
        barup='red',
        bardown='green',
        volup='red',
        voldown='green',
        width=16,
        height=9,
    )

    if figs:
        for i, figlist in enumerate(figs):
            for j, fig in enumerate(figlist):
                fname = f'user/sma_cross_result_{i}_{j}.png'
                fig.savefig(fname, dpi=150, bbox_inches='tight')
                print(f'  Saved: {fname}')
        plt.close('all')
    else:
        print('  (no chart produced)')
except Exception as e:
    print(f'  Chart error (non-fatal): {e}')
finally:
    plt.show = _original_show

print()
print('  Backtest Complete!')
print('=' * 56)
