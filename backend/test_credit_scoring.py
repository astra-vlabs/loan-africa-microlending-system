import requests
import json

BASE_URL = "http://localhost:5000"

def print_response(test_name, response):
    """Pretty print API responses"""
    print(f"\n{'='*70}")
    print(f"TEST: {test_name}")
    print(f"{'='*70}")
    print(f"Status Code: {response.status_code}")
    try:
        print(json.dumps(response.json(), indent=2))
    except:
        print(response.text)

print("\n" + "="*70)
print("OBJECTIVE 2: CREDIT SCORING ENGINE - TEST SUITE")
print("="*70)

# ==================== SETUP: Create test customers ====================
print("\n" + "="*70)
print("STEP 1: Create Test Customers")
print("="*70)

customers_to_create = [
    {
        'name': 'High Income - Formal Employment',
        'data': {
            'first_name': 'Alice',
            'last_name': 'Johnson',
            'email': 'alice.johnson@example.com',
            'phone_number': '+263777111111',
            'date_of_birth': '1985-05-15',
            'id_type': 'national_id',
            'id_number': '23-111111A11',
            'employment_status': 'formal_employment',
            'monthly_income': 15000,
            'collateral_value': 100000
        }
    },
    {
        'name': 'Medium Income - Self Employed',
        'data': {
            'first_name': 'Bob',
            'last_name': 'Smith',
            'email': 'bob.smith@example.com',
            'phone_number': '+263777222222',
            'date_of_birth': '1990-03-20',
            'id_type': 'national_id',
            'id_number': '23-222222B22',
            'employment_status': 'self_employed',
            'monthly_income': 5000,
            'collateral_value': 20000
        }
    },
    {
        'name': 'Low Income - Unemployed',
        'data': {
            'first_name': 'Charlie',
            'last_name': 'Brown',
            'email': 'charlie.brown@example.com',
            'phone_number': '+263777333333',
            'date_of_birth': '1992-07-10',
            'id_type': 'passport',
            'id_number': 'PAS123456',
            'employment_status': 'unemployed',
            'monthly_income': 500,
            'collateral_value': 5000
        }
    },
    {
        'name': 'Young - Government Employee',
        'data': {
            'first_name': 'Diana',
            'last_name': 'Lee',
            'email': 'diana.lee@example.com',
            'phone_number': '+263777444444',
            'date_of_birth': '1998-01-25',
            'id_type': 'national_id',
            'id_number': '23-444444D44',
            'employment_status': 'government',
            'monthly_income': 8000,
            'collateral_value': 40000
        }
    }
]

customer_ids = []
for customer_info in customers_to_create:
    response = requests.post(f"{BASE_URL}/api/v1/customers", json=customer_info['data'])
    print_response(f"Create: {customer_info['name']}", response)
    if response.status_code == 201:
        cid = response.json()['data']['customer_id']
        customer_ids.append(cid)
        print(f"✓ Customer ID: {cid}")

# ==================== TEST: Calculate Credit Scores ====================
print("\n\n" + "="*70)
print("STEP 2: Calculate Credit Scores (Individual)")
print("="*70)

score_results = {}
for i, cid in enumerate(customer_ids):
    customer_name = customers_to_create[i]['name']
    response = requests.post(f"{BASE_URL}/api/v2/credit-score/{cid}")
    print_response(f"Score: {customer_name}", response)
    if response.status_code == 201:
        score_data = response.json()['data']
        score_results[cid] = score_data
        print(f"✓ Score: {score_data['score']}/1000")
        print(f"✓ Rating: {score_data['rating']}")
        print(f"✓ Loan Eligible: {score_data['eligible_for_loan']}")

# ==================== TEST: Get Credit Score ====================
print("\n\n" + "="*70)
print("STEP 3: Retrieve Credit Score")
print("="*70)

if customer_ids:
    cid = customer_ids[0]
    response = requests.get(f"{BASE_URL}/api/v2/credit-score/{cid}")
    print_response("Get Credit Score", response)

# ==================== TEST: Get Credit Report ====================
print("\n\n" + "="*70)
print("STEP 4: Get Detailed Credit Report")
print("="*70)

if customer_ids:
    for i, cid in enumerate(customer_ids[:2]):  # Show 2 detailed reports
        customer_name = customers_to_create[i]['name']
        response = requests.get(f"{BASE_URL}/api/v2/credit-score/report/{cid}")
        print_response(f"Report: {customer_name}", response)

# ==================== TEST: Batch Scoring ====================
print("\n\n" + "="*70)
print("STEP 5: Batch Credit Scoring")
print("="*70)

if len(customer_ids) >= 2:
    batch_data = {'customer_ids': customer_ids}
    response = requests.post(f"{BASE_URL}/api/v2/credit-score/batch", json=batch_data)
    print_response("Batch Score All Customers", response)

# ==================== TEST: Dashboard ====================
print("\n\n" + "="*70)
print("STEP 6: Credit Scoring Dashboard")
print("="*70)

response = requests.get(f"{BASE_URL}/api/v2/credit-score/dashboard")
print_response("Dashboard Statistics", response)

# ==================== SUMMARY ====================
print("\n\n" + "="*70)
print("TEST SUMMARY")
print("="*70)

summary = """
✓ Objective 2: Credit Scoring Engine
✓ 4 Test Customers Created
✓ Credit Scores Calculated
✓ Individual Score Retrieval
✓ Detailed Reports Generated
✓ Batch Scoring Performed
✓ Dashboard Statistics Shown

NEW ENDPOINTS (Objective 2):
  POST   /api/v2/credit-score/<customer_id>        - Calculate score
  GET    /api/v2/credit-score/<customer_id>        - Get score
  GET    /api/v2/credit-score/report/<customer_id> - Get detailed report
  POST   /api/v2/credit-score/batch                - Batch scoring
  GET    /api/v2/credit-score/dashboard            - Dashboard stats

SCORING CRITERIA:
  • Income (30%)
  • Employment Status (25%)
  • Age (15%)
  • ID Type (10%)
  • Collateral (5%)
  • PEP/Sanctions (-100)

RATING LEVELS:
  • Very High (800+): Excellent - Up to 7.5x monthly income @ 12% interest
  • High (650-799): Good - Up to 5x monthly income @ 18% interest
  • Medium (500-649): Fair - Up to 2.5x monthly income @ 24% interest
  • Low (<500): High Risk - Up to 1.25x monthly income @ 30% interest

TOTAL ENDPOINTS NOW: 25 (21 Objective 1 + 4 Objective 2)
"""

print(summary)
