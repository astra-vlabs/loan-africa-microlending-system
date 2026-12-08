"""
Credit Scoring Engine for Zimbabwe Microlending
Rule-based scoring system - Fast & Transparent
Evaluation time: <100ms
"""

from datetime import datetime, date
from typing import Dict, Tuple

class CreditScorer:
    """
    Credit scoring engine using rule-based approach.
    
    Risk Ratings:
    - Very High (800+): Excellent
    - High (650-799): Good
    - Medium (500-649): Fair
    - Low (<500): High Risk
    """
    
    def __init__(self):
        self.max_score = 1000
        self.min_score = 0
    
    def calculate_score(self, customer_data: Dict) -> Dict:
        """
        Calculate credit score for a customer.
        
        Args:
            customer_data: Dictionary with customer information
            
        Returns:
            Dictionary with score, rating, breakdown, and recommendations
        """
        
        # Initialize score
        score = 500  # Base score
        breakdown = {}
        penalties = []
        
        # ========== COMPLIANCE CHECKS (Auto-fail) ==========
        if customer_data.get('is_pep'):
            return self._failed_score("Customer is PEP (Politically Exposed Person)", breakdown)
        
        if customer_data.get('is_sanctioned'):
            return self._failed_score("Customer is on sanctions list", breakdown)
        
        # ========== INCOME SCORING (30% weight) ==========
        monthly_income = float(customer_data.get('monthly_income', 0))
        income_score = self._score_income(monthly_income)
        score += income_score * 0.30
        breakdown['income'] = {
            'value': monthly_income,
            'score': income_score,
            'weight': 0.30,
            'contribution': income_score * 0.30
        }
        
        # ========== EMPLOYMENT SCORING (25% weight) ==========
        employment_status = customer_data.get('employment_status', 'unknown')
        employment_score = self._score_employment(employment_status)
        score += employment_score * 0.25
        breakdown['employment'] = {
            'status': employment_status,
            'score': employment_score,
            'weight': 0.25,
            'contribution': employment_score * 0.25
        }
        
        # ========== AGE SCORING (15% weight) ==========
        dob = customer_data.get('date_of_birth')
        age = self._calculate_age(dob)
        age_score = self._score_age(age)
        score += age_score * 0.15
        breakdown['age'] = {
            'value': age,
            'score': age_score,
            'weight': 0.15,
            'contribution': age_score * 0.15
        }
        
        # ========== ID TYPE SCORING (10% weight) ==========
        id_type = customer_data.get('id_type', 'unknown')
        id_score = self._score_id_type(id_type)
        score += id_score * 0.10
        breakdown['id_type'] = {
            'type': id_type,
            'score': id_score,
            'weight': 0.10,
            'contribution': id_score * 0.10
        }
        
        # ========== OPTIONAL: COLLATERAL (5% weight) ==========
        collateral_value = float(customer_data.get('collateral_value', 0))
        collateral_score = self._score_collateral(collateral_value, monthly_income)
        if collateral_value > 0:
            score += collateral_score * 0.05
            breakdown['collateral'] = {
                'value': collateral_value,
                'score': collateral_score,
                'weight': 0.05,
                'contribution': collateral_score * 0.05
            }
        
        # ========== CLAMP SCORE ==========
        final_score = max(self.min_score, min(self.max_score, score))
        
        # ========== DETERMINE RATING ==========
        rating = self._get_rating(final_score)
        
        # ========== RECOMMENDATIONS ==========
        recommendations = self._get_recommendations(final_score, rating, customer_data)
        
        return {
            'score': round(final_score, 2),
            'max_score': self.max_score,
            'rating': rating,
            'breakdown': breakdown,
            'penalties': penalties,
            'recommendations': recommendations,
            'eligible_for_loan': final_score >= 500,
            'max_loan_amount': self._calculate_max_loan(final_score, monthly_income),
            'interest_rate': self._calculate_interest_rate(final_score)
        }
    
    # ========== SCORING FUNCTIONS ==========
    
    def _score_income(self, monthly_income: float) -> int:
        """Score based on monthly income."""
        if monthly_income < 1000:
            return 200
        elif monthly_income < 2500:
            return 350
        elif monthly_income < 5000:
            return 500
        elif monthly_income < 10000:
            return 700
        else:
            return 900
    
    def _score_employment(self, employment_status: str) -> int:
        """Score based on employment status."""
        employment_scores = {
            'formal_employment': 850,
            'government': 900,
            'semi_formal': 600,
            'self_employed': 400,
            'unemployed': 200,
            'retired': 500
        }
        return employment_scores.get(employment_status, 300)
    
    def _score_age(self, age: int) -> int:
        """Score based on age."""
        if age < 21:
            return 300
        elif age < 25:
            return 400
        elif age < 35:
            return 600
        elif age < 55:
            return 800
        elif age < 65:
            return 700
        else:
            return 500
    
    def _score_id_type(self, id_type: str) -> int:
        """Score based on ID type."""
        id_scores = {
            'national_id': 900,
            'passport': 850,
            'drivers_license': 800,
            'other': 400
        }
        return id_scores.get(id_type, 400)
    
    def _score_collateral(self, collateral_value: float, monthly_income: float) -> int:
        """Score based on collateral coverage."""
        if monthly_income == 0:
            return 400
        collateral_ratio = collateral_value / monthly_income
        if collateral_ratio >= 12:  # >= 1 year income
            return 900
        elif collateral_ratio >= 6:  # >= 6 months income
            return 750
        elif collateral_ratio >= 3:  # >= 3 months income
            return 600
        else:
            return 400
    
    def _calculate_age(self, dob) -> int:
        """Calculate age from date of birth."""
        if not dob:
            return 30  # Default
        try:
            if isinstance(dob, str):
                dob = datetime.strptime(dob, '%Y-%m-%d').date()
            today = date.today()
            return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        except:
            return 30
    
    def _get_rating(self, score: float) -> str:
        """Convert score to risk rating."""
        if score >= 800:
            return 'Very High'
        elif score >= 650:
            return 'High'
        elif score >= 500:
            return 'Medium'
        else:
            return 'Low'
    
    def _get_recommendations(self, score: float, rating: str, customer_data: Dict) -> list:
        """Generate recommendations based on score."""
        recommendations = []
        
        if rating == 'Very High':
            recommendations.append('✓ Excellent credit profile - approve immediately')
            recommendations.append('✓ Consider premium loan terms (lower interest)')
            recommendations.append('✓ Eligible for higher loan amounts')
        
        elif rating == 'High':
            recommendations.append('✓ Good credit profile - approve')
            recommendations.append('✓ Standard loan terms recommended')
            recommendations.append('✓ Monitor payment history')
        
        elif rating == 'Medium':
            recommendations.append('⚠ Fair credit profile - requires documentation')
            recommendations.append('⚠ Request additional collateral/guarantor')
            recommendations.append('⚠ Higher interest rate recommended')
            recommendations.append('⚠ Smaller loan amount suggested')
        
        else:  # Low
            recommendations.append('✗ High risk - require strong collateral')
            recommendations.append('✗ Co-signer/guarantor required')
            recommendations.append('✗ Additional financial documentation needed')
            recommendations.append('✗ Consider higher interest rate')
            recommendations.append('✗ Smaller loan amount only')
        
        # Income-based recommendations
        if float(customer_data.get('monthly_income', 0)) < 2000:
            recommendations.append('→ Low income - suggest microloan (<ZWL 50,000)')
        
        # Employment-based recommendations
        employment = customer_data.get('employment_status')
        if employment == 'self_employed':
            recommendations.append('→ Self-employed - require business documentation')
        
        return recommendations
    
    def _calculate_max_loan(self, score: float, monthly_income: float) -> float:
        """Calculate maximum loan amount based on score and income."""
        # Standard: max 5x monthly income
        base_amount = monthly_income * 5
        
        if score >= 800:
            return round(base_amount * 1.5, 2)  # 7.5x income
        elif score >= 650:
            return round(base_amount * 1.0, 2)  # 5x income
        elif score >= 500:
            return round(base_amount * 0.5, 2)  # 2.5x income
        else:
            return round(base_amount * 0.25, 2)  # 1.25x income
    
    def _calculate_interest_rate(self, score: float) -> float:
        """Calculate interest rate based on score."""
        if score >= 800:
            return 12.0  # 12% - Excellent
        elif score >= 650:
            return 18.0  # 18% - Good
        elif score >= 500:
            return 24.0  # 24% - Fair
        else:
            return 30.0  # 30% - High Risk
    
    def _failed_score(self, reason: str, breakdown: Dict) -> Dict:
        """Return failed scoring result."""
        return {
            'score': 0,
            'max_score': self.max_score,
            'rating': 'Failed',
            'failure_reason': reason,
            'breakdown': breakdown,
            'eligible_for_loan': False,
            'max_loan_amount': 0,
            'interest_rate': 0,
            'recommendations': [f'✗ Application rejected: {reason}']
        }


# ========== CONVENIENCE FUNCTIONS ==========

def score_customer(customer_data: Dict) -> Dict:
    """Quick function to score a customer."""
    scorer = CreditScorer()
    return scorer.calculate_score(customer_data)


if __name__ == '__main__':
    # Test example
    test_customer = {
        'first_name': 'John',
        'last_name': 'Doe',
        'date_of_birth': '1985-05-15',
        'employment_status': 'formal_employment',
        'monthly_income': 8000,
        'id_type': 'national_id',
        'is_pep': False,
        'is_sanctioned': False,
        'collateral_value': 50000
    }
    
    result = score_customer(test_customer)
    
    print("\n" + "="*60)
    print("CREDIT SCORING RESULT")
    print("="*60)
    print(f"\nCustomer: {test_customer['first_name']} {test_customer['last_name']}")
    print(f"Score: {result['score']} / {result['max_score']}")
    print(f"Rating: {result['rating']}")
    print(f"Eligible for loan: {result['eligible_for_loan']}")
    print(f"Max loan amount: ZWL {result['max_loan_amount']:,.2f}")
    print(f"Interest rate: {result['interest_rate']}%")
    print(f"\nRecommendations:")
    for rec in result['recommendations']:
        print(f"  {rec}")
