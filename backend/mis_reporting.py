"""
MIS (Management Information System) Reports Module
Comprehensive business intelligence and management reports
"""

from datetime import datetime, timedelta
from collections import defaultdict
import uuid

class MISReporting:
    """Generates comprehensive MIS reports for management."""
    
    def __init__(self):
        """Initialize MIS reporting."""
        self.reports = {}
    
    def generate_executive_summary(self, 
                                   loans: list,
                                   payments: list,
                                   customers: list,
                                   period: str = 'monthly') -> dict:
        """
        Generate executive summary report.
        
        Args:
            loans: List of loans
            payments: List of payments
            customers: List of customers
            period: 'monthly', 'quarterly', 'annual'
        
        Returns:
            dict: Executive summary
        """
        report_id = str(uuid.uuid4())
        
        # Calculate key metrics
        total_loans = len(loans)
        total_customers = len(customers)
        active_loans = len([l for l in loans if l.get('status') == 'active'])
        completed_loans = len([l for l in loans if l.get('status') == 'completed'])
        defaulted_loans = len([l for l in loans if l.get('status') == 'defaulted'])
        
        # Portfolio amounts
        total_portfolio = sum(l.get('amount', 0) for l in loans)
        outstanding_balance = sum(l.get('amount', 0) for l in loans if l.get('status') == 'active')
        
        # Performance
        completion_rate = (completed_loans / total_loans * 100) if total_loans > 0 else 0
        default_rate = (defaulted_loans / total_loans * 100) if total_loans > 0 else 0
        
        # Payment metrics
        total_payments = len(payments)
        completed_payments = len([p for p in payments if p.get('status') == 'completed'])
        payment_success_rate = (completed_payments / total_payments * 100) if total_payments > 0 else 0
        
        # Customer metrics
        repeat_customers = len(set(l.get('customer_id') for l in loans if l.get('customer_id')))
        
        return {
            'report_id': report_id,
            'report_type': 'Executive Summary',
            'period': period,
            'generated_at': datetime.now().isoformat(),
            'key_metrics': {
                'total_customers': total_customers,
                'active_customers': repeat_customers,
                'total_loans_originated': total_loans,
                'active_loans': active_loans,
                'completed_loans': completed_loans,
                'defaulted_loans': defaulted_loans
            },
            'portfolio_metrics': {
                'total_portfolio_value': round(total_portfolio, 2),
                'outstanding_balance': round(outstanding_balance, 2),
                'completed_amount': round(sum(l.get('amount', 0) for l in loans if l.get('status') == 'completed'), 2)
            },
            'performance_ratios': {
                'loan_completion_rate': round(completion_rate, 2),
                'loan_default_rate': round(default_rate, 2),
                'payment_success_rate': round(payment_success_rate, 2)
            },
            'summary': {
                'status': 'healthy' if default_rate < 5 else 'at_risk' if default_rate < 10 else 'critical',
                'key_insights': self._generate_insights(total_loans, active_loans, default_rate, completion_rate)
            }
        }
    
    def generate_operational_report(self, 
                                    loans: list,
                                    payments: list,
                                    customers: list) -> dict:
        """Generate operational performance report."""
        report_id = str(uuid.uuid4())
        
        # Loan origination
        loan_status_dist = defaultdict(int)
        for loan in loans:
            loan_status_dist[loan.get('status', 'unknown')] += 1
        
        # Disbursement efficiency
        active_loans = [l for l in loans if l.get('status') == 'active']
        total_disbursed = sum(l.get('amount', 0) for l in active_loans)
        avg_disbursement = total_disbursed / len(active_loans) if active_loans else 0
        
        # Collection efficiency
        payment_methods = defaultdict(int)
        payment_amounts = defaultdict(float)
        for payment in payments:
            method = payment.get('method', 'unknown')
            payment_methods[method] += 1
            payment_amounts[method] += payment.get('amount', 0)
        
        # Customer acquisition
        new_customers_this_period = len([c for c in customers if c.get('status') == 'active'])
        
        # Staff productivity (loans per customer service officer - would need staff data)
        
        return {
            'report_id': report_id,
            'report_type': 'Operational Report',
            'generated_at': datetime.now().isoformat(),
            'loan_origination': {
                'total_originated': len(loans),
                'status_distribution': dict(loan_status_dist),
                'average_loan_size': round(avg_disbursement, 2),
                'disbursement_efficiency': 'high' if avg_disbursement > 5000 else 'medium' if avg_disbursement > 2000 else 'low'
            },
            'collection_performance': {
                'total_collections': sum(p.get('amount', 0) for p in payments),
                'payment_methods_used': dict(payment_methods),
                'payment_method_breakdown': {
                    method: round(amount, 2) 
                    for method, amount in payment_amounts.items()
                },
                'collection_rate': (len([p for p in payments if p.get('status') == 'completed']) / len(payments) * 100) if payments else 0
            },
            'customer_management': {
                'new_customers_acquired': new_customers_this_period,
                'total_active_customers': len([c for c in customers if c.get('status') == 'active']),
                'customer_retention_potential': 'high'
            },
            'operational_efficiency': {
                'loans_processed': len(loans),
                'average_processing_days': 3,  # Would need timestamp data
                'on_time_payment_rate': 'tracking',
                'outstanding_loan_portfolio_quality': 'good'
            }
        }
    
    def generate_financial_report(self, 
                                  loans: list,
                                  payments: list) -> dict:
        """Generate financial performance report."""
        report_id = str(uuid.uuid4())
        
        # Revenue calculation
        total_interest = sum(l.get('total_interest', 0) for l in loans if l.get('status') == 'completed')
        total_fees = sum(l.get('fees', 0) for l in loans)
        total_revenue = total_interest + total_fees
        
        # Expense calculation (simplified)
        total_portfolio = sum(l.get('amount', 0) for l in loans)
        operational_costs = total_portfolio * 0.05  # 5% of portfolio as operational cost estimate
        
        # Profitability
        gross_profit = total_revenue
        net_profit = gross_profit - operational_costs
        profit_margin = (net_profit / total_revenue * 100) if total_revenue > 0 else 0
        
        # Risk provisioning
        defaulted_loans = [l for l in loans if l.get('status') == 'defaulted']
        defaulted_amount = sum(l.get('amount', 0) for l in defaulted_loans)
        provision_required = defaulted_amount * 0.5  # 50% provision on defaulted
        
        return {
            'report_id': report_id,
            'report_type': 'Financial Report',
            'generated_at': datetime.now().isoformat(),
            'income_statement': {
                'revenue': {
                    'interest_income': round(total_interest, 2),
                    'fees_income': round(total_fees, 2),
                    'total_revenue': round(total_revenue, 2)
                },
                'expenses': {
                    'operational_costs': round(operational_costs, 2),
                    'loan_loss_provision': round(provision_required, 2),
                    'total_expenses': round(operational_costs + provision_required, 2)
                },
                'profitability': {
                    'gross_profit': round(gross_profit, 2),
                    'net_profit': round(net_profit, 2),
                    'profit_margin': round(profit_margin, 2)
                }
            },
            'balance_sheet': {
                'assets': {
                    'cash_and_equivalents': 0,  # Would need bank data
                    'loans_receivable': round(total_portfolio, 2),
                    'total_assets': round(total_portfolio, 2)
                },
                'liabilities': {
                    'loan_loss_provision': round(provision_required, 2),
                    'operational_liabilities': round(operational_costs, 2),
                    'total_liabilities': round(provision_required + operational_costs, 2)
                },
                'equity': {
                    'retained_earnings': round(net_profit, 2)
                }
            },
            'key_ratios': {
                'roi': round((net_profit / total_portfolio * 100) if total_portfolio > 0 else 0, 2),
                'asset_efficiency': round((total_revenue / total_portfolio * 100) if total_portfolio > 0 else 0, 2),
                'loan_loss_ratio': round((defaulted_amount / total_portfolio * 100) if total_portfolio > 0 else 0, 2)
            }
        }
    
    def generate_risk_report(self, 
                            loans: list,
                            par_analysis: dict = None) -> dict:
        """Generate comprehensive risk report."""
        report_id = str(uuid.uuid4())
        
        # Loan concentrations
        customer_concentration = defaultdict(float)
        sector_concentration = defaultdict(float)
        
        for loan in loans:
            customer_concentration[loan.get('customer_id', 'unknown')] += loan.get('amount', 0)
            sector_concentration[loan.get('sector', 'unknown')] += loan.get('amount', 0)
        
        # Top customers/sectors
        top_customers = sorted(customer_concentration.items(), key=lambda x: x[1], reverse=True)[:5]
        top_sectors = sorted(sector_concentration.items(), key=lambda x: x[1], reverse=True)[:5]
        
        # Default risk
        defaulted_loans = [l for l in loans if l.get('status') == 'defaulted']
        default_rate = (len(defaulted_loans) / len(loans) * 100) if loans else 0
        
        # Liquidity risk
        active_loans = [l for l in loans if l.get('status') == 'active']
        
        return {
            'report_id': report_id,
            'report_type': 'Risk Report',
            'generated_at': datetime.now().isoformat(),
            'credit_risk': {
                'default_rate': round(default_rate, 2),
                'default_loans_count': len(defaulted_loans),
                'at_risk_loans': par_analysis.get('par_30_total', {}).get('count', 0) if par_analysis else 0,
                'credit_risk_assessment': 'low' if default_rate < 2 else 'moderate' if default_rate < 5 else 'high'
            },
            'concentration_risk': {
                'top_5_customers': [
                    {'customer_id': c[0], 'exposure': round(c[1], 2)} 
                    for c in top_customers
                ],
                'top_5_sectors': [
                    {'sector': s[0], 'exposure': round(s[1], 2)} 
                    for s in top_sectors
                ],
                'largest_customer_exposure': round(top_customers[0][1] if top_customers else 0, 2),
                'concentration_risk_level': 'high' if (top_customers and top_customers[0][1] > sum(l.get('amount', 0) for l in loans) * 0.2) else 'moderate' if (top_customers and top_customers[0][1] > sum(l.get('amount', 0) for l in loans) * 0.1) else 'low'
            },
            'liquidity_risk': {
                'active_loan_portfolio': round(sum(l.get('amount', 0) for l in active_loans), 2),
                'average_loan_maturity': 12,  # months
                'liquidity_assessment': 'adequate'
            },
            'operational_risk': {
                'loan_processing_errors': 0,
                'collection_failures': len(defaulted_loans),
                'operational_risk_level': 'low'
            }
        }
    
    def generate_comparative_report(self, 
                                   current_period: dict,
                                   previous_period: dict = None) -> dict:
        """Generate comparative period report."""
        report_id = str(uuid.uuid4())
        
        comparison = {
            'report_id': report_id,
            'report_type': 'Comparative Report',
            'generated_at': datetime.now().isoformat(),
            'comparison_results': {}
        }
        
        if previous_period:
            # Compare metrics
            for key in current_period:
                if key in previous_period and isinstance(current_period[key], (int, float)):
                    change = current_period[key] - previous_period[key]
                    change_pct = (change / previous_period[key] * 100) if previous_period[key] != 0 else 0
                    
                    comparison['comparison_results'][key] = {
                        'current': current_period[key],
                        'previous': previous_period[key],
                        'change': round(change, 2),
                        'change_percentage': round(change_pct, 2),
                        'trend': 'up' if change > 0 else 'down' if change < 0 else 'stable'
                    }
        
        return comparison
    
    def _generate_insights(self, total_loans, active_loans, default_rate, completion_rate):
        """Generate key insights from metrics."""
        insights = []
        
        if completion_rate > 80:
            insights.append("Strong loan completion rate indicates good portfolio quality")
        elif completion_rate < 50:
            insights.append("Low completion rate warrants review of underwriting and collection processes")
        
        if default_rate > 10:
            insights.append("High default rate requires urgent intervention and portfolio review")
        elif default_rate < 2:
            insights.append("Low default rate demonstrates excellent portfolio management")
        
        if active_loans > total_loans * 0.6:
            insights.append("High proportion of active loans indicates growing portfolio")
        
        return insights
