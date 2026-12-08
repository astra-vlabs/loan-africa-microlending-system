"""
Financial Profile Module for Zimbabwe Microlending System
Analyzes customer DTI, financial health, and repayment capacity
"""

class FinancialProfile:
    """Manages customer financial profiles and capacity analysis."""
    
    def __init__(self):
        """Initialize financial profile analyzer."""
        self.dti_thresholds = {
            'excellent': (0, 30),
            'good': (30, 40),
            'fair': (40, 50),
            'poor': (50, 100)
        }
    
    def create_financial_profile(self, customer_id: str, customer_data: dict) -> dict:
        """
        Create a financial profile for a customer.
        
        Args:
            customer_id: Unique customer identifier
            customer_data: Customer information including income and liabilities
        
        Returns:
            dict: Complete financial profile with all analysis
        """
        # Extract or default income information
        income_data = customer_data.get('income', {})
        monthly_income = income_data.get('monthly', 15000)
        secondary_income = income_data.get('secondary_monthly', 0)
        income_stability = income_data.get('income_stability', 'stable')
        
        # Extract or default asset information
        assets_data = customer_data.get('assets', {})
        collateral_value = assets_data.get('collateral_value', 100000)
        savings = assets_data.get('savings', 25000)
        other_assets = assets_data.get('other_assets', 15000)
        
        # Extract or default liability information
        liabilities_data = customer_data.get('liabilities', {})
        existing_loans = liabilities_data.get('existing_loans', 5000)
        existing_monthly_debt = liabilities_data.get('existing_monthly_debt', 2000)
        credit_cards = liabilities_data.get('credit_cards', 3000)
        other_obligations = liabilities_data.get('other_obligations', 500)
        rental_housing = liabilities_data.get('rental_housing', 5000)
        utilities = liabilities_data.get('utilities', 500)
        dependents_support = liabilities_data.get('dependents_support', 2000)
        
        # Build complete profile with both field formats (for compatibility)
        profile = {
            'customer_id': customer_id,
            'income': {
                'monthly': monthly_income,
                'annual': monthly_income * 12,
                'secondary_monthly': secondary_income,
                'income_stability': income_stability
            },
            'assets': {
                'collateral_value': collateral_value,
                'collateral': collateral_value,
                'savings': savings,
                'other_assets': other_assets,
                'liquid_assets': other_assets
            },
            'liabilities': {
                'existing_loans': existing_loans,
                'existing_monthly_debt': existing_monthly_debt,
                'credit_cards': credit_cards,
                'credit_obligations': credit_cards,
                'other_obligations': other_obligations,
                'rental_housing': rental_housing,
                'utilities': utilities,
                'dependents_support': dependents_support
            }
        }
        
        return profile
    
    def calculate_debt_to_income(self, profile: dict) -> dict:
        """
        Calculate Debt-to-Income (DTI) ratio and analysis.
        
        Returns:
            dict: DTI analysis with ratios, health status, and scores
        """
        # Income components
        primary_income = profile['income']['monthly']
        secondary_income = profile['income'].get('secondary_monthly', 0)
        total_monthly_income = primary_income + secondary_income
        
        # Debt obligations
        existing_loans = profile['liabilities'].get('existing_loans', 0)
        credit_obligations = profile['liabilities'].get('credit_obligations', 0)
        rental_housing = profile['liabilities'].get('rental_housing', 0)
        utilities = profile['liabilities'].get('utilities', 0)
        dependents_support = profile['liabilities'].get('dependents_support', 0)
        
        total_monthly_obligations = (
            existing_loans + 
            credit_obligations + 
            rental_housing + 
            utilities + 
            dependents_support
        )
        
        # Calculate net available income
        net_monthly_available = total_monthly_income - total_monthly_obligations
        
        # Calculate DTI ratio (%)
        total_dti = (total_monthly_obligations / total_monthly_income * 100) if total_monthly_income > 0 else 0
        
        # Sub-ratios
        housing_ratio = (rental_housing / total_monthly_income * 100) if total_monthly_income > 0 else 0
        debt_ratio = (credit_obligations / total_monthly_income * 100) if total_monthly_income > 0 else 0
        
        # Determine DTI health
        dti_health = self._assess_dti_health(total_dti)
        
        # DTI Score (0-100: 100 = healthiest, 0 = worst)
        dti_score = self._calculate_dti_score(total_dti, net_monthly_available, total_monthly_income)
        
        return {
            'monthly_income': total_monthly_income,
            'total_monthly_obligations': total_monthly_obligations,
            'net_monthly_available': net_monthly_available,
            'total_dti': round(total_dti, 2),
            'ratios': {
                'total_dti': round(total_dti, 2),
                'housing_ratio': round(housing_ratio, 2),
                'debt_ratio': round(debt_ratio, 2)
            },
            'health': dti_health,
            'dti_health': dti_health,
            'dti_score': dti_score,
            'breakdown': {
                'existing_loans': existing_loans,
                'credit_obligations': credit_obligations,
                'rental_housing': rental_housing,
                'utilities': utilities,
                'dependents_support': dependents_support
            }
        }
    
    def _assess_dti_health(self, dti_ratio: float) -> str:
        """Assess DTI health status."""
        if dti_ratio <= 30:
            return 'Excellent'
        elif dti_ratio <= 40:
            return 'Good'
        elif dti_ratio <= 50:
            return 'Fair'
        else:
            return 'Poor'
    
    def _calculate_dti_score(self, dti: float, net_available: float, monthly_income: float) -> int:
        """Calculate DTI score (0-100)."""
        if dti <= 30:
            base_score = 100
        elif dti <= 40:
            base_score = 90
        elif dti <= 50:
            base_score = 70
        else:
            base_score = 40
        
        # Bonus for good net available income
        if net_available >= monthly_income * 0.5:
            base_score += 10
        elif net_available >= monthly_income * 0.3:
            base_score += 5
        else:
            base_score -= 10
        
        return max(0, min(100, base_score))
    
    
    def calculate_net_worth(self, profile: dict) -> dict:
        """Calculate net worth and financial position."""
        # Assets
        collateral = profile['assets'].get('collateral_value', 0)
        savings = profile['assets'].get('savings', 0)
        other_assets = profile['assets'].get('other_assets', 0)
        total_assets = collateral + savings + other_assets
        
        # Liabilities
        existing_loans = profile['liabilities'].get('existing_loans', 0)
        credit_cards = profile['liabilities'].get('credit_cards', 0)
        other_obligations = profile['liabilities'].get('other_obligations', 0)
        total_liabilities = existing_loans + credit_cards + other_obligations
        
        # Net worth
        net_worth = total_assets - total_liabilities
        leverage_ratio = (total_liabilities / total_assets * 100) if total_assets > 0 else 0
        
        return {
            'total_assets': total_assets,
            'total_liabilities': total_liabilities,
            'net_worth': net_worth,
            'leverage_ratio': round(leverage_ratio, 2),
            'asset_breakdown': {
                'collateral': collateral,
                'savings': savings,
                'other_assets': other_assets
            }
        }
    
    def analyze_financial_health(self, profile: dict) -> dict:
        """
        Comprehensive financial health analysis.
        
        Returns:
            dict: Assets, liabilities, net worth, leverage analysis
        """
        # Assets
        liquid_assets = profile['assets'].get('liquid_assets', 0)
        collateral_value = profile['assets'].get('collateral', 0)
        savings = profile['assets'].get('savings', 0)
        total_assets = liquid_assets + collateral_value + savings
        
        # Liabilities
        total_liabilities = (
            profile['liabilities'].get('existing_loans', 0) +
            profile['liabilities'].get('credit_obligations', 0) +
            profile['liabilities'].get('rental_housing', 0) +
            profile['liabilities'].get('utilities', 0) +
            profile['liabilities'].get('dependents_support', 0)
        )
        
        # Net worth
        net_worth = total_assets - total_liabilities
        
        # Leverage ratio (liabilities as % of assets)
        leverage_ratio = (total_liabilities / total_assets * 100) if total_assets > 0 else 0
        
        # Financial stability assessment
        stability = self._assess_financial_stability(profile)
        
        return {
            'assets': {
                'liquid_assets': liquid_assets,
                'collateral': collateral_value,
                'savings': savings,
                'total_assets': total_assets
            },
            'liabilities': {
                'total_liabilities': total_liabilities
            },
            'net_worth': {
                'total_assets': total_assets,
                'total_liabilities': total_liabilities,
                'net_worth': net_worth
            },
            'leverage_ratio': round(leverage_ratio, 2),
            'financial_stability': stability
        }
    
    def _assess_financial_stability(self, profile: dict) -> str:
        """Assess overall financial stability."""
        # Calculate stability indicators
        has_savings = profile['assets'].get('savings', 0) > 0
        has_collateral = profile['assets'].get('collateral', 0) > 0
        income_stability = profile['income'].get('income_stability', 'unstable')
        
        if has_collateral and has_savings and income_stability == 'stable':
            return 'Strong'
        elif (has_savings or has_collateral) and income_stability in ['stable', 'semi-stable']:
            return 'Moderate'
        elif income_stability == 'stable':
            return 'Fair'
        else:
            return 'Weak'
    
    def calculate_repayment_capacity(self, 
                                     profile: dict,
                                     proposed_loan_amount: float,
                                     proposed_term_months: int,
                                     annual_interest_rate: float) -> dict:
        """
        Calculate repayment capacity for a proposed loan.
        
        Args:
            profile: Customer financial profile
            proposed_loan_amount: Loan amount being requested
            proposed_term_months: Loan term in months
            annual_interest_rate: Annual interest rate (%)
        
        Returns:
            dict: Capacity analysis, affordability, recommendations
        """
        # Calculate estimated monthly payment
        monthly_rate = annual_interest_rate / 12 / 100
        if monthly_rate == 0:
            estimated_monthly = proposed_loan_amount / proposed_term_months
        else:
            numerator = monthly_rate * (1 + monthly_rate) ** proposed_term_months
            denominator = (1 + monthly_rate) ** proposed_term_months - 1
            estimated_monthly = proposed_loan_amount * numerator / denominator
        
        # Get DTI analysis
        dti_analysis = self.calculate_debt_to_income(profile)
        
        # Calculate new DTI if loan is approved
        new_total_obligations = dti_analysis['total_monthly_obligations'] + estimated_monthly
        new_dti = (new_total_obligations / dti_analysis['monthly_income'] * 100) if dti_analysis['monthly_income'] > 0 else 0
        
        # Get current values
        monthly_income = profile['income']['monthly']
        net_available = dti_analysis['net_monthly_available']
        current_dti = dti_analysis['total_dti']
        
        can_afford = net_available >= estimated_monthly and new_dti <= 50
        
        capacity_score = self._calculate_repayment_score(
            estimated_monthly,
            net_available,
            new_dti,
            profile['income']['income_stability']
        )
        
        return {
            'proposed_loan': round(proposed_loan_amount, 2),
            'proposed_term': proposed_term_months,
            'estimated_monthly_payment': round(estimated_monthly, 2),
            'current_monthly_obligations': round(dti_analysis['total_monthly_obligations'], 2),
            'new_monthly_obligations': round(new_total_obligations, 2),
            'current_dti': round(current_dti, 2),
            'projected_dti': round(new_dti, 2),
            'monthly_income': round(monthly_income, 2),
            'net_monthly_available': round(net_available, 2),
            'affordability': {
                'can_afford': can_afford,
                'capacity_score': capacity_score,
                'recommendation': 'Approve' if capacity_score >= 70 else 'Review' if capacity_score >= 50 else 'Decline'
            },
            'risk_factors': self._identify_risk_factors(profile, new_dti, capacity_score)
        }
    
    def _calculate_repayment_score(self, monthly_payment: float, 
                                   available_income: float,
                                   new_dti: float,
                                   income_stability: str) -> float:
        """Calculate repayment capacity score (0-100)."""
        
        score = 50
        
        # Payment to available income ratio
        payment_ratio = (monthly_payment / available_income) if available_income > 0 else 1.0
        
        if payment_ratio <= 0.25:
            score += 30
        elif payment_ratio <= 0.5:
            score += 20
        elif payment_ratio <= 0.75:
            score += 10
        else:
            score -= 10
        
        # DTI impact
        if new_dti <= 30:
            score += 15
        elif new_dti <= 40:
            score += 10
        elif new_dti <= 50:
            score += 5
        else:
            score -= 15
        
        # Income stability bonus
        if income_stability == 'stable':
            score += 10
        elif income_stability == 'semi-stable':
            score += 5
        
        return max(0, min(100, score))
    
    def _identify_risk_factors(self, profile: dict, projected_dti: float, capacity_score: float) -> list:
        """Identify risk factors for the proposed loan."""
        risk_factors = []
        
        # DTI risk
        if projected_dti > 50:
            risk_factors.append('High debt-to-income ratio')
        elif projected_dti > 40:
            risk_factors.append('Elevated debt-to-income ratio')
        
        # Income stability
        if profile['income'].get('income_stability') == 'unstable':
            risk_factors.append('Income instability')
        
        # Savings
        if profile['assets'].get('savings', 0) == 0:
            risk_factors.append('No emergency savings')
        
        # Collateral
        if profile['assets'].get('collateral', 0) == 0:
            risk_factors.append('No collateral')
        
        # Low capacity score
        if capacity_score < 50:
            risk_factors.append('Low repayment capacity score')
        
        return risk_factors if risk_factors else ['None identified']
