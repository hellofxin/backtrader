# Backtrader MACD 指标速查手册

> 基于 backtrader v1.9.78.123 | `backtrader/indicators/macd.py`

---

## 目录

1. [MACD 指标概述](#1-macd-指标概述)
2. [快速上手](#2-快速上手)
3. [MACD 类详解](#3-macd-类详解)
4. [MACDHisto 柱状图](#4-macdhisto-柱状图)
5. [MACD 金叉死叉信号](#5-macd-金叉死叉信号)
6. [完整策略模板](#6-完整策略模板)
7. [MACD 与其他指标组合](#7-macd-与其他指标组合)
8. [参数优化](#8-参数优化)
9. [常见问题](#9-常见问题)

---

## 1. MACD 指标概述

### 1.1 原理

MACD（Moving Average Convergence Divergence，指数平滑异同移动平均线）由 Gerald Appel 于 1970 年代提出，是技术分析中最常用的趋势跟踪指标之一。

**三条线：**

```
DIF (MACD线)  = EMA(收盘价, 12) - EMA(收盘价, 26)
DEA (信号线)  = EMA(DIF, 9)
柱状图 (Hist) = DIF - DEA
```

### 1.2 基本用法

| 信号 | 条件 | 含义 |
|------|------|------|
| **金叉** | DIF 上穿 DEA | 看涨信号 → 买入 |
| **死叉** | DIF 下穿 DEA | 看跌信号 → 卖出 |
| **零轴上方** | DIF > 0 | 多头趋势 |
| **零轴下方** | DIF < 0 | 空头趋势 |
| **顶背离** | 价格新高，DIF 未新高 | 见顶信号 |
| **底背离** | 价格新低，DIF 未新低 | 见底信号 |
| **柱状图翻红** | Hist < 0 → Hist > 0 | 动能转多 |
| **柱状图翻绿** | Hist > 0 → Hist < 0 | 动能转空 |

---

## 2. 快速上手

### 2.1 最简用法

```python
import backtrader as bt

class SimpleMACD(bt.Strategy):
    def __init__(self):
        # 一行创建 MACD，使用默认参数 (12, 26, 9)
        self.macd = bt.ind.MACD()

    def next(self):
        # 读取当前值
        dif = self.macd.macd[0]        # DIF 线
        dea = self.macd.signal[0]       # DEA 信号线

        # 金叉买入
        if self.macd.macd[0] > self.macd.signal[0] and \
           self.macd.macd[-1] <= self.macd.signal[-1]:
            self.buy()

        # 死叉卖出
        if self.macd.macd[0] < self.macd.signal[0] and \
           self.macd.macd[-1] >= self.macd.signal[-1]:
            self.sell()
```

### 2.2 自定义参数

```python
# 修改默认参数
macd = bt.ind.MACD(
    period_me1=10,       # 快线周期（默认 12）
    period_me2=30,       # 慢线周期（默认 26）
    period_signal=8,     # 信号线周期（默认 9）
)

# 使用 SMA 代替 EMA 计算 MACD
macd = bt.ind.MACD(
    period_me1=12,
    period_me2=26,
    period_signal=9,
    movav=bt.ind.MovAv.Simple,    # 默认是 MovAv.Exponential
)
```

---

## 3. MACD 类详解

### 3.1 源码定义

```python
# 来源: backtrader/indicators/macd.py

class MACD(Indicator):
    '''
    Moving Average Convergence Divergence.

    Formula:
      - macd = ema(data, period_me1) - ema(data, period_me2)
      - signal = ema(macd, period_signal)
    '''
    lines = ('macd', 'signal',)       # 两条输出线
    params = (
        ('period_me1', 12),           # 快线 EMA 周期
        ('period_me2', 26),           # 慢线 EMA 周期
        ('period_signal', 9),         # 信号线 EMA 周期
        ('movav', MovAv.Exponential), # 移动平均类型
    )

    plotinfo = dict(plothlines=[0.0])         # 在 0 轴画水平线
    plotlines = dict(signal=dict(ls='--'))    # 信号线用虚线
```

### 3.2 参数表

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `period_me1` | int | 12 | 快线 EMA 周期 |
| `period_me2` | int | 26 | 慢线 EMA 周期 |
| `period_signal` | int | 9 | 信号线 EMA 周期 |
| `movav` | MovAv | `MovAv.Exponential` | 移动平均类型 |

**`movav` 可选值：**

| 值 | 说明 | 代码 |
|----|------|------|
| `MovAv.Exponential` | 指数移动平均（默认） | `bt.ind.MovAv.Exponential` |
| `MovAv.Simple` | 简单移动平均 | `bt.ind.MovAv.Simple` |
| `MovAv.Weighted` | 加权移动平均 | `bt.ind.MovAv.Weighted` |
| `MovAv.Smoothed` | 平滑移动平均 | `bt.ind.MovAv.Smoothed` |

### 3.3 输出线 (Lines)

```python
macd = bt.ind.MACD()

# 通过 lines 名访问
macd.lines.macd      # MACD 线（DIF）
macd.lines.signal    # 信号线（DEA）

# 通过属性访问（等效）
macd.macd            # MACD 线
macd.signal          # 信号线

# 取当前值和历史值
macd.macd[0]         # 当前 bar 的 DIF 值
macd.macd[-1]        # 上一根 bar 的 DIF 值
macd.macd[-5]        # 5 根 bar 前的 DIF 值
macd.signal[0]       # 当前 bar 的 DEA 值
```

### 3.4 绘图配置

```python
# plotinfo 和 plotlines 指定了 MACD 子图的显示样式：
#  - 子图自动绘制 0 轴水平线
#  - 信号线用虚线 (ls='--')
#  - MACD 线用实线（默认）

# 自定义绘图样式
macd = bt.ind.MACD(
    plotname='MACD(10,30,8)',    # 图例显示名称
    plotabove=False,              # 子图画在主图下方（默认）
    plot_force=True,              # 强制画图（如果被全局关闭）
)
```

---

## 4. MACDHisto 柱状图

### 4.1 基本用法

`MACDHisto` 是 `MACD` 的子类，自动计算柱状图值：

```python
class MACDHisto(MACD):
    '''
    MACD 柱状图 = macd - signal
    '''
    alias = ('MACDHistogram',)     # 也可以用 bt.ind.MACDHistogram
    lines = ('histo',)              # 新增 histo 线
    plotlines = dict(
        histo=dict(_method='bar',  # 柱状图
                   alpha=0.50,     # 半透明
                   width=1.0)      # 柱宽
    )
```

### 4.2 使用示例

```python
# 创建带柱状图的 MACD
macd_hist = bt.ind.MACDHisto()

# 或使用别名
macd_hist = bt.ind.MACDHistogram()

# 读取三条线
macd_hist.macd[0]       # DIF
macd_hist.signal[0]     # DEA
macd_hist.histo[0]      # 柱状图 = macd - signal

# 柱状图翻红（由负转正）→ 看涨动能增强
if macd_hist.histo[0] > 0 and macd_hist.histo[-1] <= 0:
    print('Histogram turned positive')

# 柱状图翻绿（由正转负）→ 看跌动能增强
if macd_hist.histo[0] < 0 and macd_hist.histo[-1] >= 0:
    print('Histogram turned negative')

# 柱状图收缩（绝对值变小）→ 动能减弱
if abs(macd_hist.histo[0]) < abs(macd_hist.histo[-1]):
    print('Momentum weakening')
```

---

## 5. MACD 金叉死叉信号

### 5.1 使用 CrossOver

`CrossOver` 是检测两线交叉的标准工具：

```python
class MACDCrossStrategy(bt.Strategy):
    def __init__(self):
        self.macd = bt.ind.MACD()
        # CrossOver 返回值: 1=上穿, -1=下穿, 0=无交叉
        self.crossover = bt.ind.CrossOver(self.macd.macd, self.macd.signal)

    def next(self):
        if self.crossover[0] > 0:
            print('MACD 金叉')       # macd 上穿 signal
        elif self.crossover[0] < 0:
            print('MACD 死叉')       # macd 下穿 signal
```

### 5.2 手动检测交叉

```python
def next(self):
    # 金叉：当期 DIF > DEA 且 上期 DIF <= DEA
    if self.macd.macd[0] > self.macd.signal[0] and \
       self.macd.macd[-1] <= self.macd.signal[-1]:
        self.buy()

    # 死叉：当期 DIF < DEA 且 上期 DIF >= DEA
    if self.macd.macd[0] < self.macd.signal[0] and \
       self.macd.macd[-1] >= self.macd.signal[-1]:
        self.sell()
```

### 5.3 零轴交叉

```python
# MACD 线上穿零轴
zero_cross_up = bt.ind.CrossOver(self.macd.macd, 0.0)

# 或使用内置的水平线交叉
class ZeroCrossStrategy(bt.Strategy):
    def __init__(self):
        self.macd = bt.ind.MACD()
        # 与 0 比较
        self.zero_up = bt.ind.CrossUp(self.macd.macd, 0.0)
        self.zero_down = bt.ind.CrossDown(self.macd.macd, 0.0)

    def next(self):
        if self.zero_up[0]:
            print('DIF 上穿零轴 → 趋势转多')
        if self.zero_down[0]:
            print('DIF 下穿零轴 → 趋势转空')
```

---

## 6. 完整策略模板

### 6.1 经典 MACD 金叉死叉策略

```python
import backtrader as bt

class MACDClassic(bt.Strategy):
    """经典 MACD 金叉买入、死叉卖出"""
    params = (
        ('macd_fast', 12),
        ('macd_slow', 26),
        ('macd_sig', 9),
    )

    def __init__(self):
        self.macd = bt.ind.MACD(
            period_me1=self.p.macd_fast,
            period_me2=self.p.macd_slow,
            period_signal=self.p.macd_sig,
        )
        self.crossover = bt.ind.CrossOver(self.macd.macd, self.macd.signal)

    def next(self):
        if not self.position:
            if self.crossover[0] > 0:           # 金叉
                self.buy()
        else:
            if self.crossover[0] < 0:           # 死叉
                self.sell()
```

### 6.2 MACD + 趋势过滤策略

```python
class MACDWithTrend(bt.Strategy):
    """MACD + EMA 趋势过滤：只顺大势方向交易"""
    params = (
        ('macd_fast', 12),
        ('macd_slow', 26),
        ('macd_sig', 9),
        ('trend_ema', 200),        # 长期 EMA 判断大趋势
    )

    def __init__(self):
        self.macd = bt.ind.MACD(
            period_me1=self.p.macd_fast,
            period_me2=self.p.macd_slow,
            period_signal=self.p.macd_sig,
        )
        self.crossover = bt.ind.CrossOver(self.macd.macd, self.macd.signal)
        self.trend_ema = bt.ind.EMA(period=self.p.trend_ema)

    def next(self):
        # 大趋势方向
        uptrend = self.data.close[0] > self.trend_ema[0]

        if not self.position:
            # 只在上升趋势中做多
            if self.crossover[0] > 0 and uptrend:
                self.buy()
        else:
            # 死叉或跌破趋势线 → 离场
            if self.crossover[0] < 0 or not uptrend:
                self.sell()
```

### 6.3 MACD + ATR 动态止损策略

```python
class MACDATRStop(bt.Strategy):
    """MACD 金叉买入 + ATR 移动止损"""
    params = (
        ('macd_fast', 12),
        ('macd_slow', 26),
        ('macd_sig', 9),
        ('atr_period', 14),
        ('atr_mult', 3.0),         # 止损 ATR 倍数
    )

    def __init__(self):
        self.macd = bt.ind.MACD(
            period_me1=self.p.macd_fast,
            period_me2=self.p.macd_slow,
            period_signal=self.p.macd_sig,
        )
        self.crossover = bt.ind.CrossOver(self.macd.macd, self.macd.signal)
        self.atr = bt.ind.ATR(period=self.p.atr_period)
        self.stop_price = 0.0

    def next(self):
        if not self.position:
            if self.crossover[0] > 0:
                self.buy()
                # 初始止损 = 入场价 - N × ATR
                self.stop_price = self.data.close[0] \
                    - self.atr[0] * self.p.atr_mult
        else:
            # 移动止损（只上移不下移）
            new_stop = self.data.close[0] \
                - self.atr[0] * self.p.atr_mult
            if new_stop > self.stop_price:
                self.stop_price = new_stop

            # 触发止损
            if self.data.close[0] < self.stop_price:
                self.sell()
```

### 6.4 MACD 柱状图背离策略

```python
class MACDDivergence(bt.Strategy):
    """MACD 柱状图背离策略"""
    params = (
        ('lookback', 20),          # 回看周期
        ('div_threshold', 0.02),   # 背离阈值
    )

    def __init__(self):
        self.macd_hist = bt.ind.MACDHisto()
        self.price_high = bt.ind.Highest(self.data.close, period=self.p.lookback)
        self.price_low = bt.ind.Lowest(self.data.close, period=self.p.lookback)

    def next(self):
        if len(self) < self.p.lookback + 5:
            return

        # 底背离：价格新低 但 MACD柱 > 前期低点时的MACD柱
        if self.data.close[0] <= self.price_low[0]:
            hist_now = self.macd_hist.histo[0]
            hist_prev_min = min(self.macd_hist.histo.get(size=self.p.lookback))
            if hist_now > hist_prev_min * 1.1:   # 柱状图明显抬高
                if not self.position:
                    self.buy()

        # 顶背离：价格新高 但 MACD柱 < 前期高点时的MACD柱
        if self.data.close[0] >= self.price_high[0]:
            hist_now = self.macd_hist.histo[0]
            hist_prev_max = max(self.macd_hist.histo.get(size=self.p.lookback))
            if hist_now < hist_prev_max * 0.9:   # 柱状图明显降低
                if self.position:
                    self.sell()
```

### 6.5 多时间周期 MACD 共振策略

```python
class MACDMultiTF(bt.Strategy):
    """日线 + 周线 MACD 共振策略"""
    params = (
        ('macd_fast', 12),
        ('macd_slow', 26),
        ('macd_sig', 9),
    )

    def __init__(self):
        # 日线 MACD（data0）
        self.macd_daily = bt.ind.MACD(
            self.data0,
            period_me1=self.p.macd_fast,
            period_me2=self.p.macd_slow,
            period_signal=self.p.macd_sig,
        )

        # 周线 MACD（data1，需提前 resample 或加载周线数据）
        self.macd_weekly = bt.ind.MACD(
            self.data1,
            period_me1=self.p.macd_fast,
            period_me2=self.p.macd_slow,
            period_signal=self.p.macd_sig,
        )

    def next(self):
        if not self.position:
            # 日线和周线同时金叉 → 共振买入
            if (self.macd_daily.macd[0] > self.macd_daily.signal[0] and
                self.macd_daily.macd[-1] <= self.macd_daily.signal[-1] and
                self.macd_weekly.macd[0] > self.macd_weekly.signal[0]):
                self.buy()
        else:
            # 日线死叉 → 离场
            if (self.macd_daily.macd[0] < self.macd_daily.signal[0] and
                self.macd_daily.macd[-1] >= self.macd_daily.signal[-1]):
                self.sell()

# Cerebro 配置:
# data_day = bt.feeds.PandasData(dataname=df_day)
# cerebro.adddata(data_day)                          # data0: 日线
# cerebro.resampledata(data_day,
#     timeframe=bt.TimeFrame.Weeks, compression=1)   # data1: 周线
```

---

## 7. MACD 与其他指标组合

### 7.1 MACD + RSI（动量确认）

```python
def __init__(self):
    self.macd = bt.ind.MACD()
    self.rsi = bt.ind.RSI(period=14)
    self.crossover = bt.ind.CrossOver(self.macd.macd, self.macd.signal)

def next(self):
    if not self.position:
        # MACD 金叉 + RSI 不超买（< 70）→ 买入
        if self.crossover[0] > 0 and self.rsi[0] < 70:
            self.buy()
    else:
        # MACD 死叉 或 RSI 超买（> 80）→ 卖出
        if self.crossover[0] < 0 or self.rsi[0] > 80:
            self.sell()
```

### 7.2 MACD + 成交量确认

```python
def __init__(self):
    self.macd = bt.ind.MACD()
    self.crossover = bt.ind.CrossOver(self.macd.macd, self.macd.signal)
    self.vol_sma = bt.ind.SMA(self.data.volume, period=20)

def next(self):
    if not self.position:
        # MACD 金叉 + 放量（成交量 > 20日均量 × 1.5）
        if (self.crossover[0] > 0 and
            self.data.volume[0] > self.vol_sma[0] * 1.5):
            self.buy()
    else:
        if self.crossover[0] < 0:
            self.sell()
```

### 7.3 MACD + 布林带

```python
def __init__(self):
    self.macd = bt.ind.MACD()
    self.bb = bt.ind.BollingerBands(period=20, devfactor=2.0)
    self.crossover = bt.ind.CrossOver(self.macd.macd, self.macd.signal)

def next(self):
    if not self.position:
        # MACD 金叉 + 价格在布林带中轨附近 → 买入
        if (self.crossover[0] > 0 and
            self.data.close[0] > self.bb.lines.bot[0] and
            self.data.close[0] < self.bb.lines.mid[0] * 1.02):
            self.buy()
    else:
        # MACD 死叉 或 价格突破布林带上轨 → 卖出
        if self.crossover[0] < 0 or self.data.close[0] > self.bb.lines.top[0]:
            self.sell()
```

---

## 8. 参数优化

### 8.1 内置 optstrategy 优化

```python
cerebro = bt.Cerebro()

# 优化 MACD 三参数
cerebro.optstrategy(
    MACDClassic,
    macd_fast=range(8, 21, 2),       # 8, 10, 12, ..., 20
    macd_slow=range(20, 41, 4),      # 20, 24, 28, ..., 40
    macd_sig=range(6, 15, 2),        # 6, 8, 10, 12, 14
)

cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')
results = cerebro.run(maxcpus=4)
```

### 8.2 手动遍历优化（更灵活）

```python
import itertools

best_sharpe = -999
best_params = None
results_list = []

for fast, slow, sig in itertools.product(
    range(8, 21, 2),
    range(20, 41, 4),
    range(6, 15, 2),
):
    if fast >= slow:
        continue   # 快线必须 < 慢线

    cerebro = bt.Cerebro(stdstats=False)
    cerebro.adddata(data)
    cerebro.broker.setcash(100000)
    cerebro.broker.setcommission(commission=0.001)
    cerebro.addstrategy(MACDClassic,
                        macd_fast=fast, macd_slow=slow, macd_sig=sig)
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='dd')

    results = cerebro.run()
    strat = results[0]
    sharpe = strat.analyzers.sharpe.get_analysis().get('sharperatio')

    if sharpe and sharpe > best_sharpe:
        best_sharpe = sharpe
        best_params = (fast, slow, sig)

    results_list.append({
        'fast': fast, 'slow': slow, 'sig': sig,
        'sharpe': sharpe,
    })

print(f'最优参数: MACD({best_params[0]}, {best_params[1]}, {best_params[2]})')
print(f'夏普比率: {best_sharpe:.3f}')
```

### 8.3 常用 MACD 参数组合

| 风格 | 快线 | 慢线 | 信号线 | 适用 |
|------|------|------|--------|------|
| **经典** | 12 | 26 | 9 | 通用（Appel 原版） |
| **短线** | 6 | 19 | 9 | 短线交易，信号更频繁 |
| **中线** | 10 | 30 | 8 | 中线波段 |
| **长线** | 19 | 39 | 9 | 长线趋势跟踪 |
| **日内** | 5 | 13 | 6 | 日内/超短线 |

---

## 9. 常见问题

### 9.1 MACD 在什么市场有效？

| 市场类型 | 有效性 | 说明 |
|----------|--------|------|
| **趋势市** | ⭐⭐⭐⭐⭐ | MACD 本质是趋势指标，趋势市中效果好 |
| **震荡市** | ⭐⭐ | 频繁假信号，金叉死叉反复穿越 |
| **单边牛市** | ⭐⭐⭐ | 能抓住主升浪，但可能过早离场 |
| **单边熊市** | ⭐⭐ | 不做空的话，空仓期长但能避过大跌 |

### 9.2 如何减少 MACD 假信号？

1. **加趋势过滤**：用 200 EMA 或 ADX 过滤
2. **加成交量确认**：只在放量时交易
3. **多周期共振**：日线+周线同时金叉
4. **延迟确认**：金叉后等 1-2 根K线确认
5. **加 RSI 过滤**：避免超买区买入

### 9.3 MACD 和 MACDHisto 的区别

```python
# MACD: 只有两条线
macd = bt.ind.MACD()
macd.macd      # DIF
macd.signal    # DEA
# 无 histo 线

# MACDHisto: 三条线（继承 MACD 的两条 + 柱状图）
macd_h = bt.ind.MACDHisto()
macd_h.macd     # DIF
macd_h.signal   # DEA
macd_h.histo    # 柱状图 = macd - signal
```

### 9.4 历史值访问

```python
macd = bt.ind.MACD()

# 单点访问
macd.macd[0]       # 当前值
macd.macd[-1]      # 上一期
macd.macd[-5]      # 5 期前

# 批量访问（切片，返回 list）
macd.macd.get(size=20)       # 最近 20 个值
macd.macd.get(size=20, ago=5)  # 从 5 期前开始，取 20 个值

# 遍历所有历史值
for val in macd.macd:
    print(val)
```

### 9.5 注意事项

- **预热期**：MACD 需要 `max(period_me2, period_me1 + period_signal)` 个 bar 后才能产生有效值，策略中用 `if len(self) < 30: return` 跳过
- **EMA vs SMA**：默认用 EMA，EMA 比 SMA 对近期价格变化更敏感
- **数据频率**：日线 MACD(12,26,9) 的参数不适用于分钟线，日内需要调整参数
- **信号滞后**：MACD 是滞后指标，金叉出现时价格可能已经走了一段，结合价格行为使用

---

> **源码位置：** `backtrader/indicators/macd.py` (85行)
>
> **相关示例：** `samples/macd-settings/macd-settings.py` ｜ `user/macd_demo.py`
>
> **官方指标参考：** <http://www.backtrader.com/docu/indautoref.html>

---

*文档版本: 1.0 | 基于 backtrader v1.9.78.123 | 更新日期: 2026-06-01*
