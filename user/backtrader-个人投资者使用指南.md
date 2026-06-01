# Backtrader 个人投资者使用指南

> 基于 [hellofxin/backtrader](https://github.com/hellofxin/backtrader) fork 版本 (v1.9.78.123)
>
> 适用场景：ETF / 股票策略回测验证

---

## 目录

1. [项目概述](#1-项目概述)
2. [核心架构](#2-核心架构)
3. [安装与环境配置](#3-安装与环境配置)
4. [快速入门——你的第一个回测](#4-快速入门你的第一个回测)
5. [数据源配置详解](#5-数据源配置详解)
6. [策略开发指南](#6-策略开发指南)
7. [Cerebro 回测引擎详解](#7-cerebro-回测引擎详解)
8. [佣金与滑点设置](#8-佣金与滑点设置)
9. [分析器与结果评估](#9-分析器与结果评估)
10. [实战案例](#10-实战案例)
11. [常用技术指标速查](#11-常用技术指标速查)
12. [常见问题与技巧](#12-常见问题与技巧)
13. [参考资源](#13-参考资源)

---

## 1. 项目概述

### 1.1 什么是 Backtrader？

[Backtrader](https://github.com/mementum/backtrader) 是一个用 Python 编写的**回测与实盘交易框架**，由 Daniel Rodriguez 开发，是目前 Python 量化交易领域最成熟、功能最全面的开源回测引擎之一。

**核心能力：**
- 🧪 **策略回测**：在历史数据上模拟交易，验证策略有效性
- 📊 **技术分析**：内置 123+ 种技术指标，支持 TA-Lib 集成
- 📈 **可视化**：完整的图表输出（K线图、指标叠加、资金曲线等）
- 🔬 **参数优化**：支持网格搜索、遗传算法等策略参数优化
- 🏦 **多品种支持**：股票、ETF、期货、外汇等多资产类别
- 💹 **实盘交易**：支持 Interactive Brokers、Oanda 等真实经纪商（需要额外依赖）

### 1.2 这个 Fork 版本的特点

本项目是 `hellofxin` 基于官方 `mementum/backtrader` v1.9.78.123 的 fork，额外包含以下改进：

| 改进项 | 说明 |
|--------|------|
| **Matplotlib 3.7+ 兼容** | 修复了新版本 matplotlib 中 `TickHelper` API 变更导致的兼容问题 |
| **Python 3.9+ 支持** | 修复了 `collections.Iterable` → `collections.abc.Iterable` 兼容性 |
| **暗色主题** | 新增图表暗色主题支持 |
| **模拟订单修复** | 修复了模拟订单（simulated orders）的若干错误 |
| **Yahoo 数据修复** | 修复了 Yahoo Finance 数据 crumb 问题 |
| **实盘数据修复** | 修复了 live feed 的若干边界情况 |

### 1.3 版本号说明

版本号格式为 `X.Y.Z.I`，当前版本 **1.9.78.123**：

- **X=1**：主版本号（稳定）
- **Y=9**：次版本号（新功能）
- **Z=78**：修订号（Bug修复、小改动）
- **I=123**：内置指标数量

---

## 2. 核心架构

Backtrader 采用**组件化架构**，各组件通过 `Cerebro`（西班牙语"大脑"）引擎串联：

```
┌──────────────────────────────────────────────────────────────────┐
│                           Cerebro (大脑)                          │
│                       回测引擎 / 总控制器                          │
├────────────┬────────────┬────────────┬────────────┬──────────────┤
│   Data Feed │  Strategy  │   Broker   │  Analyzer  │    Plot      │
│   数据源    │   策略     │   券商模拟  │  分析器    │   可视化     │
├────────────┼────────────┼────────────┼────────────┼──────────────┤
│ • CSV文件   │ • 自定义策略│ • 佣金计算  │ • 收益率    │ • K线图      │
│ • Pandas    │ • 信号策略  │ • 订单执行  │ • 夏普比率  │ • 资金曲线   │
│ • Yahoo     │ • 指标计算  │ • 滑点模拟  │ • 最大回撤  │ • 指标叠加   │
│ • 在线API   │ • 仓位管理  │ • 资金管理  │ • 交易分析  │ • 买卖标记   │
└────────────┴────────────┴────────────┴────────────┴──────────────┘
```

### 2.1 各组件职责

| 组件 | 核心类 | 作用 |
|------|--------|------|
| **Cerebro** | `bt.Cerebro()` | 回测总控制器：添加数据、策略、设置资金、佣金，执行回测 |
| **Strategy** | `bt.Strategy` | 策略基类：你需要继承它并实现你的交易逻辑 |
| **Data Feed** | `bt.feeds.*` | 数据源：提供 OHLC（开高低收）价格数据 |
| **Broker** | `bt.brokers.BackBroker` | 模拟券商：处理订单执行、佣金、资金管理 |
| **Indicator** | `bt.ind.*` | 技术指标：如均线、MACD、RSI 等 |
| **Analyzer** | `bt.analyzers.*` | 分析器：计算收益率、夏普比率、回撤等 |
| **Sizer** | `bt.sizers.*` | 仓位管理：控制每次交易的买入数量 |
| **Observer** | `bt.observers.*` | 观察器：在图表上叠加资金曲线、买卖点等信息 |

---

## 3. 安装与环境配置

### 3.1 基础安装

Backtrader 本身**零外部依赖**，安装非常简单：

```bash
# 从 PyPI 安装（基础版，不含绘图）
pip install backtrader

# 从 PyPI 安装（含 matplotlib 绘图支持）
pip install backtrader[plotting]

# 安装本 fork 版本（从源码）
git clone https://github.com/hellofxin/backtrader.git
cd backtrader
pip install -e .
```

### 3.2 推荐完整环境

对于个人投资者，建议安装以下完整环境：

```bash
pip install backtrader[plotting]
pip install pandas
pip install yfinance          # Yahoo Finance 数据（美股/港股）
pip install akshare           # A股/ETF 数据（推荐国内投资者）
pip install tushare           # A股数据（备选，需要 token）
pip install ta-lib            # 高级技术分析库（可选，编译较复杂）
pip install pyfolio           # 专业的投资组合分析（可选）
pip install jupyter           # Jupyter Notebook 交互式回测（推荐）
```

### 3.3 验证安装

```python
import backtrader as bt
print(f"Backtrader 版本: {bt.__version__}")
# 输出: Backtrader 版本: 1.9.78.123

# 测试基本功能
cerebro = bt.Cerebro()
cerebro.addstrategy(bt.Strategy)
print("Cerebro 初始化成功！")
```

### 3.4 IDE 配置 (VS Code)

本项目已包含 `.vscode/settings.json`，自动配置了虚拟环境路径。直接使用 VS Code 打开项目目录即可。

> **提示：** 对于策略开发，强烈推荐使用 Jupyter Notebook，可以逐步调试策略逻辑并即时查看图表结果。

---

## 4. 快速入门——你的第一个回测

### 4.1 最简双均线策略（15 行代码）

```python
from datetime import datetime
import backtrader as bt

# 1. 定义策略：当10日均线上穿30日均线时买入，下穿时卖出
class SmaCross(bt.SignalStrategy):
    def __init__(self):
        sma1 = bt.ind.SMA(period=10)      # 10日均线
        sma2 = bt.ind.SMA(period=30)      # 30日均线
        crossover = bt.ind.CrossOver(sma1, sma2)
        self.signal_add(bt.SIGNAL_LONG, crossover)

# 2. 创建回测引擎
cerebro = bt.Cerebro()

# 3. 添加策略
cerebro.addstrategy(SmaCross)

# 4. 获取数据（Yahoo Finance，适用于美股）
data = bt.feeds.YahooFinanceData(
    dataname='SPY',                          # SPY ETF
    fromdate=datetime(2020, 1, 1),
    todate=datetime(2023, 12, 31)
)
cerebro.adddata(data)

# 5. 设置初始资金
cerebro.broker.setcash(100000.0)            # 初始资金 10 万

# 6. 运行回测
print(f'初始资金: {cerebro.broker.getvalue():.2f}')
cerebro.run()
print(f'最终资金: {cerebro.broker.getvalue():.2f}')

# 7. 绘制图表
cerebro.plot()
```

### 4.2 运行结果解读

运行上面的代码后，你会看到：
1. **K线图**：价格走势与买卖点标记（绿色三角=买入，红色三角=卖出）
2. **资金曲线**：账户资产随时间的变化
3. **买卖记录**：每次交易的盈亏情况
4. **控制台输出**：初始资金和最终资金

---

## 5. 数据源配置详解

数据是回测的基础。Backtrader 支持多种数据源，对于个人投资者，以下是常用方式：

### 5.1 方式一：Pandas DataFrame（最推荐）

这是最灵活的方式，可以从任何数据来源（AKShare、Tushare、CSV 文件、数据库等）获取数据后传入。

```python
import backtrader as bt
import pandas as pd

# 示例：从 CSV 读取数据
df = pd.read_csv('etf_510050.csv', index_col=0, parse_dates=True)
# DataFrame 必须包含以下列：open, high, low, close, volume
# （列名可自定义映射，见下方说明）

class MyPandasData(bt.feeds.PandasData):
    """自定义 Pandas 数据源，映射中文列名"""
    params = (
        ('datetime', None),      # None 表示使用 DataFrame 的 index
        ('open', 'open'),
        ('high', 'high'),
        ('low', 'low'),
        ('close', 'close'),
        ('volume', 'volume'),
        ('openinterest', -1),    # -1 表示不使用该列
    )

data = MyPandasData(dataname=df)
```

**中文列名映射示例：**

```python
# 如果 DataFrame 的列名是中文（从 AKShare 获取的数据）
class AShareData(bt.feeds.PandasData):
    params = (
        ('datetime', None),
        ('open', '开盘'),
        ('high', '最高'),
        ('low', '最低'),
        ('close', '收盘'),
        ('volume', '成交量'),
        ('openinterest', -1),
    )
```

### 5.2 方式二：AKShare 获取 A股/ETF 数据（国内投资者首选）

```python
import akshare as ak
import backtrader as bt
import pandas as pd
from datetime import datetime

# 获取 ETF 历史数据 - 以上证50ETF(510050)为例
df = ak.fund_etf_hist_em(
    symbol='510050',
    period='daily',
    start_date='20200101',
    end_date='20231231',
    adjust='qfq'  # 前复权
)

# 重命名列以匹配 backtrader 要求
df.rename(columns={
    '日期': 'datetime',
    '开盘': 'open',
    '最高': 'high',
    '最低': 'low',
    '收盘': 'close',
    '成交量': 'volume',
}, inplace=True)
df['datetime'] = pd.to_datetime(df['datetime'])
df.set_index('datetime', inplace=True)

# 创建数据源
data = bt.feeds.PandasData(dataname=df)
cerebro.adddata(data)
```

### 5.3 方式三：CSV 文件（数据已下载到本地）

本项目 `datas/` 目录下已有示例数据文件，格式为 OHLC CSV：

```python
import backtrader as bt
import backtrader.feeds as btfeeds

# 使用 Backtrader 原生 CSV 格式
data = btfeeds.BacktraderCSVData(
    dataname='datas/2006-day-001.txt'
)

# 或使用通用 CSV（需要指定列映射）
data = btfeeds.GenericCSVData(
    dataname='my_stock_data.csv',
    datetime=0,     # 第0列是日期
    open=1,         # 第1列是开盘价
    high=2,         # 第2列是最高价
    low=3,          # 第3列是最低价
    close=4,        # 第4列是收盘价
    volume=5,       # 第5列是成交量
    openinterest=-1,# 不使用未平仓量
    dtformat='%Y-%m-%d',
)
```

### 5.4 方式四：Yahoo Finance（美股/港股）

```python
# 在线获取（需要网络）
data = bt.feeds.YahooFinanceData(
    dataname='AAPL',                           # 股票代码
    fromdate=datetime(2020, 1, 1),
    todate=datetime(2023, 12, 31),
    timeframe=bt.TimeFrame.Days,               # 日线数据
)

# 离线读取（先下载 CSV）
data = bt.feeds.YahooFinanceCSVData(
    dataname='AAPL.csv',
    fromdate=datetime(2020, 1, 1),
    todate=datetime(2023, 12, 31),
)
```

### 5.5 多数据源与多时间周期

Backtrader 支持在同一个策略中使用多个数据源或不同时间周期：

```python
# 多品种：同时回测多只 ETF
cerebro.adddata(data_510050)   # 上证50ETF
cerebro.adddata(data_159915)   # 创业板ETF
cerebro.adddata(data_510300)   # 沪深300ETF

# 多时间周期：日线+周线结合
data_day = bt.feeds.PandasData(dataname=df_day)
cerebro.adddata(data_day)

# 将日线压缩为周线
cerebro.resampledata(data_day, timeframe=bt.TimeFrame.Weeks, compression=1)
```

在策略中引用多个数据源：

```python
class MultiAssetStrategy(bt.Strategy):
    def __init__(self):
        # self.datas[0] 是第一个添加的数据，self.datas[1] 是第二个，以此类推
        self.sma0 = bt.ind.SMA(self.datas[0], period=20)
        self.sma1 = bt.ind.SMA(self.datas[1], period=20)

    def next(self):
        # 对每个数据源分别判断
        for i, data in enumerate(self.datas):
            if data.close[0] > self.sma0[0]:  # 需要根据实际情况修改
                self.buy(data=data)
```

---

## 6. 策略开发指南

### 6.1 策略基类 `bt.Strategy`

所有策略必须继承 `bt.Strategy` 并实现关键方法：

```python
import backtrader as bt

class MyStrategy(bt.Strategy):
    # ------ 策略参数（可被优化）------
    params = (
        ('period', 20),
        ('stake', 100),     # 每次交易数量
    )

    # ------ 初始化（只执行一次）------
    def __init__(self):
        # 在这里创建指标
        self.sma = bt.ind.SMA(self.data.close, period=self.params.period)
        self.rsi = bt.ind.RSI(self.data.close, period=14)

    # ------ 每个 Bar 前调用（可选）------
    def nextstart(self):
        # 仅在第一个 bar 调用，跳过指标未就绪的预热期
        pass

    # ------ 每个 Bar 调用一次（核心逻辑）------
    def next(self):
        # 检查是否有持仓
        if not self.position:
            # 没有持仓，判断买入条件
            if self.data.close[0] > self.sma[0] and self.rsi[0] < 70:
                self.buy(size=self.params.stake)
        else:
            # 有持仓，判断卖出条件
            if self.data.close[0] < self.sma[0]:
                self.sell(size=self.params.stake)

    # ------ 交易通知（可选）------
    def notify_order(self, order):
        if order.status in [order.Completed]:
            if order.isbuy():
                print(f'买入执行: {order.executed.price:.2f}')
            else:
                print(f'卖出执行: {order.executed.price:.2f}')

    def notify_trade(self, trade):
        if trade.isclosed:
            print(f'交易盈亏: {trade.pnl:.2f}, 净盈亏: {trade.pnlcomm:.2f}')
```

### 6.2 策略核心方法速查表

| 方法 | 调用时机 | 用途 |
|------|----------|------|
| `__init__()` | 策略创建时，仅一次 | 创建指标、初始化变量 |
| `start()` | 回测开始前，仅一次 | 初始化状态 |
| `nextstart()` | 第一个 bar，仅一次 | 跳过预热期后的首次执行 |
| `next()` | 每个 bar 一次 | **核心逻辑，写买卖信号** |
| `stop()` | 回测结束后，仅一次 | 清理工作 |
| `notify_order(order)` | 订单状态变化时 | 监控订单（成交/取消/拒绝） |
| `notify_trade(trade)` | 交易状态变化时 | 监控完整交易（开仓到平仓） |
| `notify_cashvalue(cash, value)` | 资金/市值变化时 | 资金管理 |
| `notify_timer(when, *args)` | 定时器触发时 | 基于时间的操作 |

### 6.3 订单类型

```python
# 市价单（最常用）
self.buy()                          # 立即以市价买入
self.sell()                         # 立即以市价卖出
self.close()                        # 平掉所有仓位

# 限价单
self.buy(exectype=bt.Order.Limit, price=9.50)    # 价格≤9.50时买入

# 止损单
self.sell(exectype=bt.Order.Stop, price=9.00)    # 价格≤9.00时卖出

# 止损限价单
self.sell(exectype=bt.Order.StopLimit, price=9.00, plimit=8.95)

# 跟踪止损单
self.sell(exectype=bt.Order.StopTrail, trailamount=0.50)

# 指定数量和有效期
self.buy(size=1000)                               # 买1000股
self.buy(size=1000, valid=datetime(2024, 6, 30))  # 有效期至指定日
self.buy(size=1000, valid=bt.num2date(5))         # 5天后过期
```

### 6.4 仓位管理（Sizers）

Sizer 控制每次交易的买入数量，替代策略中硬编码的 `size` 参数：

```python
import backtrader as bt

# 固定数量
cerebro.addsizer(bt.sizers.FixedSize, stake=100)

# 固定百分比（每次用可用资金的百分比买入）
cerebro.addsizer(bt.sizers.PercentSizer, percents=20)     # 每次用20%

# 全仓买入（All In）
cerebro.addsizer(bt.sizers.AllInSizer)

# 目标百分比（调整仓位至目标占比）
cerebro.addsizer(bt.sizers.PercentSizer, percents=50)     # 保持50%仓位
```

在策略中也可以动态使用 Sizer：

```python
class SmartSizerStrategy(bt.Strategy):
    def __init__(self):
        # 不同条件用不同sizer
        self.setsizer(bt.sizers.PercentSizer, percents=30)
```

**常用 Sizer 列表：**

| Sizer | 说明 | 适用场景 |
|-------|------|----------|
| `FixedSize(stake=100)` | 每次固定100股 | 简单测试 |
| `FixedSizeTarget(stake=100)` | 目标持仓100股 | 仓位再平衡 |
| `PercentSizer(percents=20)` | 每次用可用资金20% | 风险控制 |
| `AllInSizer()` | 全仓买入 | 信号切换 |
| `AllInSizerInt()` | 全仓（整数股） | A股/ETF |

---

## 7. Cerebro 回测引擎详解

### 7.1 Cerebro 完整配置示例

```python
import backtrader as bt

# ===== 创建 Cerebro 引擎 =====
cerebro = bt.Cerebro(
    stdstats=True,      # 使用标准观察器（资金曲线、买卖记录等）
    runonce=True,       # 使用向量化模式（快速回测）
    preload=True,       # 预加载所有数据到内存
    maxcpus=1,          # 优化时使用的CPU数（1=单核）
)

# ===== 添加策略 =====
cerebro.addstrategy(MyStrategy, period=20, stake=100)

# ===== 添加数据 =====
data = bt.feeds.PandasData(dataname=df)
cerebro.adddata(data, name='510050')  # name 用于后续引用

# ===== 设置初始资金 =====
cerebro.broker.setcash(100000.0)       # 初始资金 10万元

# ===== 设置佣金 =====
# A股佣金模型：万2.5佣金 + 千1印花税（卖出）
cerebro.broker.setcommission(
    commission=0.00025,   # 佣金率 万2.5
    margin=False,          # 不是保证金交易
    mult=1.0,              # 乘数
)

# ===== 设置滑点 =====
cerebro.broker.set_slippage_perc(perc=0.001)  # 滑点 0.1%

# ===== 添加分析器 =====
cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe', riskfreerate=0.03)
cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')

# ===== 运行回测 =====
print(f'初始资金: ¥{cerebro.broker.getvalue():,.2f}')
results = cerebro.run()
print(f'最终资金: ¥{cerebro.broker.getvalue():,.2f}')

# ===== 输出分析结果 =====
strat = results[0]
print(f"夏普比率:  {strat.analyzers.sharpe.get_analysis().get('sharperatio', 'N/A')}")
print(f"最大回撤:  {strat.analyzers.drawdown.get_analysis().max.drawdown:.2f}%")
print(f"年化收益率: {strat.analyzers.returns.get_analysis()['rnorm100']:.2f}%")

# ===== 绘制图表 =====
cerebro.plot(
    style='candlestick',   # K线图
    barup='red',           # 阳线颜色（国内习惯红色为涨）
    bardown='green',       # 阴线颜色
    volup='red',
    voldown='green',
    width=16,              # 图表宽度
    height=9,              # 图表高度
)
```

### 7.2 Cerebro 关键方法速查

| 方法 | 说明 |
|------|------|
| `cerebro.addstrategy(Strategy, **params)` | 添加策略及参数 |
| `cerebro.optstrategy(Strategy, param1=range(...))` | 添加策略优化（参数扫描） |
| `cerebro.adddata(data, name='...')` | 添加数据源 |
| `cerebro.resampledata(data, timeframe=..., compression=...)` | 添加重采样数据 |
| `cerebro.broker.setcash(cash)` | 设置初始资金 |
| `cerebro.broker.setcommission(...)` | 设置佣金 |
| `cerebro.broker.set_slippage_*(...)` | 设置滑点 |
| `cerebro.addsizer(Sizer, **params)` | 设置默认仓位管理 |
| `cerebro.addanalyzer(Analyzer, _name='...')` | 添加分析器 |
| `cerebro.addobserver(Observer)` | 添加观察器 |
| `cerebro.addwriter(Writer)` | 添加结果输出 |
| `cerebro.run(**kwargs)` | 执行回测 |
| `cerebro.plot(**kwargs)` | 绘制结果图表 |

---

## 8. 佣金与滑点设置

### 8.1 A股佣金模型

A股交易费用包括：
- **佣金**：通常万1.5 ~ 万3（双向收取，最低5元）
- **印花税**：千1（仅卖出时收取）
- **过户费**：万0.2（双向收取，深市免收）

```python
import backtrader as bt

class AStockCommInfo(bt.CommInfoBase):
    """A股佣金模型（含最低5元佣金限制）"""
    params = (
        ('commission', 0.00025),    # 万2.5 佣金率
        ('stamp_duty', 0.001),      # 千1 印花税（仅卖出）
        ('min_commission', 5.0),    # 最低佣金 5 元
        ('stocklike', True),        # 股票类（整数股交易）
    )

    def _getcommission(self, size, price, pseudoexec):
        # 佣金
        comm = abs(size) * price * self.p.commission
        if comm < self.p.min_commission:
            comm = self.p.min_commission
        # 卖出时加印花税
        if size < 0:  # size < 0 表示卖出
            comm += abs(size) * price * self.p.stamp_duty
        return comm

# 使用
cerebro.broker.addcommissioninfo(AStockCommInfo())
```

### 8.2 ETF 佣金模型

ETF 交易费用更简单：
- **佣金**：通常万1 ~ 万2.5（双向，多数券商取消最低5元限制）
- **免印花税**
- **免过户费**

```python
class ETFCommInfo(bt.CommInfoBase):
    """ETF佣金模型（免印花税，免最低佣金）"""
    params = (
        ('commission', 0.0001),     # 万1 佣金率
        ('stocklike', True),
    )

cerebro.broker.addcommissioninfo(ETFCommInfo())
```

### 8.3 内置佣金方案

```python
import backtrader as bt

# 方式一：使用 setcommission 快速设置
cerebro.broker.setcommission(
    commission=0.00025,      # 万2.5 佣金
    margin=False,
    mult=1.0,
)

# 方式二：使用内置股票佣金类
comminfo = bt.commissions.CommInfo_Stocks_Perc(
    commission=0.00025       # 万2.5 佣金（百分比模式）
)
cerebro.broker.addcommissioninfo(comminfo)
```

### 8.4 滑点设置

滑点模拟真实市场中成交价与预期价的偏差：

```python
# 百分比滑点
cerebro.broker.set_slippage_perc(perc=0.001)   # 滑点 0.1%

# 固定点差滑点
cerebro.broker.set_slippage_fixed(fixed=0.01)   # 每个价位0.01

# 无滑点（理想情况）
cerebro.broker.set_slippage_perc(perc=0.0)
```

---

## 9. 分析器与结果评估

### 9.1 内置分析器

Backtrader 提供丰富的分析器，以下是个人投资者最常用的：

```python
import backtrader as bt

# 添加分析器
cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe',
                     riskfreerate=0.03,        # 无风险利率（国债利率）
                     timeframe=bt.TimeFrame.Days)
cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
cerebro.addanalyzer(bt.analyzers.AnnualReturn, _name='annual')
cerebro.addanalyzer(bt.analyzers.SQN, _name='sqn')          # 系统质量指数
cerebro.addanalyzer(bt.analyzers.Calmar, _name='calmar')    # 卡尔玛比率
cerebro.addanalyzer(bt.analyzers.VWR, _name='vwr')          # 波动率加权收益
cerebro.addanalyzer(bt.analyzers.TimeReturn, _name='timereturn')
cerebro.addanalyzer(bt.analyzers.PyFolio, _name='pyfolio')  # 需安装 pyfolio
```

### 9.2 分析结果提取

```python
# 运行回测
results = cerebro.run()
strat = results[0]

# 夏普比率
sharpe = strat.analyzers.sharpe.get_analysis()
print(f"夏普比率: {sharpe.get('sharperatio', 'N/A'):.2f}")

# 最大回撤
dd = strat.analyzers.drawdown.get_analysis()
print(f"最大回撤: {dd.max.drawdown:.2f}%")
print(f"最大回撤时长: {dd.max.len} 天")

# 收益率
rets = strat.analyzers.returns.get_analysis()
print(f"总收益率:   {rets['rtot']:.2%}")
print(f"年均收益率: {rets['rnorm100']:.2f}%")
print(f"CAGR(年化): {rets['rnorm']:.2%}")

# 交易统计
trades = strat.analyzers.trades.get_analysis()
print(f"总交易次数:  {trades.total.total}")
print(f"盈利次数:    {trades.won.total}")
print(f"亏损次数:    {trades.lost.total}")
print(f"胜率:        {trades.won.total / trades.total.total:.2%}")
print(f"平均盈利:    {trades.won.pnl.average:.2f}")
print(f"平均亏损:    {trades.lost.pnl.average:.2f}")
print(f"盈亏比:      {abs(trades.won.pnl.average / trades.lost.pnl.average):.2f}")
```

### 9.3 策略评价标准

对于个人投资者，评估策略质量建议关注以下核心指标：

| 指标 | 优秀 | 良好 | 一般 | 较差 |
|------|------|------|------|------|
| **夏普比率** | > 2.0 | 1.0 ~ 2.0 | 0.5 ~ 1.0 | < 0.5 |
| **最大回撤** | < 10% | 10% ~ 20% | 20% ~ 30% | > 30% |
| **年化收益率** | > 20% | 10% ~ 20% | 5% ~ 10% | < 5% |
| **胜率** | > 60% | 45% ~ 60% | 35% ~ 45% | < 35% |
| **盈亏比** | > 3.0 | 2.0 ~ 3.0 | 1.0 ~ 2.0 | < 1.0 |
| **卡尔玛比率** | > 3.0 | 1.0 ~ 3.0 | 0.5 ~ 1.0 | < 0.5 |

> **卡尔玛比率** = 年化收益率 / 最大回撤，衡量单位风险回报。比率越高，说明策略在控制回撤的同时获得收益的能力越强。

---

## 10. 实战案例

### 10.1 案例一：ETF 定投策略回测

定投是最适合个人投资者的策略，以下代码演示如何回测 ETF 定投：

```python
import backtrader as bt
import pandas as pd
from datetime import datetime

class ETFRegularInvestment(bt.Strategy):
    """ETF 定期定额投资策略（每月定投）"""
    params = (
        ('monthly_amount', 5000),   # 每月定投金额
    )

    def __init__(self):
        self.month_last = -1        # 记录上一次定投的月份

    def next(self):
        # 获取当前 bar 的月份
        current_month = self.data.datetime.date(0).month

        # 如果是新的月份，执行定投
        if current_month != self.month_last:
            # 计算可买入的股数（ETF 按100股整数倍）
            shares = int(self.params.monthly_amount / self.data.close[0] / 100) * 100
            if shares > 0:
                self.buy(size=shares)
                print(f'定投: {self.data.datetime.date(0)} '
                      f'价格 {self.data.close[0]:.3f} '
                      f'买入 {shares} 股')

            self.month_last = current_month

# ===== 回测设置 =====
cerebro = bt.Cerebro()
cerebro.addstrategy(ETFRegularInvestment, monthly_amount=5000)

# 假设已从 AKShare 获取了数据
# df = ak.fund_etf_hist_em(symbol='510050', period='daily', ...)
# data = bt.feeds.PandasData(dataname=df)

cerebro.adddata(data)
cerebro.broker.setcash(100000.0)     # 初始本金10万
cerebro.broker.setcommission(commission=0.0001)  # ETF 佣金万1

cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')

print(f'初始资金: ¥{cerebro.broker.getvalue():,.2f}')
results = cerebro.run()
strat = results[0]

print(f'最终资金: ¥{cerebro.broker.getvalue():,.2f}')
print(f'总投入:   ¥{cerebro.broker.getvalue() - 100000:,.2f}')
print(f'年化收益: {strat.analyzers.returns.get_analysis()["rnorm100"]:.2f}%')
print(f'最大回撤: {strat.analyzers.drawdown.get_analysis().max.drawdown:.2f}%')

cerebro.plot()
```

### 10.2 案例二：双均线趋势跟踪策略

这是最经典的量化策略，适合 ETF 和个股：

```python
import backtrader as bt

class DualMAStrategy(bt.Strategy):
    """双均线趋势跟踪 + ATR 止损"""
    params = (
        ('fast', 20),       # 快线周期
        ('slow', 60),       # 慢线周期
        ('atr_period', 14), # ATR 周期
        ('atr_mult', 2.0),  # ATR 止损倍数
    )

    def __init__(self):
        self.fast_ma = bt.ind.SMA(self.data.close, period=self.params.fast)
        self.slow_ma = bt.ind.SMA(self.data.close, period=self.params.slow)
        self.crossover = bt.ind.CrossOver(self.fast_ma, self.slow_ma)
        self.atr = bt.ind.ATR(self.data, period=self.params.atr_period)
        self.stop_price = 0  # 止损价

    def next(self):
        if not self.position:
            # 金叉买入
            if self.crossover[0] > 0:
                self.buy()
                self.stop_price = self.data.close[0] - \
                    self.atr[0] * self.params.atr_mult
        else:
            # 死叉卖出 或 触发止损
            if self.crossover[0] < 0 or self.data.close[0] < self.stop_price:
                self.sell()
                self.stop_price = 0

    def notify_order(self, order):
        if order.status == order.Completed and order.isbuy():
            print(f'买入: {self.data.datetime.date(0)} @ {order.executed.price:.2f} '
                  f'止损价: {self.stop_price:.2f}')

# ===== 参数优化 =====
cerebro = bt.Cerebro()
cerebro.adddata(data)
cerebro.broker.setcash(100000.0)
cerebro.broker.setcommission(commission=0.00025)

# 优化快慢线参数组合
cerebro.optstrategy(
    DualMAStrategy,
    fast=range(5, 31, 5),       # 5, 10, 15, 20, 25, 30
    slow=range(30, 91, 15),     # 30, 45, 60, 75, 90
)

cerebro.run(maxcpus=4)          # 多核并行优化
```

### 10.3 案例三：RSI 超买超卖策略

```python
import backtrader as bt

class RSIStrategy(bt.Strategy):
    """RSI 超买超卖策略"""
    params = (
        ('rsi_period', 14),
        ('rsi_oversold', 30),    # 超卖线
        ('rsi_overbought', 70),  # 超买线
        ('rsi_mid', 50),         # 中轴线
    )

    def __init__(self):
        self.rsi = bt.ind.RSI(self.data.close, period=self.params.rsi_period)

    def next(self):
        if not self.position:
            # RSI 从超卖区回到30以上 → 买入
            if self.rsi[-1] < self.params.rsi_oversold and \
               self.rsi[0] > self.params.rsi_oversold:
                self.buy()
        else:
            # RSI 从超买区跌破70 → 卖出
            if self.rsi[-1] > self.params.rsi_overbought and \
               self.rsi[0] < self.params.rsi_overbought:
                self.sell()
```

### 10.4 案例四：网格交易策略

```python
import backtrader as bt

class GridTrading(bt.Strategy):
    """ETF 网格交易策略"""
    params = (
        ('grid_size', 0.05),      # 网格间距 5%
        ('grid_num', 10),         # 网格层数
        ('base_price', None),     # 基准价格（None则使用第一个bar的收盘价）
    )

    def __init__(self):
        self.grid_levels = []
        self.orders_pending = {}  # 记录每层的挂单

    def start(self):
        # 初始化网格层级
        if self.p.base_price is None:
            self.p.base_price = self.data.close[0]
        base = self.p.base_price
        for i in range(1, self.p.grid_num + 1):
            buy_price = base * (1 - i * self.p.grid_size)
            sell_price = base * (1 + i * self.p.grid_size)
            self.grid_levels.append({
                'buy_price': buy_price,
                'sell_price': sell_price,
                'level': i,
            })

    def next(self):
        current_price = self.data.close[0]

        for i, level in enumerate(self.grid_levels):
            # 买入网格：价格跌到买入线
            if current_price <= level['buy_price']:
                if i not in self.orders_pending:
                    self.buy(size=1000, price=level['buy_price'],
                             exectype=bt.Order.Limit)
                    self.orders_pending[i] = 'buy'

            # 卖出网格：价格涨到卖出线
            if current_price >= level['sell_price']:
                if self.position.size > 0 and i not in self.orders_pending:
                    self.sell(size=1000, price=level['sell_price'],
                              exectype=bt.Order.Limit)
                    self.orders_pending[i] = 'sell'
```

### 10.5 案例五：完整的 A股回测模板

以下是一个可以直接使用的完整模板：

```python
"""
完整的 A股 ETF 回测模板
假设数据已通过 AKShare 获取并保存在 DataFrame 中
"""
import backtrader as bt
import pandas as pd
from datetime import datetime

# ==================== 策略定义 ====================
class MyETFStrategy(bt.Strategy):
    params = (
        ('ema_short', 12),
        ('ema_long', 26),
        ('adx_period', 14),
        ('adx_threshold', 25),
    )

    def __init__(self):
        # 趋势指标
        self.ema_short = bt.ind.EMA(period=self.p.ema_short)
        self.ema_long = bt.ind.EMA(period=self.p.ema_long)
        self.macd = bt.ind.MACD()
        # 趋势强度
        self.adx = bt.ind.ADX(period=self.p.adx_period)
        # 成交量
        self.vol_sma = bt.ind.SMA(self.data.volume, period=20)

    def next(self):
        # 无持仓时的买入条件：
        # 1. EMA 多头排列
        # 2. ADX > 阈值（趋势明确）
        # 3. MACD 金叉
        # 4. 放量
        if not self.position:
            if (self.ema_short[0] > self.ema_long[0] and
                self.adx[0] > self.p.adx_threshold and
                self.macd.macd[0] > self.macd.signal[0] and
                self.macd.macd[-1] <= self.macd.signal[-1] and
                self.data.volume[0] > self.vol_sma[0] * 1.5):
                self.buy()

        # 有持仓时的卖出条件：
        # 1. EMA 空头排列 或 ADX 趋势转弱 或 MACD 死叉
        else:
            if (self.ema_short[0] < self.ema_long[0] or
                self.adx[0] < 20 or
                self.macd.macd[0] < self.macd.signal[0]):
                self.sell()

    def notify_order(self, order):
        if order.status == order.Completed:
            action = '买入' if order.isbuy() else '卖出'
            print(f'{self.data.datetime.date(0)} {action} '
                  f'{order.executed.size}股 @ {order.executed.price:.3f}')

    def notify_trade(self, trade):
        if trade.isclosed:
            print(f'交易完成: 盈亏 {trade.pnl:.2f}, 净盈亏 {trade.pnlcomm:.2f}')


# ==================== 主程序 ====================
if __name__ == '__main__':
    # 1. 加载数据
    df = pd.read_csv('datas/etf_data.csv', index_col=0, parse_dates=True)

    # 2. 创建回测引擎
    cerebro = bt.Cerebro(stdstats=True)

    # 3. 添加数据
    data = bt.feeds.PandasData(dataname=df)
    cerebro.adddata(data, name='510050')

    # 4. 设置资金
    cerebro.broker.setcash(100000.0)

    # 5. 设置佣金（A股 ETF）
    cerebro.broker.setcommission(commission=0.0001)

    # 6. 设置滑点
    cerebro.broker.set_slippage_perc(perc=0.0005)

    # 7. 设置仓位管理
    cerebro.addsizer(bt.sizers.PercentSizer, percents=20)

    # 8. 添加策略
    cerebro.addstrategy(MyETFStrategy)

    # 9. 添加分析器
    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='dd')
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')

    # 10. 运行
    init_cash = cerebro.broker.getvalue()
    results = cerebro.run()
    final_cash = cerebro.broker.getvalue()

    # 11. 输出结果
    print(f'\n{"="*50}')
    print(f'回测结果概要')
    print(f'{"="*50}')
    print(f'初始资金: ¥{init_cash:,.2f}')
    print(f'最终资金: ¥{final_cash:,.2f}')
    print(f'总收益率: {(final_cash/init_cash - 1)*100:.2f}%')

    strat = results[0]
    print(f'夏普比率: {strat.analyzers.sharpe.get_analysis().get("sharperatio", "N/A")}')
    print(f'最大回撤: {strat.analyzers.dd.get_analysis().max.drawdown:.2f}%')
    print(f'年化收益: {strat.analyzers.returns.get_analysis()["rnorm100"]:.2f}%')

    ta = strat.analyzers.trades.get_analysis()
    print(f'总交易数: {ta.total.total}')
    print(f'胜率:     {ta.won.total/ta.total.total*100:.1f}%' if ta.total.total > 0 else '胜率: N/A')

    # 12. 绘图
    cerebro.plot(style='candlestick', barup='red', bardown='green')
```

---

## 11. 常用技术指标速查

Backtrader 内置了 **123+ 种技术指标**，以下是个人投资者最常用的：

### 11.1 趋势类指标

```python
# 均线族
bt.ind.SMA(period=20)         # 简单移动平均
bt.ind.EMA(period=20)         # 指数移动平均
bt.ind.WMA(period=20)         # 加权移动平均
bt.ind.DEMA(period=20)        # 双指数移动平均
bt.ind.KAMA(period=20)        # 考夫曼自适应移动平均
bt.ind.HMA(period=20)         # Hull 移动平均

# 布林带
bt.ind.BollingerBands(period=20, devfactor=2.0)
# 返回: bb.lines.top, bb.lines.mid, bb.lines.bot

# 抛物线 SAR
bt.ind.ParabolicSAR()

# 一目均衡表
bt.ind.Ichimoku()
```

### 11.2 动量/震荡类指标

```python
# RSI 系列
bt.ind.RSI(period=14)          # 相对强弱指数
bt.ind.RSI_Safe(period=14)     # 安全版 RSI（防除零）

# MACD
bt.ind.MACD(fast=12, slow=26, signal=9)
# 返回: macd.lines.macd, macd.lines.signal (MACD线、信号线)

# 随机指标
bt.ind.Stochastic(period=14, period_dfast=3)
# 返回: stoch.lines.percK, stoch.lines.percD

# 动量
bt.ind.Momentum(period=12)
bt.ind.RateOfChange(period=12)   # ROC 变化率

# 其他常用
bt.ind.CCI(period=20)            # 商品通道指数
bt.ind.WilliamsR(period=14)      # 威廉指标
bt.ind.AwesomeOscillator()       # AO 指标
```

### 11.3 波动/成交量类指标

```python
bt.ind.ATR(period=14)            # 平均真实波幅
bt.ind.StdDev(period=20)         # 标准差
bt.ind.OBV()                     # 能量潮（On Balance Volume）
```

### 11.4 方向性指标

```python
bt.ind.ADX(period=14)            # 平均趋向指数
bt.ind.PlusDI(period=14)         # +DI
bt.ind.MinusDI(period=14)        # -DI
```

### 11.5 信号工具

```python
# 交叉检测
bt.ind.CrossOver(line1, line2)   # 上穿 = 1，下穿 = -1，无 = 0
bt.ind.CrossUp(line1, line2)     # 仅检测上穿
bt.ind.CrossDown(line1, line2)   # 仅检测下穿

# 最高/最低
bt.ind.Highest(self.data.close, period=20)
bt.ind.Lowest(self.data.close, period=20)
```

### 11.6 自定义指标

```python
class MyCustomIndicator(bt.Indicator):
    """自定义指标示例：价格通道"""
    lines = ('mid', 'top', 'bot')
    params = (('period', 20),)

    def __init__(self):
        self.lines.mid = (bt.ind.Highest(self.data.high, period=self.p.period) +
                          bt.ind.Lowest(self.data.low, period=self.p.period)) / 2.0
        self.lines.top = self.l.mid * 1.02
        self.lines.bot = self.l.mid * 0.98
```

---

## 12. 常见问题与技巧

### 12.1 数据相关问题

**Q: 为什么策略没有产生任何交易？**
- 检查是否有足够的预热数据（`nextstart` vs `next`）
- 确认买卖条件是否合理（可能太严格导致永远不触发）
- 检查佣金+滑点是否过高导致无法盈利

**Q: 如何排除指标未就绪的预热期？**
```python
def nextstart(self):
    # 只在指标所有值就绪后才开始交易
    self.next()

# 或在 next() 中检查
def next(self):
    if len(self) < self.params.slow:  # 跳过预热期
        return
    # ... 交易逻辑
```

**Q: 如何处理复权问题？**
- 使用前复权或后复权数据
- AKShare 的 `adjust='qfq'`（前复权）、`adjust='hfq'`（后复权）
- 不复权数据会导致分红除权后的价格跳空

### 12.2 性能优化

**Q: 回测很慢怎么办？**

```python
# 使用向量化模式（默认，最快）
cerebro = bt.Cerebro(runonce=True, preload=True)

# 优化时使用多核
cerebro.optstrategy(MyStrategy, param1=range(...))
cerebro.run(maxcpus=4)   # 使用4核并行

# 关闭不必要的绘图开销
cerebro = bt.Cerebro(stdstats=False)
```

### 12.3 参数优化

**Q: 如何做策略参数优化？**

```python
# 方式一：optstrategy（自动遍历所有组合）
cerebro.optstrategy(
    MyStrategy,
    fast=range(5, 40, 5),
    slow=range(20, 100, 10),
    rsi_period=[7, 14, 21],
)

# 方式二：手动循环（更灵活）
best_sharpe = -999
best_params = None
for fast in range(5, 40, 5):
    for slow in range(20, 100, 10):
        cerebro = bt.Cerebro()
        cerebro.addstrategy(MyStrategy, fast=fast, slow=slow)
        cerebro.adddata(data)
        cerebro.broker.setcash(100000)
        cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')
        results = cerebro.run()
        sharpe = results[0].analyzers.sharpe.get_analysis()['sharperatio']
        if sharpe and sharpe > best_sharpe:
            best_sharpe = sharpe
            best_params = (fast, slow)

print(f'最优参数: fast={best_params[0]}, slow={best_params[1]}, 夏普={best_sharpe:.2f}')
```

**⚠️ 过拟合警告：** 参数优化容易导致过拟合（曲线拟合）。建议：
- 将数据分为**样本内**（训练）和**样本外**（测试）两段
- 在样本内优化参数，在样本外验证
- 参数不宜过多（2~3个为宜）
- 关注参数稳定性（相邻参数的结果是否平滑）

### 12.4 调试技巧

```python
# 1. 打印每根K线的状态
def next(self):
    self.log(f'日期: {self.data.datetime.date(0)}, '
             f'收盘: {self.data.close[0]:.2f}, '
             f'仓位: {self.position.size}')

# 2. 使用 notify_order 跟踪订单
def notify_order(self, order):
    status_map = {
        order.Created: '已创建',
        order.Submitted: '已提交',
        order.Accepted: '已接受',
        order.Completed: '已完成',
        order.Canceled: '已取消',
        order.Rejected: '已拒绝',
        order.Margin: '保证金不足',
    }
    print(f'订单 {order.ref}: {status_map.get(order.status, "未知")}')

# 3. 自定义日志函数
def log(self, txt, dt=None):
    dt = dt or self.data.datetime.date(0)
    print(f'{dt.isoformat()} {txt}')

# 4. 仅在特定日期范围内交易
def next(self):
    current = self.data.datetime.date(0)
    if current < datetime(2020, 1, 1).date():
        return
    # ... 交易逻辑
```

### 12.5 数据平移与偏移

```python
# 访问历史数据
self.data.close[0]    # 当前 bar 的收盘价
self.data.close[-1]   # 上一个 bar 的收盘价
self.data.close[-2]   # 上上个 bar 的收盘价

# 指标值的偏移
sma = bt.ind.SMA(period=20)
sma[0]                # 当前值
sma[-1]               # 上期值

# 比较当前值与上期值
if sma[0] > sma[-1]:  # 均线上升
    pass
```

---

## 13. 参考资源

### 官方资源

| 资源 | 链接 |
|------|------|
| 官方文档 | <http://www.backtrader.com/docu> |
| 指标参考 | <http://www.backtrader.com/docu/indautoref.html> |
| 官方博客 | <http://www.backtrader.com/blog> |
| 社区论坛 | <https://community.backtrader.com> |
| 官方源码仓库 | <https://github.com/mementum/backtrader> |
| 本 Fork 仓库 | <https://github.com/hellofxin/backtrader> |

### 数据获取推荐

| 数据源 | 适用市场 | 安装 |
|--------|----------|------|
| **AKShare** | A股/ETF/基金 | `pip install akshare` |
| **Tushare Pro** | A股（需token） | `pip install tushare` |
| **yfinance** | 美股/港股 | `pip install yfinance` |
| **Baostock** | A股 | `pip install baostock` |
| **Qlib** | A股（自备数据） | `pip install qlib` |

### 进阶学习推荐

1. **《Python 量化交易实战》** - 入门级，有大量 backtrader 实例
2. **《量化交易之路》** - 策略思想与风险管理
3. **Backtrader 官方博客** - 涵盖几乎所有功能的使用详解
4. **QuantConnect / JoinQuant** 社区 - 策略思路参考

---

## 附录：项目目录结构速览

```
backtrader/
├── backtrader/           # 核心框架代码
│   ├── cerebro.py        # 回测引擎（最重要）
│   ├── strategy.py       # 策略基类
│   ├── feed.py           # 数据源基类
│   ├── broker.py         # 模拟券商基类
│   ├── broker/           # 券商实现
│   │   └── bbroker.py    # 回测券商（BackBroker）
│   ├── feeds/            # 数据源实现
│   │   ├── pandafeed.py  # Pandas 数据源 ★
│   │   ├── yahoo.py      # Yahoo Finance
│   │   └── csvgeneric.py # 通用 CSV
│   ├── indicators/       # 技术指标（123+）
│   ├── analyzers/        # 分析器
│   ├── sizers/           # 仓位管理
│   ├── commissions/      # 佣金方案
│   └── observers/        # 观察器（图表叠加）
├── samples/              # 示例策略（70+）
├── datas/                # 示例数据文件
├── tools/                # 工具脚本
└── user/                 # ★ 用户文档与策略（本目录）
```

---

> **免责声明：** 本指南仅供学习和研究使用。量化交易存在风险，历史回测结果不代表未来表现。实际投资前请充分测试并理解策略风险。

---

*文档版本: 1.0 | 基于 backtrader v1.9.78.123 | 更新日期: 2026-06-01*
