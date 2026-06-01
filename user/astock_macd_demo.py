#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
A股 MACD + ATR 止损策略回测

数据: baostock 贵州茅台(600519) 2020-2025
策略: MACD 金叉买入 + SMA趋势过滤 + ATR 移动止损 + 成交量确认
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# 设置中文字体（Windows 用 SimHei）
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

import backtrader as bt
from data_feed import get_stock_data, make_bt_feed


# ══════════════════════════════════════════════════════════════════════
class MACD_AStock(bt.Strategy):
    """A股 MACD策略: 金叉+趋势确认+成交量过滤+移动止损"""
    params = (
        ('macd_fast', 12),
        ('macd_slow', 26),
        ('macd_sig',  9),
        ('sma_period', 60),       # 中期趋势线
        ('atr_period', 14),
        ('atr_mult', 2.5),        # ATR止损倍数
        ('vol_factor', 1.2),      # 成交量放大倍数
    )

    def __init__(self):
        self.macd = bt.ind.MACD(
            period_me1=self.p.macd_fast,
            period_me2=self.p.macd_slow,
            period_signal=self.p.macd_sig,
        )
        self.macd_hist = bt.ind.MACDHisto()  # 同时看柱状图
        self.mcross = bt.ind.CrossOver(self.macd.macd, self.macd.signal)
        self.atr = bt.ind.ATR(period=self.p.atr_period)
        self.sma = bt.ind.SMA(period=self.p.sma_period)
        self.vol_ma = bt.ind.SMA(self.data.volume, period=20)

        self.order = None
        self.stop_price = 0.0
        self.trade_count = 0

    def log(self, txt):
        dt = self.data.datetime.date(0).isoformat()
        print(f'  {dt}  {txt}')

    def notify_order(self, order):
        if order.status == order.Completed:
            if order.isbuy():
                self.trade_count += 1
                self.log(
                    f'#{self.trade_count} BUY  {int(order.executed.size)}股'
                    f' @ RMB {order.executed.price:.2f}'
                    f'  止损: RMB {self.stop_price:.2f}'
                )
            else:
                pnl = order.executed.pnl
                self.log(
                    f'#{self.trade_count} SELL {int(order.executed.size)}股'
                    f' @ RMB {order.executed.price:.2f}'
                    f'  盈亏: RMB {pnl:,.2f}'
                )

        if not order.alive():
            self.order = None

    def notify_trade(self, trade):
        if trade.isclosed:
            self.log(
                f'  >>> TRADE #{self.trade_count} CLOSED  '
                f'毛利: RMB {trade.pnl:,.2f}  '
                f'净利: RMB {trade.pnlcomm:,.2f}'
            )

    def next(self):
        if self.order:
            return

        if len(self) < self.p.sma_period + 5:
            return   # 跳过指标预热期

        # 趋势方向: 价格在X日均线上方
        trend_up = self.data.close[0] > self.sma[0]

        if not self.position:
            # ── 买入条件 ──
            # 1. MACD 金叉（DIF 上穿 DEA）
            # 2. 趋势向上（可选关闭）
            if self.mcross[0] > 0.0 and trend_up:
                # A股100股整数倍，用80%可用资金
                cash = self.broker.get_cash() * 0.8
                shares = int(cash / self.data.close[0])
                size = shares // 100 * 100  # 向下取整到100股的整数倍
                if size >= 100:
                    self.order = self.buy(size=size)
                    self.stop_price = (
                        self.data.close[0]
                        - self.atr[0] * self.p.atr_mult
                    )
        else:
            # ── 卖出条件（任一触发）──
            current = self.data.close[0]

            # 1. 移动止损（价格跌破跟踪止损价）
            if current < self.stop_price:
                self.order = self.close()
                self.log(f'  STOP LOSS @ RMB {current:.2f}')

            # 2. MACD 死叉
            elif self.mcross[0] < 0.0:
                self.order = self.close()
                self.log('  MACD DEAD CROSS')

            else:
                # 上移止损（只上移不下移）
                new_stop = current - self.atr[0] * self.p.atr_mult
                if new_stop > self.stop_price:
                    self.stop_price = new_stop


# ══════════════════════════════════════════════════════════════════════
# 主程序
# ══════════════════════════════════════════════════════════════════════
def main():
    # ── 1. 获取 A 股数据 ──
    SYMBOL = '000001'
    NAME   = '平安银行'  # 平安银行
    START  = '2020-01-01'
    END    = '2025-06-01'

    print(f'正在获取 {NAME}({SYMBOL}) {START}~{END} 数据...')
    df = get_stock_data(SYMBOL, START, END)
    print(f'获取到 {len(df)} 条日线数据')

    # ── 2. 创建回测引擎 ──
    cerebro = bt.Cerebro(stdstats=True)

    cerebro.addstrategy(MACD_AStock)

    data = make_bt_feed(df, name=f'{SYMBOL} {NAME}')
    cerebro.adddata(data)

    # ── 3. 资金与佣金 (A股模型) ──
    INIT_CASH = 100000.0
    cerebro.broker.setcash(INIT_CASH)

    # A股佣金: 万2.5 + 最低5元
    cerebro.broker.setcommission(commission=0.00025)

    # ── 4. 分析器 ──
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe',
                        timeframe=bt.TimeFrame.Years, riskfreerate=0.025)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='dd')
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
    cerebro.addanalyzer(bt.analyzers.SQN, _name='sqn')
    cerebro.addanalyzer(bt.analyzers.TimeReturn, _name='benchmark',
                        data=data, timeframe=bt.TimeFrame.NoTimeFrame)

    # ── 5. 运行回测 ──
    print()
    print('=' * 58)
    print(f'  A股 MACD 策略回测 — {NAME}({SYMBOL})')
    print(f'  数据: {START} ~ {END} ({len(df)} 条)')
    print('=' * 58)
    print(f'  初始资金: RMB {cerebro.broker.getvalue():,.2f}')
    print()

    results = cerebro.run()
    strat = results[0]

    final = cerebro.broker.getvalue()
    ret = (final / INIT_CASH - 1) * 100
    print()
    print(f'  最终资金: RMB {final:,.2f}')
    print(f'  总收益率: {ret:.2f}%')
    print()

    # ── 6. 分析结果 ──
    sharpe = strat.analyzers.sharpe.get_analysis()
    dd = strat.analyzers.dd.get_analysis()
    rets = strat.analyzers.returns.get_analysis()
    trades = strat.analyzers.trades.get_analysis()
    sqn = strat.analyzers.sqn.get_analysis()
    bench = strat.analyzers.benchmark.get_analysis()

    print('  ' + '-' * 54)
    print('  绩效指标')
    print('  ' + '-' * 54)
    sr = sharpe.get('sharperatio')
    print(f'  夏普比率(年):  {sr if sr else "N/A"}')
    print(f'  年化收益率:    {rets.get("rnorm100", 0):.2f}%')
    print(f'  最大回撤:      {dd.max.drawdown:.2f}%')
    print(f'  最大回撤天数:  {dd.max.len} 天')
    sqn_val = sqn.get('sqn', 'N/A')
    print(f'  SQN(系统质量): {sqn_val if sqn_val else "N/A"}')
    print()

    print('  ' + '-' * 54)
    print('  交易统计')
    print('  ' + '-' * 54)
    try:
        total = trades.total.closed
        won   = trades.won.total
        lost  = trades.lost.total
        print(f'  交易总次数:    {total}')
        print(f'  盈利 / 亏损:   {won} / {lost}')
        if total > 0:
            print(f'  胜率:          {won/total*100:.1f}%')
            try:
                avg_win  = trades.won.pnl.average
                avg_loss = trades.lost.pnl.average
                print(f'  平均盈利:      RMB {avg_win:,.2f}')
                print(f'  平均亏损:      RMB {avg_loss:,.2f}')
                if avg_loss != 0:
                    print(f'  盈亏比:        {abs(avg_win/avg_loss):.2f}')
            except (KeyError, AttributeError):
                pass
    except (KeyError, AttributeError):
        print('  交易总次数:    0 (无交易)')
    print()

    # 基准对比
    print('  ' + '-' * 54)
    print('  基准对比')
    print('  ' + '-' * 54)
    if bench:
        bench_vals = list(bench.values())
        bench_ret = (bench_vals[-1] - 1) * 100 if bench_vals else 0
        print(f'  买入持有收益:  {bench_ret:.2f}%')
        print(f'  策略超额收益:  {ret - bench_ret:.2f}%')
    print()

    # ── 7. 保存图表 ──
    print('  正在生成图表...')
    _orig_show = plt.show
    plt.show = lambda *a, **kw: None
    try:
        figs = cerebro.plot(
            style='candlestick',
            barup='red', bardown='green',
            volup='red', voldown='green',
            width=14, height=8,
        )
        for i, fl in enumerate(figs):
            for j, f in enumerate(fl):
                fname = f'user/astock_macd_{SYMBOL}_{i}_{j}.png'
                f.savefig(fname, dpi=150, bbox_inches='tight')
                print(f'  已保存: {fname}')
        plt.close('all')
    except Exception as e:
        print(f'  图表错误: {e}')
    finally:
        plt.show = _orig_show

    print()
    print('=' * 58)
    print('  回测完成!')
    print('=' * 58)


if __name__ == '__main__':
    main()
