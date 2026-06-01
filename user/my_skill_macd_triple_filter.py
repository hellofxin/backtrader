#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
my_skill_macd_triple_filter — MACD 三重过滤器策略
===================================================
策略来源: user/my_skills/macd_triple_filter.yaml

核心思想: 大周期定方向，趋势线做确认，成交量验真假。
四重过滤: 周线MACD → 日线金叉 → EMA20趋势 → 放量验证
只做最确定的交易，过滤掉模棱两可的信号。

用法:
    python user/my_skill_macd_triple_filter.py         # 单独运行
    或在 Cerebro 中: cerebro.addstrategy(MACDTripleFilter)
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

import backtrader as bt
from data_feed import get_stock_data, make_bt_feed


class MACDTripleFilter(bt.Strategy):
    """
    MACD 三重过滤器策略

    入场（四条件必须同时满足）:
      1. 周线 MACD 金叉 (DIF > DEA) — 大方向
      2. 日线 MACD 金叉 — 精确介入
      3. 收盘价 > EMA20 — 趋势确认
      4. 成交量 >= 20日均量 1.5倍 — 资金确认

    出场:
      - 日线死叉 + 周线死叉 → 全清
      - 日线死叉 + 周线仍金叉 → 卖50%
      - DIF 下穿零轴 → 无条件全清

    仓位:
      - 周线金叉 → 全仓 (80%资金)
      - 周线死叉 → 半仓 (40%资金)
    """
    params = (
        ('macd_fast', 12),
        ('macd_slow', 26),
        ('macd_sig', 9),
        ('ema_trend', 20),
        ('vol_period', 20),
        ('vol_factor', 1.5),
        ('risk_pct', 0.8),       # 全仓资金比例
        ('half_risk', 0.4),      # 半仓资金比例
    )

    def __init__(self):
        # ── 日线指标 (data0) ──
        self.macd_daily = bt.ind.MACD(
            self.data0,
            period_me1=self.p.macd_fast,
            period_me2=self.p.macd_slow,
            period_signal=self.p.macd_sig,
        )
        self.mcross_daily = bt.ind.CrossOver(
            self.macd_daily.macd, self.macd_daily.signal
        )
        self.ema20 = bt.ind.EMA(self.data0, period=self.p.ema_trend)
        self.vol_ma = bt.ind.SMA(self.data0.volume, period=self.p.vol_period)

        # ── 周线指标 (data1, 需 cerebro.resampledata) ──
        self.macd_weekly = bt.ind.MACD(
            self.data1,
            period_me1=self.p.macd_fast,
            period_me2=self.p.macd_slow,
            period_signal=self.p.macd_sig,
        )
        self.mcross_weekly = bt.ind.CrossOver(
            self.macd_weekly.macd, self.macd_weekly.signal
        )

        self.order = None
        self.trade_count = 0

    # ── 辅助方法 ──
    def log(self, txt):
        dt = self.data0.datetime.date(0).isoformat()
        print(f'  {dt}  {txt}')

    @property
    def weekly_golden(self):
        """周线金叉状态"""
        return self.macd_weekly.macd[0] > self.macd_weekly.signal[0]

    def notify_order(self, order):
        if order.status == order.Completed:
            if order.isbuy():
                self.trade_count += 1
                size = int(order.executed.size)
                self.log(
                    f'#{self.trade_count} BUY  {size}股'
                    f' @ {order.executed.price:.2f}'
                )
            else:
                size = int(order.executed.size)
                self.log(
                    f'#{self.trade_count} SELL {size}股'
                    f' @ {order.executed.price:.2f}'
                    f' PnL: {order.executed.pnl:,.2f}'
                )
        if not order.alive():
            self.order = None

    def notify_trade(self, trade):
        if trade.isclosed:
            self.log(
                f'  >>> CLOSED  Gross: {trade.pnl:,.2f}  '
                f'Net: {trade.pnlcomm:,.2f}'
            )

    # ── 核心逻辑 ──
    def next(self):
        if self.order:
            return
        if len(self) < 60:  # 预热期
            return

        # ── 出场判断 ──
        if self.position:
            # P0: DIF 下穿零轴 → 全清
            if self.macd_daily.macd[0] < 0:
                self.order = self.close()
                self.log('P0: DIF < 0 — ALL OUT')
                return

            # 日线死叉
            if self.mcross_daily[0] < 0:
                if not self.weekly_golden:
                    # P1: 日线死叉 + 周线死叉 → 全清
                    self.order = self.close()
                    self.log('P1: Dual DEAD CROSS — ALL OUT')
                else:
                    # P2: 日线死叉 + 周线金叉 → 减半仓
                    size = self.position.size // 200 * 100
                    if size >= 100:
                        self.order = self.sell(size=size)
                        self.log(f'P2: Daily dead cross — SELL HALF ({size})')
            return

        # ── 入场判断（四重过滤）──
        # 过滤1: 日线金叉
        if self.mcross_daily[0] <= 0:
            return

        # 过滤2: EMA20 趋势确认
        if self.data0.close[0] <= self.ema20[0]:
            return

        # 过滤3: 放量确认
        if self.data0.volume[0] < self.vol_ma[0] * self.p.vol_factor:
            return

        # 过滤4: 周线方向（决定仓位大小）
        if self.weekly_golden:
            risk = self.p.risk_pct
            tag = 'FULL'
        else:
            risk = self.p.half_risk
            tag = 'HALF'

        cash = self.broker.get_cash() * risk
        shares = int(cash / self.data0.close[0])
        size = shares // 100 * 100
        if size >= 100:
            self.order = self.buy(size=size)
            self.log(
                f'#{self.trade_count+1} ENTRY [{tag}] {size}股'
                f' @ {self.data0.close[0]:.2f}'
                f' | Weekly: {"GOLDEN" if self.weekly_golden else "DEAD"}'
                f' | Vol: {self.data0.volume[0]/self.vol_ma[0]:.1f}x'
            )


# ══════════════════════════════════════════════════════════════════════
def run():
    SYMBOL = '000001'
    NAME   = '平安银行'
    START  = '2020-01-01'
    END    = '2025-06-01'
    INIT_CASH = 100000.0

    print(f'获取数据: {NAME}({SYMBOL}) {START}~{END} ...')
    df = get_stock_data(SYMBOL, START, END)
    print(f'获取到 {len(df)} 条日线')

    cerebro = bt.Cerebro(stdstats=True)

    # ── 日线数据 (data0) ──
    data_daily = make_bt_feed(df, name=f'{SYMBOL}_daily')
    cerebro.adddata(data_daily)

    # ── 周线数据 (data1) — 日线压缩为周线 ──
    cerebro.resampledata(
        data_daily,
        timeframe=bt.TimeFrame.Weeks,
        compression=1,
        name=f'{SYMBOL}_weekly',
    )

    cerebro.addstrategy(MACDTripleFilter)
    cerebro.broker.setcash(INIT_CASH)
    cerebro.broker.setcommission(commission=0.00025)

    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe',
                        timeframe=bt.TimeFrame.Years, riskfreerate=0.025)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='dd')
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')

    print()
    print('=' * 56)
    print(f'  MACD Triple Filter — {NAME}({SYMBOL})')
    print('=' * 56)
    print(f'  Init: {INIT_CASH:,.0f}')
    print()

    results = cerebro.run()
    strat = results[0]

    final = cerebro.broker.getvalue()
    ret = (final/INIT_CASH - 1) * 100
    print(f'\n  Final: {final:,.2f}  |  Return: {ret:.2f}%')

    # 分析
    dd = strat.analyzers.dd.get_analysis()
    rets = strat.analyzers.returns.get_analysis()
    sharpe = strat.analyzers.sharpe.get_analysis()
    trades = strat.analyzers.trades.get_analysis()

    print(f'\n  --- Performance ---')
    print(f'  Sharpe(annual): {sharpe.get("sharperatio","N/A")}')
    print(f'  Annual Return:  {rets.get("rnorm100",0):.2f}%')
    print(f'  Max DD:         {dd.max.drawdown:.2f}%')

    try:
        t = trades
        total = t.total.closed
        won = t.won.total
        lost = t.lost.total
        print(f'\n  --- Trades ---')
        print(f'  Total: {total}  |  Won: {won}  |  Lost: {lost}')
        if total > 0:
            print(f'  Win Rate: {won/total*100:.1f}%')
            print(f'  Avg Win:  {t.won.pnl.average:,.2f}')
            print(f'  Avg Loss: {t.lost.pnl.average:,.2f}')
    except Exception:
        print('  (no trades)')

    # 图表
    _s = plt.show
    plt.show = lambda *a,**k: None
    try:
        figs = cerebro.plot(style='candlestick', barup='red', bardown='green',
                            width=14, height=8)
        for i,fl in enumerate(figs):
            for j,f in enumerate(fl):
                fn = f'user/my_skill_macd_triple_filter_{SYMBOL}_{i}_{j}.png'
                f.savefig(fn, dpi=150, bbox_inches='tight')
                print(f'  Chart: {fn}')
        plt.close('all')
    except Exception as e:
        print(f'  Chart err: {e}')
    finally:
        plt.show = _s

    print('\nDone!')


if __name__ == '__main__':
    run()
