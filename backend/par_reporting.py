"""
PAR (Portfolio At Risk) Reporting Module for Zimbabwe Microlending
PAR 30/60/90 analysis, regulatory compliance, and risk classification
"""

from datetime import datetime, timedelta
from enum import Enum
import uuid

class RiskLevel(Enum):
    """Risk classification levels."""
    MINIMAL = "minimal"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"

class PARReporting:
    """Generates PAR reports and analysis."""
    
    def __init__(self):
        """Initialize PAR reporting."""
        self.par_reports = {}
        self.risk_classifications = {}
    
    def generate_par_report(self, loans: list, report_date: str = None) -> dict:
        """
        Generate comprehensive PAR report.
        
        Args:
            loans: List of active/past_due loans
            report_date: Report date (default: today)
        
        Returns:
            dict: Complete PAR report
        """
        report_id = str(uuid.uuid4())
        if not report_date:
            report_date = datetime.now().isoformat()
        
        # Categorize loans
        par_categories = self._categorize_par(loans, report_date)
        
        # Calculate metrics
        portfolio_metrics = self._calculate_par_metrics(loans, par_categories)
        
        # Risk assessment
        risk_levels = self._assess_risk_levels(par_categories, portfolio_metrics)
        
        report = {
            'report_id': report_id,
            'report_date': report_date,
            'generated_at': datetime.now().isoformat(),
            'total_loans': len(loans),
            'portfolio_metrics': portfolio_metrics,
            'par_categories': par_categories,
            'risk_assessment': risk_levels,
            'recommendations': self._generate_recommendations(par_categories, portfolio_metrics)
        }
        
        self.par_reports[report_id] = report
        return report
    
    def _categorize_par(self, loans: list, report_date: str) -> dict:
        """Categorize loans into PAR buckets."""
        now = datetime.fromisoformat(report_date) if isinstance(report_date, str) else report_date
        
        categories = {
            'current': [],
            'par_1_to_29': [],
            'par_30_to_59': [],
            'par_60_to_89': [],
            'par_90_plus': [],
            'other': []
        }
        
        for loan in loans:
            status = loan.get('status', 'unknown')
            
            # Skip non-active/past-due loans
            if status not in ['active', 'past_due']:
                categories['other'].append(loan)
                continue
            
            # Calculate days past due
            last_payment_date = loan.get('last_payment_date')
            
            if not last_payment_date:
                # No payment made yet, check against disbursement
                disbursement = loan.get('disbursement_date', datetime.now().isoformat())
                if isinstance(disbursement, str):
                    disbursement = datetime.fromisoformat(disbursement)
                days_past = (now - disbursement).days
            else:
                if isinstance(last_payment_date, str):
                    last_payment_date = datetime.fromisoformat(last_payment_date)
                days_past = (now - last_payment_date).days
            
            # Categorize
            if days_past <= 0:
                categories['current'].append(loan)
            elif days_past <= 29:
                categories['par_1_to_29'].append(loan)
            elif days_past <= 59:
                categories['par_30_to_59'].append(loan)
            elif days_past <= 89:
                categories['par_60_to_89'].append(loan)
            else:
                categories['par_90_plus'].append(loan)
        
        return categories
    
    def _calculate_par_metrics(self, loans: list, categories: dict) -> dict:
        """Calculate PAR metrics."""
        total_portfolio = sum(l.get('amount', 0) for l in loans)
        
        # At-risk amounts
        par_1_29_amount = sum(l.get('amount', 0) for l in categories.get('par_1_to_29', []))
        par_30_59_amount = sum(l.get('amount', 0) for l in categories.get('par_30_to_59', []))
        par_60_89_amount = sum(l.get('amount', 0) for l in categories.get('par_60_to_89', []))
        par_90_amount = sum(l.get('amount', 0) for l in categories.get('par_90_plus', []))
        
        # Calculate totals
        par_30_total = par_1_29_amount + par_30_59_amount
        par_60_total = par_30_59_amount + par_60_89_amount
        par_90_total = par_60_89_amount + par_90_amount
        
        # Current (on-time)
        current_amount = sum(l.get('amount', 0) for l in categories.get('current', []))
        
        return {
            'total_portfolio': round(total_portfolio, 2),
            'current_amount': round(current_amount, 2),
            'par_1_29': {
                'amount': round(par_1_29_amount, 2),
                'count': len(categories.get('par_1_to_29', [])),
                'ratio': round((par_1_29_amount / total_portfolio * 100) if total_portfolio > 0 else 0, 2)
            },
            'par_30_59': {
                'amount': round(par_30_59_amount, 2),
                'count': len(categories.get('par_30_to_59', [])),
                'ratio': round((par_30_59_amount / total_portfolio * 100) if total_portfolio > 0 else 0, 2)
            },
            'par_60_89': {
                'amount': round(par_60_89_amount, 2),
                'count': len(categories.get('par_60_to_89', [])),
                'ratio': round((par_60_89_amount / total_portfolio * 100) if total_portfolio > 0 else 0, 2)
            },
            'par_90_plus': {
                'amount': round(par_90_amount, 2),
                'count': len(categories.get('par_90_plus', [])),
                'ratio': round((par_90_amount / total_portfolio * 100) if total_portfolio > 0 else 0, 2)
            },
            'par_30_total': {
                'amount': round(par_30_total, 2),
                'count': len(categories.get('par_1_to_29', [])) + len(categories.get('par_30_to_59', [])),
                'ratio': round((par_30_total / total_portfolio * 100) if total_portfolio > 0 else 0, 2)
            },
            'par_60_total': {
                'amount': round(par_60_total, 2),
                'ratio': round((par_60_total / total_portfolio * 100) if total_portfolio > 0 else 0, 2)
            },
            'par_90_total': {
                'amount': round(par_90_total, 2),
                'ratio': round((par_90_total / total_portfolio * 100) if total_portfolio > 0 else 0, 2)
            }
        }
    
    def _assess_risk_levels(self, categories: dict, metrics: dict) -> dict:
        """Assess overall risk level based on PAR ratios."""
        par_30_ratio = metrics['par_30_total']['ratio']
        par_90_ratio = metrics['par_90_total']['ratio']
        
        # Risk classification based on ratios
        if par_90_ratio > 10:
            overall_risk = RiskLevel.CRITICAL.value
        elif par_90_ratio > 5 or par_30_ratio > 25:
            overall_risk = RiskLevel.HIGH.value
        elif par_30_ratio > 15:
            overall_risk = RiskLevel.MODERATE.value
        elif par_30_ratio > 5:
            overall_risk = RiskLevel.LOW.value
        else:
            overall_risk = RiskLevel.MINIMAL.value
        
        return {
            'overall_risk_level': overall_risk,
            'par_30_risk': self._classify_par_risk(metrics['par_30_total']['ratio']),
            'par_90_risk': self._classify_par_risk(metrics['par_90_total']['ratio']),
            'risk_indicators': {
                'par_30_above_threshold': par_30_ratio > 20,
                'par_90_above_threshold': par_90_ratio > 5,
                'high_concentration_par_90': metrics['par_90_plus']['count'] > 10,
                'deteriorating_portfolio': False  # Would need historical comparison
            }
        }
    
    def _classify_par_risk(self, ratio: float) -> str:
        """Classify PAR ratio as risk level."""
        if ratio > 20:
            return RiskLevel.CRITICAL.value
        elif ratio > 10:
            return RiskLevel.HIGH.value
        elif ratio > 5:
            return RiskLevel.MODERATE.value
        elif ratio > 2:
            return RiskLevel.LOW.value
        else:
            return RiskLevel.MINIMAL.value
    
    def _generate_recommendations(self, categories: dict, metrics: dict) -> list:
        """Generate action recommendations based on PAR."""
        recommendations = []
        
        # PAR 30 recommendations
        if metrics['par_30_total']['ratio'] > 20:
            recommendations.append({
                'priority': 'high',
                'category': 'collections',
                'action': 'Intensify collection efforts for PAR 30+ loans',
                'impact': f"ZWL {metrics['par_30_total']['amount']:,.2f} at risk"
            })
        
        # PAR 90 recommendations
        if metrics['par_90_plus']['ratio'] > 5:
            recommendations.append({
                'priority': 'critical',
                'category': 'default_management',
                'action': 'Initiate default procedures for PAR 90+ loans',
                'impact': f"{metrics['par_90_plus']['count']} loans at critical risk"
            })
        
        # Concentration risk
        par_90_count = metrics['par_90_plus']['count']
        if par_90_count > 5:
            recommendations.append({
                'priority': 'high',
                'category': 'risk_management',
                'action': 'Review large PAR 90+ loans for early intervention',
                'impact': f'{par_90_count} loans affected'
            })
        
        # Overall portfolio health
        if metrics['par_30_total']['ratio'] < 5:
            recommendations.append({
                'priority': 'low',
                'category': 'portfolio_health',
                'action': 'Portfolio health is strong - continue monitoring',
                'impact': 'Maintain current collection strategies'
            })
        
        return recommendations
    
    def get_par_trend(self, historical_reports: list) -> dict:
        """
        Analyze PAR trends over time.
        
        Args:
            historical_reports: List of historical PAR reports
        
        Returns:
            dict: Trend analysis
        """
        if not historical_reports or len(historical_reports) < 2:
            return {'status': 'insufficient_data'}
        
        # Sort by date
        sorted_reports = sorted(historical_reports, key=lambda x: x.get('report_date', ''))
        
        # Extract PAR 30 and PAR 90 trends
        par_30_trend = [r.get('portfolio_metrics', {}).get('par_30_total', {}).get('ratio', 0) 
                       for r in sorted_reports]
        par_90_trend = [r.get('portfolio_metrics', {}).get('par_90_total', {}).get('ratio', 0) 
                       for r in sorted_reports]
        
        # Calculate direction
        par_30_direction = 'improving' if par_30_trend[-1] < par_30_trend[0] else 'deteriorating'
        par_90_direction = 'improving' if par_90_trend[-1] < par_90_trend[0] else 'deteriorating'
        
        return {
            'period': len(sorted_reports),
            'par_30': {
                'initial': round(par_30_trend[0], 2),
                'current': round(par_30_trend[-1], 2),
                'change': round(par_30_trend[-1] - par_30_trend[0], 2),
                'direction': par_30_direction,
                'trend': par_30_trend
            },
            'par_90': {
                'initial': round(par_90_trend[0], 2),
                'current': round(par_90_trend[-1], 2),
                'change': round(par_90_trend[-1] - par_90_trend[0], 2),
                'direction': par_90_direction,
                'trend': par_90_trend
            }
        }
    
    def generate_par_aging_schedule(self, loans: list) -> dict:
        """
        Generate detailed PAR aging schedule.
        
        Args:
            loans: List of past-due loans
        
        Returns:
            dict: Aging schedule with details
        """
        aging_buckets = {
            '1-29 days': {'loans': [], 'amount': 0, 'count': 0},
            '30-59 days': {'loans': [], 'amount': 0, 'count': 0},
            '60-89 days': {'loans': [], 'amount': 0, 'count': 0},
            '90-119 days': {'loans': [], 'amount': 0, 'count': 0},
            '120+ days': {'loans': [], 'amount': 0, 'count': 0}
        }
        
        now = datetime.now()
        
        for loan in loans:
            status = loan.get('status')
            if status not in ['active', 'past_due']:
                continue
            
            last_payment = loan.get('last_payment_date', loan.get('disbursement_date'))
            if isinstance(last_payment, str):
                last_payment = datetime.fromisoformat(last_payment)
            
            days_past = (now - last_payment).days
            amount = loan.get('amount', 0)
            
            loan_record = {
                'loan_id': loan.get('loan_id'),
                'amount': amount,
                'days_past': days_past,
                'customer_id': loan.get('customer_id')
            }
            
            if days_past <= 29:
                bucket = '1-29 days'
            elif days_past <= 59:
                bucket = '30-59 days'
            elif days_past <= 89:
                bucket = '60-89 days'
            elif days_past <= 119:
                bucket = '90-119 days'
            else:
                bucket = '120+ days'
            
            aging_buckets[bucket]['loans'].append(loan_record)
            aging_buckets[bucket]['amount'] += amount
            aging_buckets[bucket]['count'] += 1
        
        # Format amounts
        for bucket in aging_buckets:
            aging_buckets[bucket]['amount'] = round(aging_buckets[bucket]['amount'], 2)
        
        return {
            'generated_at': datetime.now().isoformat(),
            'aging_schedule': aging_buckets,
            'total_past_due': round(sum(b['amount'] for b in aging_buckets.values()), 2)
        }
