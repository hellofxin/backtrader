#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
my_skill_macd_composite_scoring — MACD 综合评分策略（旗舰版）
=============================================================
策略来源: user/my_skills/macd_composite_scoring.yaml + MACD综合评分策略_完整手册.md

核心设计: 将二元判断升级为加权评分系统。
  周线定方向（一票否决）→ 七因子打分 → 总分决定仓位 → MA60 兜底风控

用法:
    python user/my_skill_macd_composite_scoring.py
    或在 Cerebro 中: cerebro.addstrategy(MACDCompositeScoring)
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

import backtrader as bt
from data_feed import get_stock_data, make_bt_feed


class MACDCompositeScoring(bt.Strategy):
    """
    MACD 综合评分策略

    七因子 (满分100):
      ① 周线 MACD 方向       (0-20): 金叉+DIF上行=20, 金叉走平=12, 死叉=0
      ② 日线 MACD 金叉       (0-20): 当日金叉=20, 3日内=12, 5日内=6, 超5日=0
      ③ DIF 零轴位置         (0-15): >0且>DEA=15, >0=10, <0上穿=5, <0=0
      ④ EMA20 趋势位置       (0-15): >EMA20且斜率↑=15, >EMA20=10, ±2%=6, <=0
      ⑤ 回调确认             (0-10): 缩量回调至EMA20=10, 回调未缩量=5, 无回调=3
      ⑥ 缩量枯竭             (0-10): 连缩≥2日=10, 1日缩=6, 无缩量=0
      ⑦ 放量确认             (0-10): ≥2.0x=10, ≥1.5x=7, ≥1.2x=4, <1.2x=0

    仓位矩阵 (S/A/B/C/D):
      ≥85 S: 满仓100% | 70-84 A: 70% | 55-69 B: 50%
      40-54 C: 10% 观察仓 | <40 D: 不交易

    出场 (P0→P3):
      P0: DIF<0 或 Close<MA60 → 全清
      P1: 日线死叉 + 周线死叉 → 全清
      P2: 日线死叉 + 周线金叉 → 卖50%
      P3: 浮盈≥15% + MACD缩量 → 卖30%
    """
    params = (
        ('macd_fast', 12),
        ('macd_slow', 26),
        ('macd_sig', 9),
        ('ema_period', 20),
        ('ma_period', 60),
        ('vol_period', 20),
        ('atr_period', 14),
        ('atr_stop_mult', 2.0),
        ('atr_profit_mult', 2.0),
        ('profit_t1', 0.10),     # 第一止盈 10%
        ('profit_t2', 0.20),     # 第二止盈 20%
        ('callback_lookback', 20),
        ('golden_lookback', 10), # 金叉回溯窗口
        ('cooldown_bars', 10),   # 止损后冷却K线数
    )

    def __init__(self):
        # ── 日线指标 ──
        self.macd_d = bt.ind.MACDHisto(
            self.data0,
            period_me1=self.p.macd_fast,
            period_me2=self.p.macd_slow,
            period_signal=self.p.macd_sig,
        )
        self.mcross_d = bt.ind.CrossOver(self.macd_d.macd, self.macd_d.signal)
        self.ema20 = bt.ind.EMA(self.data0, period=self.p.ema_period)
        self.ma60 = bt.ind.SMA(self.data0, period=self.p.ma_period)
        self.vol_ma = bt.ind.SMA(self.data0.volume, period=self.p.vol_period)
        self.atr = bt.ind.ATR(self.data0, period=self.p.atr_period)

        # ── 周线指标 ──
        self.macd_w = bt.ind.MACD(
            self.data1,
            period_me1=self.p.macd_fast,
            period_me2=self.p.macd_slow,
            period_signal=self.p.macd_sig,
        )

        self.order = None
        self.trade_count = 0
        self.entry_price = 0.0
        self.entry_score = 0
        self.entry_grade = 'D'
        self.highest_since_entry = 0.0
        self.stop_price = 0.0
        self.partial_done_t1 = False   # P3第一止盈是否已触发
        self.partial_done_t2 = False   # P3第二止盈是否已触发
        self.last_trade_size = 0       # 记录最近一次交易股数
        self.cooldown = 0              # 止损冷却计数器
        self.bars_since_entry = 0      # 入场后K线计数

    # ── 日志 ──
    def log(self, txt):
        dt = self.data0.datetime.date(0).isoformat()
        print(f'  {dt}  {txt}')

    # ── 周线状态 ──
    @property
    def weekly_golden(self):
        return self.macd_w.macd[0] > self.macd_w.signal[0]

    # ══════════════════════════════════════════════════════════════════
    # 七因子评分引擎
    # ══════════════════════════════════════════════════════════════════

    def score_weekly_direction(self):
        """① 周线 MACD 方向 (0-20)"""
        if self.macd_w.macd[0] > self.macd_w.signal[0]:
            if self.macd_w.macd[0] > self.macd_w.macd[-5]:  # DIF上行
                return 20, '金叉+DIF上行'
            return 12, '金叉+DIF走平'
        return 0, '死叉'

    def score_daily_golden(self):
        """② 日线 MACD 金叉质量 (0-20) - 水上金叉加分"""
        dif_above_zero = self.macd_d.macd[0] > 0  # 水上
        in_golden = self.macd_d.macd[0] > self.macd_d.signal[0]

        for i in range(self.p.golden_lookback):
            idx = -i
            if idx >= 0:
                break
            try:
                if self.mcross_d[idx] > 0:
                    days_ago = i
                    if dif_above_zero:
                        if days_ago == 0:
                            return 20, f'水上金叉(当日)'
                        elif days_ago <= 3:
                            return 16, f'水上金叉({days_ago}d前)'
                        elif days_ago <= 5:
                            return 12, f'水上金叉({days_ago}d前)'
                    else:  # 水下金叉
                        if days_ago == 0:
                            return 12, f'水下金叉(当日)'
                        elif days_ago <= 3:
                            return 8, f'水下金叉({days_ago}d前)'
                        elif days_ago <= 5:
                            return 4, f'水下金叉({days_ago}d前)'
            except Exception:
                break

        if in_golden and dif_above_zero:
            return 8, '水上金叉状态'
        elif in_golden:
            return 4, '水下金叉状态'
        return 0, '死叉'

    def score_dif_zone(self):
        """③ DIF 零轴位置 (0-15)"""
        dif = self.macd_d.macd[0]
        dea = self.macd_d.signal[0]
        if dif > 0:
            if dif > dea:
                return 15, '零轴上+多头'
            return 10, '零轴上方'
        else:
            if dif > self.macd_d.macd[-3]:
                return 5, '零轴下但上穿中'
            return 0, '零轴下方'

    def score_ema_position(self):
        """④ EMA20 趋势位置 (0-15)"""
        close = self.data0.close[0]
        ema = self.ema20[0]
        if close > ema:
            if self.ema20[0] > self.ema20[-5]:
                return 15, '>EMA20+斜率向上'
            return 10, '>EMA20'
        elif abs(close - ema) / ema <= 0.02:
            return 6, 'EMA20±2%内'
        return 0, '<EMA20'

    def score_pullback(self):
        """⑤ 回调确认 (0-10)"""
        lb = self.p.callback_lookback
        ema = self.ema20[0]
        band = ema * 0.02
        high = max(self.data0.high.get(size=lb))

        # 检查是否有回调到 EMA20 附近
        touched = False
        for i in range(lb):
            idx = -i
            if idx >= 0:
                break
            try:
                if abs(self.data0.low[idx] - ema) <= band:
                    touched = True
                    break
            except Exception:
                break

        if not touched:
            if (self.data0.close[0] - ema) / ema > 0.05:
                return 0, '追高风险(>5%)'
            return 3, '无回调直接突破'

        # 有回调 → 检查缩量
        has_shrink = self._check_volume_shrink()
        if has_shrink['has_shrink']:
            return 10, f'缩量回调(连缩{has_shrink["max_streak"]}d)'
        return 5, '回调但未缩量'

    def score_volume_shrink(self):
        """⑥ 缩量枯竭检测 (0-10)"""
        result = self._check_volume_shrink()
        if result['max_streak'] >= 2:
            return 10, f'连缩≥2日({result["max_streak"]}d)'
        elif result['has_shrink']:
            return 6, '有1日缩量'
        elif result['no_pullback']:
            return 5, '未回调(中性)'
        return 0, '放量回调(出货嫌疑)'

    def score_volume_surge(self):
        """⑦ 放量确认 (0-10)"""
        ratio = self.data0.volume[0] / self.vol_ma[0]
        if ratio >= 2.0:
            return 10, f'>=2.0x({ratio:.1f}x)'
        elif ratio >= 1.5:
            return 7, f'>=1.5x({ratio:.1f}x)'
        elif ratio >= 1.2:
            return 4, f'>=1.2x({ratio:.1f}x)'
        return 0, f'<1.2x({ratio:.1f}x)'

    def score_ma_alignment(self):
        """⑧ 均线排列 (0-10) — MA20/MA60"""
        price = self.data0.close[0]
        e20 = self.ema20[0]
        m60 = self.ma60[0]
        e20_up = self.ema20[0] > self.ema20[-5]
        m60_up = self.ma60[0] > self.ma60[-5]

        if price > e20 > m60:
            if e20_up and m60_up:
                return 10, '多头排列↑↑'
            return 7, '多头排列'
        elif e20 > price > m60:
            return 5, '均线间震荡'
        elif price < e20 < m60:
            gap = abs(e20 - m60) / m60
            if gap < 0.03 and e20_up:
                return 4, '空排收敛转多'
            elif gap < 0.03:
                return 2, '空排收敛'
            return 0, '空头发散'
        elif price > e20 and e20 < m60 and e20_up:
            return 6, 'MA20拐头向上'
        return 4, '其他排列'

    def score_histogram_momentum(self):
        """⑨ MACD柱动能 (0-10)"""
        h0 = self.macd_d.histo[0]
        h1 = self.macd_d.histo[-1]
        h3 = self.macd_d.histo[-3]

        if h0 > 0:
            if h0 > h3:
                return 10, '红柱放大'
            elif h0 > h1:
                return 8, '红柱转强'
            return 6, '红柱但缩'
        else:
            if h0 > h1 and h0 > h3:
                return 5, '绿柱收敛(转多)'
            return 0, '绿柱放大(空强)'

    def detect_divergence(self, lookback=40):
        """MACD顶背离/底背离检测 (需要价格在极值附近)"""
        try:
            closes = list(self.data0.close.get(size=lookback))
            histos = list(self.macd_d.histo.get(size=lookback))
            if len(closes) < lookback:
                return None, 0
        except Exception:
            return None, 0

        current_close = closes[-1]
        current_histo = histos[-1]
        price_high = max(closes)
        price_low = min(closes)
        high_idx = closes.index(price_high)
        low_idx = closes.index(price_low)

        # 顶背离: 价格在近40日高点2%内, MACD柱远低于前高时的柱
        if current_close >= price_high * 0.98 and high_idx < len(closes) - 3:
            histo_at_peak = histos[high_idx]
            if histo_at_peak > 0 and current_histo < histo_at_peak * 0.5:
                return 'bearish', -12
            elif histo_at_peak > 0 and current_histo < histo_at_peak * 0.7:
                return 'bearish_weak', -4

        # 底背离: 价格在近40日低点2%内, MACD柱明显高于前低时的柱
        if current_close <= price_low * 1.02 and low_idx < len(closes) - 3:
            histo_at_trough = histos[low_idx]
            if histo_at_trough < 0 and current_histo > histo_at_trough * 1.5:
                return 'bullish', +10
            elif histo_at_trough < 0 and current_histo > histo_at_trough * 1.2:
                return 'bullish_weak', +3

        return None, 0

    def _check_volume_shrink(self):
        """检查回调中成交量萎缩情况"""
        result = {'has_shrink': False, 'max_streak': 0, 'no_pullback': True}
        current_streak = 0
        for i in range(self.p.callback_lookback):
            idx = -i
            if idx >= 0:
                break
            try:
                if self.data0.volume[idx] < self.vol_ma[idx]:
                    result['no_pullback'] = False
                    current_streak += 1
                    result['has_shrink'] = True
                    result['max_streak'] = max(
                        result['max_streak'], current_streak
                    )
                else:
                    current_streak = 0
            except Exception:
                break
        return result

    # ══════════════════════════════════════════════════════════════════
    # 综合评分
    # ══════════════════════════════════════════════════════════════════

    def compute_score(self):
        """计算九因子总分 (120满分) + 背离加成"""
        s1, r1 = self.score_weekly_direction()
        s2, r2 = self.score_daily_golden()
        s3, r3 = self.score_dif_zone()
        s4, r4 = self.score_ema_position()
        s5, r5 = self.score_pullback()
        s6, r6 = self.score_volume_shrink()
        s7, r7 = self.score_volume_surge()
        s8, r8 = self.score_ma_alignment()
        s9, r9 = self.score_histogram_momentum()

        div_type, div_bonus = self.detect_divergence()

        total = s1 + s2 + s3 + s4 + s5 + s6 + s7 + s8 + s9 + max(0, div_bonus)
        grade = self._score_to_grade(total)

        return {
            'total': total, 'grade': grade,
            'details': [s1,s2,s3,s4,s5,s6,s7,s8,s9],
            'reasons': [r1,r2,r3,r4,r5,r6,r7,r8,r9],
            'divergence': (div_type, div_bonus),
        }

    def _score_to_grade(self, score):
        # 满分120, 阈值等比上调
        if score >= 100:
            return 'S'
        elif score >= 85:
            return 'A'
        elif score >= 70:
            return 'B'
        elif score >= 50:
            return 'C'
        return 'D'

    # ══════════════════════════════════════════════════════════════════
    # 仓位决策
    # ══════════════════════════════════════════════════════════════════

    def get_position_size(self, score):
        """评分 → 仓位比例 (C/D级不交易)"""
        grade = score['grade']
        weekly = self.weekly_golden
        table = {
            'S': {True: 1.00, False: 0.50},
            'A': {True: 0.70, False: 0.30},
            'B': {True: 0.50, False: 0.15},
            'C': {True: 0.00, False: 0.00},   # C级不交易(原10%/0%)
            'D': {True: 0.00, False: 0.00},
        }
        return table.get(grade, {True: 0, False: 0})[weekly]

    def get_position_size_adaptive(self, score):
        """ATR波动率自适应仓位调整"""
        base_pct = self.get_position_size(score)
        if base_pct <= 0:
            return 0
        atr_ratio = self.atr[0] / self.data0.close[0]
        if atr_ratio > 0.05:
            return base_pct * 0.6
        elif atr_ratio > 0.035:
            return base_pct * 0.8
        elif atr_ratio < 0.015:
            return min(base_pct * 1.2, 1.0)
        return base_pct

    # ══════════════════════════════════════════════════════════════════
    # 通知
    # ══════════════════════════════════════════════════════════════════

    def notify_order(self, order):
        if order.status == order.Completed:
            if order.isbuy():
                self.trade_count += 1
                self.entry_price = order.executed.price
                self.highest_since_entry = order.executed.price
                self.bars_since_entry = 0
                self.log(
                    f'#{self.trade_count} BUY {int(order.executed.size)}股'
                    f' @ {order.executed.price:.2f}'
                    f' [{self.entry_grade}] Score:{self.entry_score}'
                )
            else:
                self.log(
                    f'#{self.trade_count} SELL {int(order.executed.size)}股'
                    f' @ {order.executed.price:.2f}'
                    f' PnL:{order.executed.pnl:,.2f}'
                )
        if not order.alive():
            self.order = None

    def notify_trade(self, trade):
        if trade.isclosed:
            if self.entry_price > 0 and trade.size != 0:
                ret = (trade.pnlcomm / (self.entry_price * abs(trade.size))) * 100
            else:
                ret = 0
            self.log(
                f'  >>> TRADE DONE Gross:{trade.pnl:,.2f}'
                f' Net:{trade.pnlcomm:,.2f}'
                f' Return:{ret:.1f}%'
            )
            self.partial_done_t1 = False  # 新交易重置止盈标志
            self.partial_done_t2 = False
            # 止损/亏损后设置冷却期
            if trade.pnlcomm < 0:
                self.cooldown = self.p.cooldown_bars
                self.log(f'  >>> LOSS — cooldown {self.cooldown} bars')

    # ══════════════════════════════════════════════════════════════════
    # 核心逻辑
    # ══════════════════════════════════════════════════════════════════

    def next(self):
        if self.order:
            return
        if len(self) < self.p.ma_period + 10:
            return

        # ── 有持仓: 出场逻辑 ──
        if self.position:
            self.bars_since_entry += 1
            self.highest_since_entry = max(
                self.highest_since_entry, self.data0.close[0]
            )
            current = self.data0.close[0]
            pnl_pct = (current / self.entry_price - 1) if self.entry_price > 0 else 0

            # 背离检测（出场用）
            div_type, div_score = self.detect_divergence()

            # P0: DIF < 0 → 全清
            if self.macd_d.macd[0] < 0:
                self.order = self.close()
                self.log('P0: DIF<0 — ALL OUT')
                return

            # P0: Close < MA60 → 全清
            if current < self.ma60[0]:
                self.order = self.close()
                self.log('P0: CLOSE<MA60 — ALL OUT')
                return

            # P0.5: MA20下穿MA60 (均线死叉) → 全清
            if self.ema20[-1] >= self.ma60[-1] and self.ema20[0] < self.ma60[0]:
                self.order = self.close()
                self.log('P0.5: MA20 DEAD CROSS MA60 — ALL OUT')
                return

            # P1: 日线死叉 + 周线死叉 → 全清
            if self.mcross_d[0] < 0 and not self.weekly_golden:
                self.order = self.close()
                self.log('P1: Dual DEAD — ALL OUT')
                return

            # P1.5: MACD顶背离 → 减仓 (入场5天后才检测)
            if self.bars_since_entry > 5:
                if div_type in ('bearish',):
                    sell_size = int(self.position.size * 0.5) // 100 * 100
                    if sell_size >= 100:
                        self.order = self.sell(size=sell_size)
                        self.log(f'P1.5: Bearish DIV — SELL HALF ({sell_size})')
                        return
                elif div_type == 'bearish_weak' and self.bars_since_entry > 10:
                    sell_size = int(self.position.size * 0.3) // 100 * 100
                    if sell_size >= 100:
                        self.order = self.sell(size=sell_size)
                        self.log(f'P1.5: Bearish DIV(weak) — SELL 30% ({sell_size})')
                        return

            # P2: 日线死叉 + 周线金叉 → 卖50%
            if self.mcross_d[0] < 0 and self.weekly_golden:
                size = self.position.size // 200 * 100
                if size >= 100:
                    self.order = self.sell(size=size)
                    self.log(f'P2: Daily dead — SELL HALF ({size})')
                return

            # P3: 浮盈主动止盈 (每轮持仓最多各触发一次)
            if pnl_pct >= self.p.profit_t2 and not self.partial_done_t2:
                half = self.position.size // 2
                size = half // 100 * 100
                if size >= 100:
                    self.order = self.sell(size=size)
                    self.partial_done_t2 = True
                    self.log(f'P3: Profit>{self.p.profit_t2*100:.0f}% — SELL HALF ({size})')
                return
            elif pnl_pct >= self.p.profit_t1 and not self.partial_done_t1:
                if self.macd_d.histo[0] < self.macd_d.histo[-3]:
                    third = self.position.size // 3
                    size = third // 100 * 100
                    if size >= 100:
                        self.order = self.sell(size=size)
                        self.partial_done_t1 = True
                        self.log(f'P3: Profit>{self.p.profit_t1*100:.0f}%+MACD缩 — SELL 30% ({size})')
                return

            # P4: 移动止盈 — 浮盈>10%后, 跌破EMA20卖50%
            if pnl_pct >= self.p.profit_t1 and current < self.ema20[0]:
                size = self.position.size // 200 * 100
                if size >= 100:
                    self.order = self.sell(size=size)
                    self.log(f'P4: EMA20 TRAILING STOP — SELL HALF ({size})')
                return

            # ATR 动态止损（只在有浮亏时检查）
            if pnl_pct < 0:
                atr_stop = self.entry_price - self.atr[0] * self.p.atr_stop_mult
                if current < atr_stop:
                    self.order = self.close()
                    self.log(f'P0: ATR STOP @ {current:.2f}')
                    return
            return

        # ── 无持仓: 入场评分 ──
        # 冷却期检查
        if self.cooldown > 0:
            self.cooldown -= 1
            return

        score = self.compute_score()
        if score['grade'] in ('C', 'D'):  # C/D级不交易
            return

        pos_pct = self.get_position_size_adaptive(score)
        if pos_pct <= 0:
            return

        cash = self.broker.get_cash() * pos_pct
        shares = int(cash / self.data0.close[0])
        size = shares // 100 * 100
        if size >= 100:
            self.entry_score = score['total']
            self.entry_grade = score['grade']
            self.order = self.buy(size=size)

            # 日志: 9因子明细 + 背离
            det = score['details']
            rsn = score['reasons']
            div = score.get('divergence', (None, 0))
            atr_r = self.atr[0]/self.data0.close[0]*100
            self.log(
                f'ENTRY [{self.entry_grade}] Score:{self.entry_score}/120 '
                f'Size:{int(size)} [{pos_pct*100:.0f}%]'
                f' | Wkly:{"G" if self.weekly_golden else "D"}'
                f' | ATR:{atr_r:.1f}%'
            )
            self.log(
                f'  Scores: ①Wk:{det[0]}/{rsn[0]} ②X:{det[1]}/{rsn[1]} '
                f'③DIF:{det[2]}/{rsn[2]} ④EMA:{det[3]}/{rsn[3]}'
            )
            self.log(
                f'          ⑤PB:{det[4]}/{rsn[4]} ⑥Shrink:{det[5]}/{rsn[5]} '
                f'⑦Vol:{det[6]}/{rsn[6]}'
            )
            self.log(
                f'          ⑧MA:{det[7]}/{rsn[7]} ⑨Hist:{det[8]}/{rsn[8]} '
                f'Div:{div[0] or "-"}/{div[1]}'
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

    cerebro.addstrategy(MACDCompositeScoring)
    cerebro.broker.setcash(INIT_CASH)
    cerebro.broker.setcommission(commission=0.00025)

    cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe',
                        timeframe=bt.TimeFrame.Years, riskfreerate=0.025)
    cerebro.addanalyzer(bt.analyzers.DrawDown, _name='dd')
    cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
    cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
    cerebro.addanalyzer(bt.analyzers.SQN, _name='sqn')

    print(f'\n{"="*56}')
    print(f'  MACD Composite Scoring — {NAME}({SYMBOL})')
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
    sqn = strat.analyzers.sqn.get_analysis()

    print(f'\n  --- Performance ---')
    print(f'  Sharpe(annual): {sharpe.get("sharperatio","N/A")}')
    print(f'  Annual Return:  {rets.get("rnorm100",0):.2f}%')
    print(f'  Max DD:         {dd.max.drawdown:.2f}%  ({dd.max.len}d)')
    print(f'  SQN:            {sqn.get("sqn","N/A")}')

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
                fn = f'user/my_skill_macd_composite_scoring_{SYMBOL}_{i}_{j}.png'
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
