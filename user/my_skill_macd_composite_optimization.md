# MACD 综合评分策略 — 优化方案

> 当前版本回测: 平安银行 2020-2025, 17笔, 41.2%胜率, +11.25%

---

## 一、当前问题诊断

| 问题 | 表现 | 根因 |
|------|------|------|
| **入场即止损** | 多笔交易次日触发P0 | 买入时MA60/MACD已临界，缺少"均线排列"过滤 |
| **回调因子失效** | ⑤⑥因子几乎总是默认分 (3+5) | 回调检测用当前EMA20比对历史价格，逻辑bug |
| **缺少背离检测** | 无法识别动能衰竭 | 顶背离/底背离完全缺失 |
| **金叉不分质量** | 水上金叉=水下金叉 | ②因子未区分零轴上下 |
| **止盈太死板** | 固定10%/20% | 无移动止盈（趋势跟踪止盈） |
| **均线关系未利用** | MA20/MA60排列无评分 | 多排/空排是重要的趋势确认信号 |

---

## 二、优化方案

### 2.1 新增因子 (7因子 → 9因子, 满分100→120)

| # | 因子 | 分 | 评分规则 |
|---|------|:--:|----------|
| ② | **金叉质量** (改进) | 0-20 | 水上金叉(DIF>0): 满20分; 水下金叉: 满12分; 已金叉状态: 8/4分 |
| ⑤ | **回调确认** (修复) | 0-10 | 修复: 用历史EMA20逐bar比对 |
| ⑧ | **均线排列** (新增) | 0-10 | MA20>MA60且双线向上:10; MA20>MA60:7; 死叉但收敛:3; 死叉发散:0 |
| ⑨ | **MACD柱动能** (新增) | 0-10 | 柱>0且放大:10; 柱>0但缩:6; 柱<0收敛:3; 柱<0放大:0 |
| 🅑 | **底背离加分** (加成) | +0~10 | 近20日价格新低+MACD柱未新低: +8; 次低点确认: +5 |

### 2.2 加权调整

```
满分调整: 100 → 120
S >= 100  (原>=85)
A >= 85   (原>=70)
B >= 70   (原>=55) ← 入场门槛显著提高
C >= 50   (原>=40)
D < 50

仓位对应:
S: 100%/50% | A: 70%/30% | B: 50%/15% | C: 0% | D: 0%
```

### 2.3 出场增强

| 优先级 | 触发条件 | 操作 | 说明 |
|:---:|------|------|------|
| 🔴 P0 | DIF < 0 | 全清 | 不变 |
| 🔴 P0 | Close < MA60 | 全清 | 不变 |
| 🔴 **P0.5** | **MA20 下穿 MA60** | **全清** | **新增: 均线死叉** |
| 🟠 P1 | 日线死叉 + 周线死叉 | 全清 | 不变 |
| 🟠 **P1.5** | **MACD顶背离** | **减70%** | **新增: 顶背离减仓** |
| 🟡 P2 | 日线死叉 + 周线金叉 | 卖50% | 不变 |
| 🟢 P3 | 浮盈>15% + MACD缩量 | 卖30% | 不变 |
| 🟢 P3 | 浮盈>20% | 卖50% | 不变 |
| 🔵 **P4** | **浮盈>10% 启动MA20跟踪** | **跌破MA20卖50%** | **新增: 移动止盈** |

### 2.4 仓位自适应

```python
# ATR波动率调整
vol_ratio = ATR(14) / close
if vol_ratio > 0.04:   # 高波动
    position_pct *= 0.7  # 降仓30%
elif vol_ratio < 0.02: # 低波动
    position_pct *= 1.2  # 加仓20%
```

---

## 三、MACD水上金叉专项

### 3.1 定义

```
水上金叉 = DIF > 0 且 当日 DIF 上穿 DEA
水下金叉 = DIF <= 0 且 当日 DIF 上穿 DEA
```

### 3.2 评分差异

| 金叉类型 | ②因子得分 | ③因子配套 | 总影响 |
|----------|:---:|:---:|:---:|
| **水上金叉** | **20分** | DIF>0 → ③得10-15分 | **30-35分** (强势) |
| 水下金叉 | 12分 | DIF<0但上穿 → ③得5分 | **17分** (中性) |
| 已金叉状态(水上) | 8分 | DIF>0 → ③得10-15分 | **18-23分** (温和) |
| 已金叉状态(水下) | 4分 | DIF<0 → ③得0分 | **4分** (弱势) |

### 3.3 代码逻辑

```python
def score_daily_golden(self):
    dif_above_zero = self.macd_d.macd[0] > 0  # 水上/水下
    in_golden = self.macd_d.macd[0] > self.macd_d.signal[0]

    for i in range(self.p.golden_lookback):
        if self.mcross_d[-i] > 0:  # 找到金叉事件
            days_ago = i
            if dif_above_zero:
                # 水上金叉: 最高分
                base = 20 if days_ago == 0 else (12 if days_ago <= 3 else 6)
                bonus = 5  # 水上额外加分(在总分中体现)
                return base, f'水上金叉{days_ago}日前', bonus
            else:
                base = 12 if days_ago == 0 else (8 if days_ago <= 3 else 4)
                return base, f'水下金叉{days_ago}日前', 0

    # 无近期金叉，按状态给分
    if in_golden and dif_above_zero:
        return 8, '水上金叉状态', 3
    elif in_golden:
        return 4, '水下金叉状态', 0
    return 0, '死叉状态', 0
```

---

## 四、MACD顶背离/底背离

### 4.1 顶背离 (Bearish Divergence) → 出场

```
条件: 近40日内,
  1. 价格创出新高 (close > 前40日最高)
  2. MACD柱状图未创出新高 (histo < 前一次价格高点时的histo)
  
操作: P1.5级 → 减仓70% 或 全清
```

### 4.2 底背离 (Bullish Divergence) → 入场加成

```
条件: 近40日内,
  1. 价格创出新低 (close <= 前40日最低)
  2. MACD柱状图未创出新低 (histo > 前一次价格低点时的histo)

加分: +8分 (作为额外加成, 不计入七因子)
```

### 4.3 检测实现

```python
def detect_divergence(self, lookback=40):
    """检测MACD柱状图背离"""
    closes = list(self.data0.close.get(size=lookback))
    histos = list(self.macd_d.histo.get(size=lookback))
    
    # 找价格和MACD柱的极值点
    price_high = max(closes)
    price_low = min(closes)
    current_close = closes[-1]
    current_histo = histos[-1]
    
    # 顶背离: 价格新高但MACD柱未新高
    if current_close >= price_high * 0.98:
        histo_at_price_high = histos[closes.index(price_high)]
        if current_histo < histo_at_price_high * 0.8:
            return 'bearish_divergence', -8
    
    # 底背离: 价格新低但MACD柱未新低
    if current_close <= price_low * 1.02:
        histo_at_price_low = histos[closes.index(price_low)]
        if current_histo > histo_at_price_low * 1.2:
            return 'bullish_divergence', +8
    
    return None, 0
```

---

## 五、均线排列体系

### 5.1 评分规则

```
EMA20趋势(短期) + MA60趋势(中期) = 均线排列评分

EMA20斜率:  ↑(向上) / →(走平) / ↓(向下)
MA60斜率:   ↑(向上) / →(走平) / ↓(向下)
价格位置:   在EMA20上方/中间/下方

多头排列: 价格 > EMA20 > MA60, 两线向上 → 最强 ★★★★★
多排弱化: 价格 > EMA20 > MA60, 一线走平 → 较强 ★★★★
均线纠缠: 价格在MA20/MA60之间 → 中性 ★★★
空排收敛: 价格 < EMA20 < MA60, 但两线收敛 → 弱转强过渡 ★★
空头发散: 价格 < EMA20 < MA60, 两线向下 → 最弱 ★
```

### 5.2 代码

```python
def score_ma_alignment(self):
    """⑧ 均线排列 (0-10)"""
    price = self.data0.close[0]
    ema20 = self.ema20[0]
    ma60 = self.ma60[0]
    
    ema20_up = self.ema20[0] > self.ema20[-5]
    ma60_up = self.ma60[0] > self.ma60[-5]
    
    if price > ema20 > ma60:
        if ema20_up and ma60_up:
            return 10, '多头排列↑↑'
        return 7, '多头排列'
    elif ema20 > price > ma60:
        return 5, '均线间震荡'
    elif price < ema20 < ma60:
        # 空排但看收敛
        gap = abs(ema20 - ma60) / ma60
        if gap < 0.03:
            return 3, '空排收敛中'
        return 0, '空头发散'
    return 4, '其他排列'
```

---

## 六、移动止盈 (MA20跟踪)

```
启动条件: 浮盈 > 10%
跟踪线:   EMA20
规则:     收盘价跌破 EMA20 → 卖出50%
          之后每跌破一次再卖剩余50%
          或 DIF<0 → 全清(兜底)
```

---

## 七、仓位自适应 (ATR波动率)

```python
def get_position_size_adaptive(self, score, base_pct):
    """ATR波动率自适应仓位调整"""
    atr_ratio = self.atr[0] / self.data0.close[0]
    
    if atr_ratio > 0.05:       # 剧烈波动: 降40%
        adj = 0.6
    elif atr_ratio > 0.035:    # 高波动: 降20%
        adj = 0.8
    elif atr_ratio < 0.015:    # 低波动: 加20%
        adj = 1.2
    else:                      # 正常波动
        adj = 1.0
    
    return base_pct * adj
```

---

## 八、优化优先级排序

| 优先级 | 优化项 | 难度 | 预期效果 | 理由 |
|:---:|------|:--:|------|------|
| 🔴 P0 | ②金叉分水上/水下 | 低 | ⭐⭐⭐⭐ | 回测中多数盈利交易来自水上金叉 |
| 🔴 P0 | ⑧均线排列过滤 | 低 | ⭐⭐⭐⭐⭐ | 可过滤掉"次日即止损"的假信号 |
| 🔴 P0 | C/D级不交易 | 已做 | ⭐⭐⭐⭐⭐ | 已验证有效 |
| 🟡 P1 | 底背离入场加分 | 中 | ⭐⭐⭐ | 在震荡市捕捉反转点 |
| 🟡 P1 | 顶背离出场 | 中 | ⭐⭐⭐ | 避免坐过山车 |
| 🟡 P1 | ⑨MACD柱动能 | 低 | ⭐⭐⭐ | 区分动能增强/衰竭 |
| 🟢 P2 | MA20移动止盈 | 中 | ⭐⭐⭐ | 趋势跟踪，让利润奔跑 |
| 🟢 P2 | ATR自适应仓位 | 低 | ⭐⭐ | 高波动少买，低波动多买 |
| 🔵 P3 | ⑤回调确认修复 | 中 | ⭐⭐ | 当前有逻辑bug，修复后信号更准 |

---

## 九、优化后预期

```
对比 (平安银行 2020-2025):

               当前版本  →  优化后预期
交易次数          17     →   10-12   (更严格)
胜率            41.2%    →   50%+    (质量更高)
收益率         +11.25%   →  +15-20%
最大回撤        11.47%    →  <10%
日均持仓比       中       →  中低    (减少无效持仓)

核心逻辑: 宁可错过，绝不做错。
均线空排+水下金叉的组合 → 一律过滤
水上金叉+多排+放量 → 满仓出击
```
