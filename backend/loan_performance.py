"""
Loan Performance Monitoring and Analytics Module
Tracks loan performance, default risk, and portfolio metrics
"""

from datetime import datetime
from typing import Dict, List

class LoanPerformanceMonitor:
    """Monitor loan performance and portfolio health."""
    
    def __init__(self):
        pass
    
    def assess_loan_health(self, loan_id: str, 
                          loan_data: Dict,
                          payment_history: Dict,
                          financial_profile: Dict) -> Dict:
        """
        Assess health of individual loan.
        
        Returns:
            Loan health assessment with risk rating
        """
        
        # Payment performance
        payment_rate = payment_history.get('payment_rate', 0) or 0
        on_time_rate = payment_history.get('on_time_rate', 0) or 0
        arrears = payment_history.get('arrears_count', 0)
        par_status = payment_history.get('par_status', 'PAR 0')
        
        # Financial metrics
        dti = financial_profile.get('ratios', {}).get('total_dti', 0)
        net_worth = financial_profile.get('net_worth', 0)
        
        # Calculate health score
        health_score = self._calculate_loan_health_score(
            payment_rate, on_time_rate, arrears, dti, net_worth
        )
        
        # Determine status
        if health_score >= 90:
            status = 'Excellent'
            risk_level = 'Very Low'
        elif health_score >= 75:
            status = 'Good'
            risk_level = 'Low'
        elif health_score >= 60:
            status = 'Fair'
            risk_level = 'Medium'
        elif health_score >= 40:
            status = 'Poor'
            risk_level = 'High'
        else:
            status = 'Critical'
            risk_level = 'Very High'
        
        # Actions
        actions = self._recommend_actions(status, arrears, par_status)
        
        return {
            'loan_id': loan_id,
            'assessment_date': datetime.utcnow().isoformat(),
            'health_score': round(health_score, 2),
            'status': status,
            'risk_level': risk_level,
            'metrics': {
                'payment_rate': payment_rate,
                'on_time_rate': on_time_rate,
                'arrears': arrears,
                'par_status': par_status,
                'dti': dti,
                'net_worth': net_worth
            },
            'recommended_actions': actions,
            'monitoring_frequency': 'Weekly' if risk_level in ['High', 'Very High'] else 'Monthly'
        }
    
    def _calculate_loan_health_score(self, payment_rate: float, 
                                     on_time_rate: float,
                                     arrears: int,
                                     dti: float,
                                     net_worth: float) -> float:
        """Calculate loan health score (0-100)."""
        
        score = 100
        
        # Payment performance (40%)
        score_payment = payment_rate * 0.4
        
        # On-time rate (30%)
        score_ontime = on_time_rate * 0.3
        
        # Arrears penalty (15%)
        if arrears == 0:
            score_arrears = 15
        elif arrears == 1:
            score_arrears = 10
        elif arrears <= 2:
            score_arrears = 5
        else:
            score_arrears = 0
        
        # Financial health (15%)
        if dti <= 30 and net_worth > 0:
            score_dti = 15
        elif dti <= 50 and net_worth > 0:
            score_dti = 10
        elif net_worth > 0:
            score_dti = 5
        else:
            score_dti = 0
        
        return score_payment + score_ontime + score_arrears + score_dti
    
    def _recommend_actions(self, status: str, arrears: int, 
                          par_status: str) -> List[str]:
        """Generate recommended actions based on loan status."""
        
        actions = []
        
        if status == 'Excellent':
            actions.append('Continue normal monitoring')
            actions.append('Consider loan limit increase for future')
        
        elif status == 'Good':
            actions.append('Continue monthly monitoring')
            actions.append('Early warning system active')
        
        elif status == 'Fair':
            actions.append('Increase monitoring to bi-weekly')
            actions.append('Send payment reminder')
            actions.append('Offer payment restructuring if needed')
        
        elif status == 'Poor':
            actions.append('Weekly monitoring required')
            actions.append('Contact customer for payment')
            actions.append('Prepare default contingency plan')
            actions.append('Review collateral status')
        
        elif status == 'Critical':
            actions.append('Immediate action required')
            actions.append('Daily monitoring')
            actions.append('Escalate to management')
            actions.append('Initiate recovery procedures')
            actions.append('Evaluate collateral liquidation')
        
        # PAR-specific actions
        if 'PAR 90' in par_status:
            actions.append('Classify as default - 90+ days overdue')
        elif 'PAR 60' in par_status:
            actions.append('Send formal payment demand')
        elif 'PAR 30' in par_status:
            actions.append('Send payment reminder notice')
        
        return actions
    
    def calculate_default_probability(self, 
                                     payment_history: Dict,
                                     financial_profile: Dict,
                                     credit_score: float) -> Dict:
        """
        Calculate probability of default using multiple factors.
        
        Returns:
            Default probability and risk assessment
        """
        
        # Weight payment history (40%)
        arrears = payment_history.get('arrears_count', 0)
        late_payments = payment_history.get('payments_late', 0)
        
        if arrears >= 3 or late_payments >= 3:
            payment_risk = 95
        elif arrears >= 2 or late_payments >= 2:
            payment_risk = 70
        elif arrears >= 1 or late_payments >= 1:
            payment_risk = 40
        else:
            payment_risk = 10
        
        # Weight DTI (30%)
        dti = financial_profile.get('ratios', {}).get('total_dti', 0)
        
        if dti > 60:
            dti_risk = 80
        elif dti > 50:
            dti_risk = 60
        elif dti > 40:
            dti_risk = 40
        elif dti > 30:
            dti_risk = 20
        else:
            dti_risk = 10
        
        # Weight credit score (20%)
        if credit_score < 400:
            credit_risk = 80
        elif credit_score < 500:
            credit_risk = 60
        elif credit_score < 650:
            credit_risk = 40
        elif credit_score < 800:
            credit_risk = 20
        else:
            credit_risk = 5
        
        # Weight net worth (10%)
        net_worth = financial_profile.get('net_worth', 0)
        
        if net_worth < 0:
            networth_risk = 80
        elif net_worth < financial_profile.get('monthly_income', 1) * 6:
            networth_risk = 40
        else:
            networth_risk = 10
        
        # Calculate weighted average
        default_probability = (
            payment_risk * 0.40 +
            dti_risk * 0.30 +
            credit_risk * 0.20 +
            networth_risk * 0.10
        )
        
        # Determine risk category
        if default_probability < 15:
            risk_category = 'Very Low'
        elif default_probability < 30:
            risk_category = 'Low'
        elif default_probability < 50:
            risk_category = 'Medium'
        elif default_probability < 70:
            risk_category = 'High'
        else:
            risk_category = 'Very High'
        
        return {
            'default_probability': round(default_probability, 2),
            'risk_category': risk_category,
            'component_risks': {
                'payment_history': payment_risk,
                'debt_to_income': dti_risk,
                'credit_score': credit_risk,
                'net_worth': networth_risk
            },
            'mitigation_recommended': risk_category in ['High', 'Very High']
        }
    
    def calculate_portfolio_metrics(self, loans: List[Dict],
                                   payment_histories: List[Dict]) -> Dict:
        """
        Calculate portfolio-level metrics.
        
        Returns:
            Portfolio health metrics
        """
        
        if not loans:
            return {'error': 'No loans in portfolio'}
        
        total_value = sum(l.get('approved_amount', 0) for l in loans)
        total_outstanding = sum(l.get('remaining_balance', l.get('approved_amount', 0)) 
                               for l in loans)
        
        # PAR calculations
        par_30_amount = 0
        par_60_amount = 0
        par_90_amount = 0
        
        for payment_hist in payment_histories:
            arrears = payment_hist.get('arrears_details', [])
            loan_amount = next((l.get('approved_amount', 0) for l in loans 
                              if l.get('loan_id') == payment_hist.get('loan_id')), 0)
            
            for arr in arrears:
                days = arr.get('days_overdue', 0)
                if days >= 90:
                    par_90_amount += loan_amount
                elif days >= 60:
                    par_60_amount += loan_amount
                elif days >= 30:
                    par_30_amount += loan_amount
        
        # Calculate rates
        par_30_rate = (par_30_amount / total_value * 100) if total_value > 0 else 0
        par_60_rate = (par_60_amount / total_value * 100) if total_value > 0 else 0
        par_90_rate = (par_90_amount / total_value * 100) if total_value > 0 else 0
        
        # Portfolio risk level
        if par_90_rate > 5:
            portfolio_risk = 'Critical'
        elif par_60_rate > 5 or par_90_rate > 2:
            portfolio_risk = 'High'
        elif par_30_rate > 5 or par_60_rate > 2:
            portfolio_risk = 'Medium'
        elif par_30_rate > 2:
            portfolio_risk = 'Low'
        else:
            portfolio_risk = 'Very Low'
        
        return {
            'total_loans': len(loans),
            'portfolio_value': round(total_value, 2),
            'total_outstanding': round(total_outstanding, 2),
            'portfolio_at_risk': {
                'par_30_amount': round(par_30_amount, 2),
                'par_30_rate': round(par_30_rate, 2),
                'par_60_amount': round(par_60_amount, 2),
                'par_60_rate': round(par_60_rate, 2),
                'par_90_amount': round(par_90_amount, 2),
                'par_90_rate': round(par_90_rate, 2)
            },
            'portfolio_risk_level': portfolio_risk,
            'recommendation': 'Monitor closely' if portfolio_risk in ['High', 'Critical'] else 'Normal monitoring'
        }


def assess_loan_health(loan_id: str, loan_data: Dict,
                      payment_history: Dict, 
                      financial_profile: Dict) -> Dict:
    """Quick function to assess loan health."""
    monitor = LoanPerformanceMonitor()
    return monitor.assess_loan_health(loan_id, loan_data, payment_history, financial_profile)


if __name__ == '__main__':
    print("Loan Performance Monitor - Ready to assess loan health")
