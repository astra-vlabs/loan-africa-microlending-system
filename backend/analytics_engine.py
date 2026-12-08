"""
Analytics Engine Module for Zimbabwe Microlending System
Real-time metrics, KPIs, and performance calculations
"""

from datetime import datetime, timedelta
from collections import defaultdict
import statistics

class AnalyticsEngine:
    """Core analytics engine for all metrics calculations."""
    
    def __init__(self):
        """Initialize analytics engine."""
        self.metrics_cache = {}
        self.last_updated = None
    
    def calculate_portfolio_metrics(self, loans: list, payments: list = None) -> dict:
        """
        Calculate portfolio-level metrics.
        
        Args:
            loans: List of loan records
            payments: List of payment records (optional)
        
        Returns:
            dict: Portfolio metrics
        """
        if not loans:
            return self._empty_portfolio_metrics()
        
        total_loans = len(loans)
        total_portfolio = sum(l.get('amount', 0) for l in loans)
        
        # Loan status breakdown
        status_breakdown = defaultdict(int)
        amount_by_status = defaultdict(float)
        
        for loan in loans:
            status = loan.get('status', 'unknown')
            status_breakdown[status] += 1
            amount_by_status[status] += loan.get('amount', 0)
        
        # Calculate active loans
        active_loans = status_breakdown.get('active', 0)
        completed_loans = status_breakdown.get('completed', 0)
        defaulted_loans = status_breakdown.get('defaulted', 0)
        
        # Portfolio ratios
        active_ratio = (active_loans / total_loans * 100) if total_loans > 0 else 0
        completion_ratio = (completed_loans / total_loans * 100) if total_loans > 0 else 0
        default_ratio = (defaulted_loans / total_loans * 100) if total_loans > 0 else 0
        
        # Outstanding balance
        outstanding_balance = amount_by_status.get('active', 0)
        completed_amount = amount_by_status.get('completed', 0)
        
        return {
            'timestamp': datetime.now().isoformat(),
            'portfolio_summary': {
                'total_loans': total_loans,
                'total_portfolio_value': round(total_portfolio, 2),
                'active_loans': active_loans,
                'completed_loans': completed_loans,
                'defaulted_loans': defaulted_loans,
                'outstanding_balance': round(outstanding_balance, 2),
                'completed_amount': round(completed_amount, 2)
            },
            'portfolio_ratios': {
                'active_ratio': round(active_ratio, 2),
                'completion_ratio': round(completion_ratio, 2),
                'default_ratio': round(default_ratio, 2)
            },
            'status_breakdown': dict(status_breakdown),
            'amount_by_status': {k: round(v, 2) for k, v in amount_by_status.items()}
        }
    
    def calculate_par_analysis(self, loans: list, payments: list = None) -> dict:
        """
        Calculate PAR (Portfolio At Risk) 30/60/90.
        
        Args:
            loans: List of loan records
            payments: List of payment records
        
        Returns:
            dict: PAR analysis
        """
        now = datetime.now()
        par_30 = []
        par_60 = []
        par_90 = []
        current = []
        
        for loan in loans:
            if loan.get('status') not in ['active', 'past_due']:
                continue
            
            # Get last payment date
            last_payment = loan.get('last_payment_date')
            if not last_payment:
                # If no payment, use disbursement date
                last_payment = loan.get('disbursement_date', datetime.now().isoformat())
            
            # Parse date
            if isinstance(last_payment, str):
                try:
                    last_payment_dt = datetime.fromisoformat(last_payment)
                except:
                    last_payment_dt = datetime.now()
            else:
                last_payment_dt = last_payment
            
            days_overdue = (now - last_payment_dt).days
            
            loan_record = {
                'loan_id': loan.get('loan_id'),
                'amount': loan.get('amount', 0),
                'days_overdue': days_overdue
            }
            
            if days_overdue >= 90:
                par_90.append(loan_record)
            elif days_overdue >= 60:
                par_60.append(loan_record)
            elif days_overdue >= 30:
                par_30.append(loan_record)
            else:
                current.append(loan_record)
        
        # Calculate totals
        par_30_amount = sum(l.get('amount', 0) for l in par_30)
        par_60_amount = sum(l.get('amount', 0) for l in par_60)
        par_90_amount = sum(l.get('amount', 0) for l in par_90)
        total_portfolio = sum(l.get('amount', 0) for l in loans if l.get('status') in ['active', 'past_due'])
        
        # Calculate ratios
        total_at_risk = par_30_amount + par_60_amount + par_90_amount
        par_ratio = (total_at_risk / total_portfolio * 100) if total_portfolio > 0 else 0
        
        return {
            'timestamp': datetime.now().isoformat(),
            'par_summary': {
                'total_portfolio': round(total_portfolio, 2),
                'total_at_risk': round(total_at_risk, 2),
                'par_ratio': round(par_ratio, 2)
            },
            'par_30': {
                'count': len(par_30),
                'amount': round(par_30_amount, 2),
                'ratio': round((par_30_amount / total_portfolio * 100) if total_portfolio > 0 else 0, 2),
                'loans': par_30
            },
            'par_60': {
                'count': len(par_60),
                'amount': round(par_60_amount, 2),
                'ratio': round((par_60_amount / total_portfolio * 100) if total_portfolio > 0 else 0, 2),
                'loans': par_60
            },
            'par_90': {
                'count': len(par_90),
                'amount': round(par_90_amount, 2),
                'ratio': round((par_90_amount / total_portfolio * 100) if total_portfolio > 0 else 0, 2),
                'loans': par_90
            },
            'current': {
                'count': len(current),
                'amount': round(sum(l.get('amount', 0) for l in current), 2)
            }
        }
    
    def calculate_financial_metrics(self, loans: list) -> dict:
        """Calculate financial/performance metrics."""
        if not loans:
            return self._empty_financial_metrics()
        
        active_loans = [l for l in loans if l.get('status') == 'active']
        completed_loans = [l for l in loans if l.get('status') == 'completed']
        defaulted_loans = [l for l in loans if l.get('status') == 'defaulted']
        
        # Interest income
        total_interest_earned = sum(l.get('total_interest', 0) for l in completed_loans)
        total_fees = sum(l.get('fees', 0) for l in loans)
        total_revenue = total_interest_earned + total_fees
        
        # Loss analysis
        total_defaulted_amount = sum(l.get('amount', 0) for l in defaulted_loans)
        total_recovered = sum(l.get('amount_recovered', 0) for l in defaulted_loans)
        net_losses = total_defaulted_amount - total_recovered
        
        # Loan amounts
        avg_loan_size = sum(l.get('amount', 0) for l in loans) / len(loans) if loans else 0
        min_loan = min((l.get('amount', 0) for l in loans), default=0)
        max_loan = max((l.get('amount', 0) for l in loans), default=0)
        
        return {
            'timestamp': datetime.now().isoformat(),
            'income': {
                'interest_earned': round(total_interest_earned, 2),
                'fees_collected': round(total_fees, 2),
                'total_revenue': round(total_revenue, 2)
            },
            'losses': {
                'defaulted_amount': round(total_defaulted_amount, 2),
                'amount_recovered': round(total_recovered, 2),
                'net_losses': round(net_losses, 2),
                'recovery_rate': round((total_recovered / total_defaulted_amount * 100) if total_defaulted_amount > 0 else 0, 2)
            },
            'loan_sizes': {
                'average': round(avg_loan_size, 2),
                'minimum': round(min_loan, 2),
                'maximum': round(max_loan, 2)
            },
            'loan_counts': {
                'active': len(active_loans),
                'completed': len(completed_loans),
                'defaulted': len(defaulted_loans)
            }
        }
    
    def calculate_customer_metrics(self, customers: list, loans: list) -> dict:
        """Calculate customer-related metrics."""
        if not customers:
            return {'total_customers': 0}
        
        total_customers = len(customers)
        
        # Customers by status
        active_customers = len([c for c in customers if c.get('status') == 'active'])
        inactive_customers = total_customers - active_customers
        
        # Customers with loans
        customer_loan_map = defaultdict(int)
        for loan in loans:
            customer_id = loan.get('customer_id')
            if customer_id:
                customer_loan_map[customer_id] += 1
        
        customers_with_loans = len(customer_loan_map)
        repeat_customers = sum(1 for count in customer_loan_map.values() if count > 1)
        
        return {
            'timestamp': datetime.now().isoformat(),
            'customer_summary': {
                'total_customers': total_customers,
                'active_customers': active_customers,
                'inactive_customers': inactive_customers
            },
            'customer_engagement': {
                'customers_with_loans': customers_with_loans,
                'repeat_customers': repeat_customers,
                'repeat_customer_ratio': round((repeat_customers / total_customers * 100) if total_customers > 0 else 0, 2)
            },
            'acquisition': {
                'new_this_month': 0,  # Would need timestamp tracking
                'avg_loan_per_customer': round(len(loans) / total_customers, 2) if total_customers > 0 else 0
            }
        }
    
    def calculate_efficiency_metrics(self, loans: list, payments: list) -> dict:
        """Calculate operational efficiency metrics."""
        if not loans:
            return {}
        
        # Loan processing
        total_loans = len(loans)
        avg_processing_time = 0  # Would need timestamp tracking
        
        # Payment efficiency
        on_time_payments = 0
        late_payments = 0
        
        if payments:
            for payment in payments:
                # Simple check - would need actual due dates
                if payment.get('status') == 'completed':
                    on_time_payments += 1
                else:
                    late_payments += 1
        
        total_payments = on_time_payments + late_payments
        on_time_ratio = (on_time_payments / total_payments * 100) if total_payments > 0 else 0
        
        return {
            'timestamp': datetime.now().isoformat(),
            'processing': {
                'total_loans_processed': total_loans,
                'avg_processing_time_days': avg_processing_time
            },
            'payment_performance': {
                'total_payments': total_payments,
                'on_time_payments': on_time_payments,
                'late_payments': late_payments,
                'on_time_ratio': round(on_time_ratio, 2)
            }
        }
    
    def _empty_portfolio_metrics(self) -> dict:
        """Return empty portfolio metrics template."""
        return {
            'timestamp': datetime.now().isoformat(),
            'portfolio_summary': {
                'total_loans': 0,
                'total_portfolio_value': 0,
                'active_loans': 0,
                'completed_loans': 0,
                'defaulted_loans': 0,
                'outstanding_balance': 0,
                'completed_amount': 0
            },
            'portfolio_ratios': {
                'active_ratio': 0,
                'completion_ratio': 0,
                'default_ratio': 0
            },
            'status_breakdown': {},
            'amount_by_status': {}
        }
    
    def _empty_financial_metrics(self) -> dict:
        """Return empty financial metrics template."""
        return {
            'timestamp': datetime.now().isoformat(),
            'income': {
                'interest_earned': 0,
                'fees_collected': 0,
                'total_revenue': 0
            },
            'losses': {
                'defaulted_amount': 0,
                'amount_recovered': 0,
                'net_losses': 0,
                'recovery_rate': 0
            },
            'loan_sizes': {
                'average': 0,
                'minimum': 0,
                'maximum': 0
            },
            'loan_counts': {
                'active': 0,
                'completed': 0,
                'defaulted': 0
            }
        }
    
    def calculate_trend_analysis(self, historical_data: list) -> dict:
        """
        Analyze trends over time.
        
        Args:
            historical_data: List of historical metric snapshots
        
        Returns:
            dict: Trend analysis
        """
        if not historical_data or len(historical_data) < 2:
            return {'status': 'insufficient_data'}
        
        # Sort by date
        sorted_data = sorted(historical_data, key=lambda x: x.get('timestamp', ''))
        
        # Get latest and previous
        latest = sorted_data[-1]
        previous = sorted_data[-2] if len(sorted_data) > 1 else sorted_data[0]
        
        # Calculate changes
        changes = {}
        for key in ['total_portfolio_value', 'active_loans', 'defaulted_loans']:
            if key in latest and key in previous:
                change = latest[key] - previous[key]
                change_pct = (change / previous[key] * 100) if previous[key] > 0 else 0
                changes[key] = {
                    'value': round(change, 2),
                    'percentage': round(change_pct, 2),
                    'trend': 'up' if change > 0 else 'down' if change < 0 else 'stable'
                }
        
        return {
            'timestamp': datetime.now().isoformat(),
            'period_analyzed': len(sorted_data),
            'changes': changes
        }
