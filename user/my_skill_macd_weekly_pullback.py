#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
my_skill_macd_weekly_pullback — MACD周线定方向+均线回调+零轴金叉
===================================================================
策略来源: user/my_skills/macd_weekly_pullback.yaml

核心思想: 只做上涨趋势中的"牛回头"。
六步过滤: 周线MACD → EMA20位置 → 回调缩量 → 零轴金叉 → 放量确认 → 仓位执行

用法:
    python user/my_skill_macd_weekly_pullback.py
    或在 Cerebro 中: cerebro.addstrategy(MACDWeeklyPullback)
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

import backtrader as bt
from data_feed import get_stock_data, make_bt_feed


class MACDWeeklyPullback(bt.Strategy):
    """
    MACD 周线定方向 + 均线回调 + 零轴金叉策略（牛回头）

    入场（五条件）:
      1. 周线 MACD 定大势
      2. 股价在 EMA20 上方（允许3日内收复）
      3. 缩量回调至 EMA20 ±2%（至少连续2日缩量）
      4. 日线 DIF > 0 且发生金叉（零轴上方金叉）
      5. 金叉日放量 >= 20日均量 1.5倍

    出场:
      - P0: 收盘 < MA60 → 全清
      - P0: DIF < 0 → 全清
      - P1: 日线死叉 + 周线死叉 → 全清
      - P2: 日线死叉 + 周线金叉 → 卖50%
    """
    params = (
        ('macd_fast', 12),
        ('macd_slow', 26),
        ('macd_sig', 9),
        ('ema_trend', 20),
        ('ma_long', 60),
        ('vol_period', 20),
        ('vol_factor', 1.5),
        ('pullback_lookback', 20),
        ('pullback_pct', 0.02),    # EMA20 ±2%
        ('shrink_days', 1),        # 至少连续缩量天数 (放宽:2→1)
        ('risk_pct', 0.8),
        ('half_risk', 0.4),
    )

    def __init__(self):
        # ── 日线指标 ──
        self.macd_d = bt.ind.MACD(
            self.data0,
            period_me1=self.p.macd_fast,
            period_me2=self.p.macd_slow,
            period_signal=self.p.macd_sig,
        )
        self.mcross_d = bt.ind.CrossOver(self.macd_d.macd, self.macd_d.signal)
        self.ema20 = bt.ind.EMA(self.data0, period=self.p.ema_trend)
        self.ma60 = bt.ind.SMA(self.data0, period=self.p.ma_long)
        self.vol_ma = bt.ind.SMA(self.data0.volume, period=self.p.vol_period)

        # ── 周线指标 ──
        self.macd_w = bt.ind.MACD(
            self.data1,
            period_me1=self.p.macd_fast,
            period_me2=self.p.macd_slow,
            period_signal=self.p.macd_sig,
        )

        self.order = None
        self.trade_count = 0
        self.below_ema_days = 0  # 连续在 EMA20 下方天数

    @property
    def weekly_golden(self):
        return self.macd_w.macd[0] > self.macd_w.signal[0]

    def log(self, txt):
        dt = self.data0.datetime.date(0).isoformat()
        print(f'  {dt}  {txt}')

    def notify_order(self, order):
        if order.status == order.Completed:
            if order.isbuy():
                self.trade_count += 1
                self.log(
                    f'#{self.trade_count} BUY  {int(order.executed.size)}股'
                    f' @ {order.executed.price:.2f}'
                )
            else:
                self.log(
                    f'#{self.trade_count} SELL {int(order.executed.size)}股'
                    f' @ {order.executed.price:.2f}'
                    f' PnL: {order.executed.pnl:,.2f}'
                )
        if not order.alive():
            self.order = None

    def notify_trade(self, trade):
        if trade.isclosed:
            self.log(f'  >>> CLOSED Gross:{trade.pnl:,.2f} Net:{trade.pnlcomm:,.2f}')

    # ── 回调检测 ──
    def check_pullback(self):
        """检测近20日是否有缩量回调至 EMA20 ±2%"""
        pb = self.p.pullback_lookback
        ema = self.ema20[0]
        band = ema * self.p.pullback_pct

        # 找近20日最低价
        low_in_range = min(self.data0.low.get(size=pb))
        high_in_range = max(self.data0.high.get(size=pb))
        pullback_from_high = (high_in_range - low_in_range) / high_in_range

        # 最低价是否触及 EMA20 ± band
        touched_ema = abs(low_in_range - ema) <= band

        # 检查回调期间是否有缩量
        shrink_count = 0
        max_shrink_streak = 0
        current_streak = 0
        for i in range(pb):
            idx = -i
            if idx >= 0:
                continue
            try:
                if self.data0.volume[idx] < self.vol_ma[idx]:
                    current_streak += 1
                    max_shrink_streak = max(max_shrink_streak, current_streak)
                else:
                    current_streak = 0
            except Exception:
                break

        return {
            'touched_ema': touched_ema,
            'shrunk_2days': max_shrink_streak >= self.p.shrink_days,
            'pullback_from_high': pullback_from_high,
            'max_shrink_streak': max_shrink_streak,
        }

    # ── 核心逻辑 ──
    def next(self):
        if self.order:
            return
        if len(self) < self.p.ma_long + 10:
            return

        # 跟踪 EMA20 下方天数
        if self.data0.close[0] < self.ema20[0]:
            self.below_ema_days += 1
        else:
            self.below_ema_days = 0

        # ── 出场判断 ──
        if self.position:
            # P0: DIF < 0 → 全清
            if self.macd_d.macd[0] < 0:
                self.order = self.close()
                self.log('P0: DIF<0 — ALL OUT')
                return

            # P0: 收盘 < MA60 → 全清
            if self.data0.close[0] < self.ma60[0]:
                self.order = self.close()
                self.log('P0: CLOSE<MA60 — ALL OUT')
                return

            # 日线死叉
            if self.mcross_d[0] < 0:
                if not self.weekly_golden:
                    # P1: 日死+周死 → 全清
                    self.order = self.close()
                    self.log('P1: Dual DEAD — ALL OUT')
                else:
                    # P2: 日死+周金 → 卖半仓
                    size = self.position.size // 200 * 100
                    if size >= 100:
                        self.order = self.sell(size=size)
                        self.log(f'P2: Daily dead — SELL HALF ({size})')
            return

        # ── 入场判断 ──
        # Step 1: 日线金叉（必须是零轴上方）
        if self.mcross_d[0] <= 0:
            return
        if self.macd_d.macd[0] <= 0:
            return  # 必须在零轴上方

        # Step 2: EMA20 趋势位置（允许3日内收复）
        if self.below_ema_days > 3:
            return

        # Step 3: 缩量回调确认
        pb = self.check_pullback()
        if not pb['touched_ema']:
            return
        if not pb['shrunk_2days']:
            return

        # Step 4: 放量确认
        if self.data0.volume[0] < self.vol_ma[0] * self.p.vol_factor:
            return

        # Step 5: 仓位执行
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
                f' | Pullback shrink:{pb["max_shrink_streak"]}d'
                f' | Vol:{self.data0.volume[0]/self.vol_ma[0]:.1f}x'
            )


# ══════════════════════════════════════════════════════════════════════
def run():
    SYMBOL = '000001'; NAME = '平安银行'
    START = '2020-01-01'; END = '2025-06-01'
    INIT_CASH = 100000.0

    print(f'获取数据: {NAME}({SYMBOL}) {START}~{END} ...')
    df = get_stock_data(SYMBOL, START, END)
    print(f'获取到 {len(df)} 条日线')

    cerebro = bt.Cerebro(stdstats=True)
    data_daily = make_bt_feed(df, name=f'{SYMBOL}_daily')
    cerebro.adddata(data_daily)
    cerebro.resampledata(data_daily, timeframe=bt.TimeFrame.Weeks,
                         compression=1, name=f'{SYMBOL}_weekly')

    cerebro.addstrategy(MACDWeeklyPullback)
    cerebro.broker.setcash(INIT_CASH)
    cerebro.broker.setcommission(commission=0.00025)

    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe',
                        timeframe=bt.TimeFrame.Years, riskfreerate=0.025)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='dd')
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')

    print(f'\n{"="*56}')
    print(f'  MACD Weekly Pullback — {NAME}({SYMBOL})')
    print(f'{"="*56}')
    print(f'  Init: {INIT_CASH:,.0f}\n')

    results = cerebro.run()
    strat = results[0]
    final = cerebro.broker.getvalue()
    print(f'\n  Final: {final:,.2f}  |  Return: {(final/INIT_CASH-1)*100:.2f}%')

    dd = strat.analyzers.dd.get_analysis()
    rets = strat.analyzers.returns.get_analysis()
    sharpe = strat.analyzers.sharpe.get_analysis()
    trades = strat.analyzers.trades.get_analysis()

    print(f'\n  --- Performance ---')
    print(f'  Sharpe: {sharpe.get("sharperatio","N/A")}')
    print(f'  Annual: {rets.get("rnorm100",0):.2f}%')
    print(f'  Max DD: {dd.max.drawdown:.2f}%')

    try:
        t = trades; total = t.total.closed
        print(f'\n  --- Trades ---')
        print(f'  Total:{total} Won:{t.won.total} Lost:{t.lost.total}')
        if total > 0:
            print(f'  Win%: {t.won.total/total*100:.1f}%')
            print(f'  AvgW: {t.won.pnl.average:,.2f}  AvgL: {t.lost.pnl.average:,.2f}')
    except Exception:
        print('  (no trades)')

    _s = plt.show; plt.show = lambda *a,**k: None
    try:
        figs = cerebro.plot(style='candlestick', barup='red', bardown='green',
                            width=14, height=8)
        for i,fl in enumerate(figs):
            for j,f in enumerate(fl):
                fn = f'user/my_skill_macd_weekly_pullback_{SYMBOL}_{i}_{j}.png'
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
