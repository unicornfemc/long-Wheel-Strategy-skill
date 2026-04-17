#!/usr/bin/env python3
"""
长期期权滚轮策略 · 计算工具
支持权利金估算、评分计算、仓位规划
"""

import json
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass


@dataclass
class WheelMetrics:
    """滚轮策略标的指标"""
    symbol: str
    name: str
    market: str  # US/HK/CN
    current_price: float
    iv: Optional[float]  # 隐含波动率 %
    option_volume: Optional[int] = None  # 期权日均成交量
    bid_ask_spread_pct: Optional[float] = None  # bid-ask spread %
    is_leveraged: bool = False
    leverage_ratio: float = 1.0
    
    def to_dict(self) -> Dict:
        return {
            'symbol': self.symbol,
            'name': self.name,
            'market': self.market,
            'current_price': self.current_price,
            'iv': self.iv,
            'option_volume': self.option_volume,
            'bid_ask_spread_pct': self.bid_ask_spread_pct,
            'is_leveraged': self.is_leveraged,
            'leverage_ratio': self.leverage_ratio
        }


class WheelCalculator:
    """滚轮策略计算器"""
    
    # 评分权重配置
    WEIGHTS = {
        'iv': 0.40,
        'liquidity': 0.20,
        'premium_rate': 0.25,
        'quality': 0.15
    }
    
    # 市场流动性评分
    MARKET_LIQUIDITY_SCORE = {
        'US': 10,  # 美股ETF期权流动性最好
        'CN': 7,   # A股期权
        'HK': 4    # 港股ETF无场内期权
    }
    
    @staticmethod
    def estimate_annual_premium(iv: float) -> float:
        """
        估算年化权利金率
        公式: 年化权利金率 ≈ IV × 0.40（OTM Put近似值，1年期）
        
        Args:
            iv: 隐含波动率 (如 38 表示 38%)
        
        Returns:
            年化权利金率 %
        """
        return iv * 0.40
    
    @staticmethod
    def calculate_put_premium(
        current_price: float,
        iv: float,
        strike_pct: float = 0.75,
        days_to_expiry: int = 365
    ) -> Dict:
        """
        估算Put权利金
        
        Args:
            current_price: 当前价格
            iv: 隐含波动率 %
            strike_pct: 行权价比例 (默认0.75 = 75%现价)
            days_to_expiry: 到期天数
        
        Returns:
            {
                'strike_price': 行权价,
                'premium_per_share': 每股权利金估算,
                'annualized_return': 年化收益率(对保证金)
            }
        """
        strike_price = current_price * strike_pct
        # 简化估算: 权利金 ≈ 行权价 × IV × sqrt(天数/365) × 0.4
        import math
        time_factor = math.sqrt(days_to_expiry / 365)
        premium_per_share = strike_price * (iv / 100) * time_factor * 0.4
        
        # 年化收益率 = (权利金 / 保证金) × (365 / 天数)
        margin_required = strike_price  # 现金担保Put的保证金
        annualized_return = (premium_per_share / margin_required) * (365 / days_to_expiry) * 100
        
        return {
            'strike_price': round(strike_price, 2),
            'premium_per_share': round(premium_per_share, 2),
            'premium_per_contract': round(premium_per_share * 100, 2),  # 1张 = 100股
            'margin_required': round(margin_required * 100, 2),  # 1张合约
            'annualized_return': round(annualized_return, 1)
        }
    
    @staticmethod
    def calculate_covered_call_premium(
        cost_basis: float,
        current_price: float,
        iv: float,
        strike_pct: float = 1.10,
        days_to_expiry: int = 30
    ) -> Dict:
        """
        估算Covered Call权利金
        
        Args:
            cost_basis: 持仓成本
            current_price: 当前价格
            iv: 隐含波动率 %
            strike_pct: 行权价比例 (默认1.10 = 110%现价)
            days_to_expiry: 到期天数
        """
        strike_price = cost_basis * strike_pct
        import math
        time_factor = math.sqrt(days_to_expiry / 365)
        premium_per_share = strike_price * (iv / 100) * time_factor * 0.3  # Covered Call系数略低
        
        # 如果股价已高于行权价，调整
        if current_price > strike_price:
            premium_per_share *= 0.5  # ITM Call权利金降低
        
        return {
            'strike_price': round(strike_price, 2),
            'premium_per_share': round(premium_per_share, 2),
            'premium_per_contract': round(premium_per_share * 100, 2),
            'yield_on_cost': round((premium_per_share / cost_basis) * 100, 1)
        }
    
    def calculate_score(self, metrics: WheelMetrics) -> Dict:
        """
        计算四维加权评分
        
        Returns:
            {
                'total_score': 总分(0-10),
                'iv_score': IV维度得分,
                'liquidity_score': 流动性得分,
                'premium_score': 权利金率得分,
                'quality_score': 标的质地得分,
                'details': 详细说明
            }
        """
        scores = {}
        details = []
        
        # 1. IV评分 (40%)
        if metrics.iv is None:
            scores['iv'] = 5  # IV未知给中等分
            details.append("IV未知，按5分估算")
        elif metrics.iv >= 40:
            scores['iv'] = 10
            details.append(f"IV={metrics.iv}% ≥40%，最佳入场窗口，10分")
        elif metrics.iv >= 25:
            scores['iv'] = 8 + (metrics.iv - 25) / 15 * 2
            details.append(f"IV={metrics.iv}% 在25-40%区间，{scores['iv']:.1f}分")
        else:
            scores['iv'] = max(2, 8 - (25 - metrics.iv) / 5 * 2)
            details.append(f"IV={metrics.iv}% <25%，偏低，{scores['iv']:.1f}分")
        
        # 2. 流动性评分 (20%)
        base_liquidity = self.MARKET_LIQUIDITY_SCORE.get(metrics.market, 5)
        if metrics.option_volume and metrics.option_volume < 1000:
            base_liquidity -= 3
            details.append(f"期权成交量{metrics.option_volume}<1000，流动性扣分")
        scores['liquidity'] = base_liquidity
        details.append(f"{metrics.market}市场流动性基础分: {base_liquidity}")
        
        # 3. 权利金率评分 (25%)
        if metrics.iv:
            annual_premium = self.estimate_annual_premium(metrics.iv)
            if annual_premium >= 12:
                scores['premium_rate'] = 10
            elif annual_premium >= 8:
                scores['premium_rate'] = 7 + (annual_premium - 8) / 4 * 3
            else:
                scores['premium_rate'] = max(2, 7 - (8 - annual_premium) * 1.5)
            details.append(f"估算年化权利金率{annual_premium:.1f}%，得分{scores['premium_rate']:.1f}")
        else:
            scores['premium_rate'] = 5
            details.append("IV未知，权利金率按5分估算")
        
        # 4. 标的质地评分 (15%)
        quality = 10  # 宽基ETF基础分
        if metrics.is_leveraged:
            if metrics.leverage_ratio >= 3:
                quality -= 5
                details.append(f"3x杠杆ETF，质地扣分")
            elif metrics.leverage_ratio >= 2:
                quality -= 2
                details.append(f"2x杠杆ETF，质地略降")
        scores['quality'] = quality
        details.append(f"宽基ETF质地基础分: {quality}")
        
        # 计算加权总分
        total = (
            scores['iv'] * self.WEIGHTS['iv'] +
            scores['liquidity'] * self.WEIGHTS['liquidity'] +
            scores['premium_rate'] * self.WEIGHTS['premium_rate'] +
            scores['quality'] * self.WEIGHTS['quality']
        )
        
        return {
            'total_score': round(total, 1),
            'iv_score': round(scores['iv'], 1),
            'liquidity_score': round(scores['liquidity'], 1),
            'premium_score': round(scores['premium_rate'], 1),
            'quality_score': round(scores['quality'], 1),
            'details': details
        }
    
    @staticmethod
    def calculate_position_size(
        total_capital: float,
        target_allocation: float = 0.40,
        max_single_position: float = 0.20,
        num_positions: int = 4
    ) -> Dict:
        """
        计算仓位配置
        
        Args:
            total_capital: 总资金
            target_allocation: 目标仓位比例 (默认40%)
            max_single_position: 单一标的上限 (默认20%)
            num_positions: 计划持仓数量
        
        Returns:
            {
                'total_allocated': 总配置资金,
                'per_position_max': 每标的上限,
                'suggested_positions': [仓位1, 仓位2, ...]
            }
        """
        total_allocated = total_capital * target_allocation
        per_position_max = total_capital * max_single_position
        
        # 建议仓位分配 (核心:补充:卫星:压舱石 = 4:3:2:1)
        ratios = [0.40, 0.30, 0.20, 0.10]
        suggested = []
        for i, ratio in enumerate(ratios[:num_positions]):
            amount = min(total_allocated * ratio, per_position_max)
            suggested.append({
                'tier': ['核心', '补充', '卫星', '压舱石'][i],
                'ratio': ratio,
                'amount': round(amount, 2),
                'pct_of_total': round((amount / total_capital) * 100, 1)
            })
        
        return {
            'total_allocated': round(total_allocated, 2),
            'per_position_max': round(per_position_max, 2),
            'cash_reserved': round(total_capital - total_allocated, 2),
            'suggested_positions': suggested
        }
    
    @staticmethod
    def format_report_table_row(
        rank: int,
        metrics: WheelMetrics,
        score: Dict,
        put_calc: Dict
    ) -> str:
        """
        格式化报告表格行（Markdown格式）
        """
        iv_str = f"{metrics.iv}%" if metrics.iv else "未知⚠️"
        premium_str = f"{put_calc.get('annualized_return', 'N/A')}%" if put_calc else "N/A"
        
        wheel_fit = "✅" if score['total_score'] >= 7 else "⚠️" if score['total_score'] >= 5 else "❌"
        
        return (
            f"| {rank} | {metrics.name} | {metrics.market} | "
            f"${metrics.current_price:.2f} | {iv_str} | {premium_str} | "
            f"{score['total_score']:.1f} | {wheel_fit} |"
        )


def main():
    """命令行入口"""
    import argparse
    
    parser = argparse.ArgumentParser(description='长期期权滚轮策略计算工具')
    subparsers = parser.add_subparsers(dest='command', help='可用命令')
    
    # put命令
    put_parser = subparsers.add_parser('put', help='计算Cash-Secured Put权利金')
    put_parser.add_argument('--price', type=float, required=True, help='当前价格')
    put_parser.add_argument('--iv', type=float, required=True, help='隐含波动率')
    put_parser.add_argument('--strike-pct', type=float, default=0.75, help='行权价比例，默认0.75')
    put_parser.add_argument('--days', type=int, default=365, help='到期天数，默认365')
    
    # score命令
    score_parser = subparsers.add_parser('score', help='计算标的评分')
    score_parser.add_argument('--symbol', required=True, help='标的代码')
    score_parser.add_argument('--name', required=True, help='标的名称')
    score_parser.add_argument('--market', required=True, choices=['US', 'HK', 'CN'], help='市场')
    score_parser.add_argument('--price', type=float, required=True, help='当前价格')
    score_parser.add_argument('--iv', type=float, help='隐含波动率')
    score_parser.add_argument('--volume', type=int, help='期权日均成交量')
    
    # position命令
    pos_parser = subparsers.add_parser('position', help='计算仓位配置')
    pos_parser.add_argument('--capital', type=float, required=True, help='总资金')
    pos_parser.add_argument('--target', type=float, default=0.40, help='目标仓位比例，默认0.40')
    pos_parser.add_argument('--max-single', type=float, default=0.20, help='单一标的上限，默认0.20')
    
    args = parser.parse_args()
    calc = WheelCalculator()
    
    if args.command == 'put':
        result = calc.calculate_put_premium(
            args.price, args.iv, args.strike_pct, args.days
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
    
    elif args.command == 'score':
        metrics = WheelMetrics(
            symbol=args.symbol,
            name=args.name,
            market=args.market,
            current_price=args.price,
            iv=args.iv,
            option_volume=args.volume
        )
        result = calc.calculate_score(metrics)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    
    elif args.command == 'position':
        result = calc.calculate_position_size(
            args.capital, args.target, args.max_single
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
    
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
