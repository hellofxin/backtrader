#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
MACD 策略回测演示
基于 Van K. Tharp《Trade Your Way To Financial Freedom》的思路：
  - MACD 金叉 + SMA 趋势过滤 → 买入
  - ATR 移动止损 → 卖出

数据: ORCL 2005-2014
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from datetime import datetime
import backtrader as bt


# ══════════════════════════════════════════════════════════════════════
# 策略: MACD 金叉买入 + SMA 趋势过滤 + ATR 动态止损
# ══════════════════════════════════════════════════════════════════════
class MACDStrategy(bt.Strategy):
    params = (
        ('macd_fast', 12),        # MACD 快线周期
        ('macd_slow', 26),        # MACD 慢线周期
        ('macd_signal', 9),       # MACD 信号线周期
        ('sma_period', 30),       # SMA 趋势过滤周期
        ('sma_dir', 10),          # SMA 方向回看周期
        ('atr_period', 14),       # ATR 周期
        ('atr_mult', 3.0),        # ATR 止损倍数
        ('alloc', 0.20),          # 每次交易使用资金比例
    )

    def __init__(self):
        # ── MACD ──
        self.macd = bt.ind.MACD(
            period_me1=self.p.macd_fast,
            period_me2=self.p.macd_slow,
            period_signal=self.p.macd_signal,
        )
        # MACD 金叉/死叉
        self.mcross = bt.ind.CrossOver(self.macd.macd, self.macd.signal)

        # ── ATR 用于止损 ──
        self.atr = bt.ind.ATR(period=self.p.atr_period)

        # ── SMA 趋势方向过滤 ──
        self.sma = bt.ind.SMA(period=self.p.sma_period)
        # smadir < 0 表示趋势向下（当前 SMA 值 < N 天前的 SMA 值）
        self.smadir = self.sma - self.sma(-self.p.sma_dir)

        self.order = None
        self.stop_price = 0.0

    def log(self, txt):
        dt = self.data.datetime.date(0)
        print(f'  {dt}  {txt}')

    def notify_order(self, order):
        if order.status == order.Completed:
            if order.isbuy():
                self.log(f'BUY  {order.executed.size} @ {order.executed.price:.2f}  '
                         f'止损: {self.stop_price:.2f}')
            else:
                pnl = order.executed.pnl if hasattr(order.executed, 'pnl') else 0
                self.log(f'SELL {order.executed.size} @ {order.executed.price:.2f}  '
                         f'盈亏: {pnl:.2f}')
        elif order.status in [order.Canceled, order.Margin, order.Rejected]:
            self.log(f'Order Failed: {order.getstatusname()}')

        if not order.alive():
            self.order = None

    def notify_trade(self, trade):
        if trade.isclosed:
            self.log(f'TRADE CLOSED | Gross PnL: {trade.pnl:.2f} | Net PnL: {trade.pnlcomm:.2f}')

    def next(self):
        if self.order:
            return   # 有挂单，等待成交

        if not self.position:
            # ── 买入条件 ──
            # 1. MACD 金叉（macd 线上穿 signal 线）
            # 2. SMA 趋势向下（Tharp 的反转策略：在下跌趋势末期捕捉反转）
            if self.mcross[0] > 0.0 and self.smadir[0] < 0.0:
                # 按可用资金比例计算买入数量
                cashtouse = self.broker.get_cash() * self.p.alloc
                size = cashtouse // self.data.close[0]
                if size > 0:
                    self.order = self.buy(size=size)
                    # 设置初始止损价
                    self.stop_price = self.data.close[0] - self.atr[0] * self.p.atr_mult
        else:
            # ── 卖出条件（移动止损）──
            current = self.data.close[0]

            # 止损触发
            if current < self.stop_price:
                self.order = self.close()
                self.log(f'STOP LOSS @ {current:.2f}')
            else:
                # 向上移动止损（只上移不下移）
                new_stop = current - self.atr[0] * self.p.atr_mult
                if new_stop > self.stop_price:
                    self.stop_price = new_stop


# ══════════════════════════════════════════════════════════════════════
# 主程序
# ══════════════════════════════════════════════════════════════════════
def run(plot=True):
    cerebro = bt.Cerebro(stdstats=True)

    # 策略
    cerebro.addstrategy(
        MACDStrategy,
        macd_fast=12, macd_slow=26, macd_signal=9,
        atr_period=14, atr_mult=3.0,
        sma_period=30, sma_dir=10,
        alloc=0.20,
    )

    # 数据: ORCL 2005-2014 (约10年数据)
    data = bt.feeds.YahooFinanceCSVData(
        dataname='datas/orcl-1995-2014.txt',
        fromdate=datetime(2005, 1, 1),
        todate=datetime(2014, 12, 31),
    )
    cerebro.adddata(data)

    # 初始资金
    INIT_CASH = 50000.0
    cerebro.broker.setcash(INIT_CASH)

    # 佣金 (美股)
    cerebro.broker.setcommission(commission=0.001)

    # 基准收益 (买入持有)
    cerebro.addanalyzer(bt.analyzers.TimeReturn, _name='benchmark',
                        data=data, timeframe=bt.TimeFrame.NoTimeFrame)
    # 策略收益
    cerebro.addanalyzer(bt.analyzers.TimeReturn, _name='strategy_ret',
                        timeframe=bt.TimeFrame.NoTimeFrame)
    # 其他分析
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe',
                        timeframe=bt.TimeFrame.Years, riskfreerate=0.03)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='dd')
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
    cerebro.addanalyzer(bt.analyzers.SQN, _name='sqn')
    cerebro.addobserver(bt.observers.DrawDown)

    # ── 运行 ──
    print()
    print('=' * 60)
    print('  MACD Strategy Backtest (Tharp-inspired)')
    print('  ORCL  2005-2014')
    print('=' * 60)
    print(f'  Initial Cash: $ {cerebro.broker.getvalue():,.2f}')
    print()

    results = cerebro.run()
    strat = results[0]

    final = cerebro.broker.getvalue()
    total_ret = (final / INIT_CASH - 1) * 100
    print(f'  Final Cash:   $ {final:,.2f}')
    print(f'  Total Return: {total_ret:.2f}%')
    print()

    # ── 分析结果 ──
    sharpe = strat.analyzers.sharpe.get_analysis()
    dd = strat.analyzers.dd.get_analysis()
    rets = strat.analyzers.returns.get_analysis()
    trades = strat.analyzers.trades.get_analysis()
    sqn = strat.analyzers.sqn.get_analysis()

    print('  ── Performance ──')
    sr = sharpe.get('sharperatio')
    print(f'  Sharpe Ratio:     {sr if sr else "N/A"}')
    print(f'  Annual Return:    {rets.get("rnorm100", 0):.2f}%')
    print(f'  Max Drawdown:     {dd.max.drawdown:.2f}%')
    print(f'  Max DD Duration:  {dd.max.len} days')
    print(f'  SQN (System Quality): {sqn.get("sqn", "N/A")}')
    print()

    print('  ── Trades ──')
    if hasattr(trades, 'total') and hasattr(trades.total, 'closed'):
        t = trades
        total = t.total.closed
        won, lost = t.won.total, t.lost.total
        print(f'  Total Trades: {total}')
        print(f'  Won: {won}  |  Lost: {lost}')
        if total > 0:
            print(f'  Win Rate:     {won/total*100:.1f}%')
        if hasattr(t.won, 'pnl') and hasattr(t.lost, 'pnl'):
            print(f'  Avg Win:      $ {t.won.pnl.average:,.2f}')
            print(f'  Avg Loss:     $ {t.lost.pnl.average:,.2f}')
            if t.lost.pnl.average != 0:
                pf = abs(t.won.pnl.average / t.lost.pnl.average)
                print(f'  Profit Factor:{pf:.2f}')

    # ── 基准对比 ──
    print()
    print('  ── Benchmark (Buy & Hold ORCL) ──')
    bench = strat.analyzers.benchmark.get_analysis()
    if bench:
        bench_ret = list(bench.values())[-1] if bench else 0
        print(f'  Buy & Hold Return: {(bench_ret - 1) * 100:.2f}%')

    # ── 绘图 ──
    if plot:
        print()
        print('  Generating chart...')
        _orig_show = plt.show
        plt.show = lambda *a, **kw: None
        try:
            figs = cerebro.plot(style='candlestick', barup='red', bardown='green',
                                width=16, height=9)
            for i, fl in enumerate(figs):
                for j, f in enumerate(fl):
                    fname = f'user/macd_result_{i}_{j}.png'
                    f.savefig(fname, dpi=150, bbox_inches='tight')
                    print(f'  Saved: {fname}')
            plt.close('all')
        except Exception as e:
            print(f'  Chart error: {e}')
        finally:
            plt.show = _orig_show

    print()
    print('=' * 60)
    print('  Done!')
    print('=' * 60)


if __name__ == '__main__':
    run(plot=True)
