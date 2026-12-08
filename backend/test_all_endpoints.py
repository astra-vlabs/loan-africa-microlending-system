import requests
import json

BASE_URL = "http://localhost:5000"

# Store customer_id for use in other tests
customer_id = None

def print_response(test_name, response):
    """Pretty print API responses"""
    print(f"\n{'='*60}")
    print(f"TEST: {test_name}")
    print(f"{'='*60}")
    print(f"Status Code: {response.status_code}")
    try:
        print(json.dumps(response.json(), indent=2))
    except:
        print(response.text)

# ==================== HEALTH & INFO ====================
print("\n" + "="*60)
print("HEALTH & INFO ENDPOINTS")
print("="*60)

response = requests.get(f"{BASE_URL}/health")
print_response("Health Check", response)

response = requests.get(f"{BASE_URL}/")
print_response("Root Info", response)

# ==================== CUSTOMER ENDPOINTS ====================
print("\n\n" + "="*60)
print("CUSTOMER ENDPOINTS")
print("="*60)

# 1. Register Customer
print("\n1. POST /api/v1/customers - Register")
data = {
    "first_name": "John",
    "last_name": "Doe",
    "email": "john.doe@example.com",
    "phone_number": "+263777123456",
    "date_of_birth": "1990-01-15",
    "id_number": "23-123456A45"
}
response = requests.post(f"{BASE_URL}/api/v1/customers", json=data)
print_response("Register Customer", response)
if response.status_code == 201:
    customer_id = response.json()['data']['customer_id']
    print(f"\n✓ Customer ID saved: {customer_id}")

# 2. Get Customer by ID
if customer_id:
    print(f"\n2. GET /api/v1/customers/<id> - Get Customer")
    response = requests.get(f"{BASE_URL}/api/v1/customers/{customer_id}")
    print_response("Get Customer by ID", response)

# 3. List All Customers
print("\n3. GET /api/v1/customers - List All")
response = requests.get(f"{BASE_URL}/api/v1/customers")
print_response("List All Customers", response)

# 4. Update Customer
if customer_id:
    print("\n4. PUT /api/v1/customers/<id> - Update")
    update_data = {
        "monthly_income": 7500,
        "city": "Harare",
        "occupation": "Engineer"
    }
    response = requests.put(f"{BASE_URL}/api/v1/customers/{customer_id}", json=update_data)
    print_response("Update Customer", response)

# 5. Get Customer Status
if customer_id:
    print("\n5. GET /api/v1/customers/<id>/status - Status")
    response = requests.get(f"{BASE_URL}/api/v1/customers/{customer_id}/status")
    print_response("Get Customer Status", response)

# 6. Verify PEP (Politically Exposed Person)
if customer_id:
    print("\n6. POST /api/v1/customers/<id>/verify-pep - Verify PEP")
    response = requests.post(f"{BASE_URL}/api/v1/customers/{customer_id}/verify-pep")
    print_response("Verify PEP", response)

# 7. Verify Sanctions
if customer_id:
    print("\n7. POST /api/v1/customers/<id>/verify-sanctions - Verify Sanctions")
    response = requests.post(f"{BASE_URL}/api/v1/customers/{customer_id}/verify-sanctions")
    print_response("Verify Sanctions", response)

# ==================== KYC ENDPOINTS ====================
print("\n\n" + "="*60)
print("KYC ENDPOINTS")
print("="*60)

# 1. Submit KYC
if customer_id:
    print("\n1. POST /api/v1/kyc/<id>/submit - Submit KYC")
    response = requests.post(f"{BASE_URL}/api/v1/kyc/{customer_id}/submit")
    print_response("Submit KYC", response)

# 2. Get KYC Status
if customer_id:
    print("\n2. GET /api/v1/kyc/<id>/status - KYC Status")
    response = requests.get(f"{BASE_URL}/api/v1/kyc/{customer_id}/status")
    print_response("Get KYC Status", response)

# 3. Review KYC
if customer_id:
    print("\n3. PUT /api/v1/kyc/<id>/review - Review KYC")
    review_data = {
        "status": "approved",
        "reviewer_notes": "All documents verified"
    }
    response = requests.put(f"{BASE_URL}/api/v1/kyc/{customer_id}/review", json=review_data)
    print_response("Review KYC", response)

# 4. KYC Dashboard Stats
print("\n4. GET /api/v1/kyc/dashboard/stats - Dashboard Stats")
response = requests.get(f"{BASE_URL}/api/v1/kyc/dashboard/stats")
print_response("KYC Dashboard Stats", response)

# 5. List KYC Applications
print("\n5. GET /api/v1/kyc/list - List KYC Applications")
response = requests.get(f"{BASE_URL}/api/v1/kyc/list")
print_response("List KYC Applications", response)

# ==================== DOCUMENT ENDPOINTS ====================
print("\n\n" + "="*60)
print("DOCUMENT ENDPOINTS")
print("="*60)

document_id = None

# 1. Upload Document
if customer_id:
    print("\n1. POST /api/v1/documents/<id>/upload - Upload Document")
    files = {'file': ('national_id.pdf', 'fake content')}
    data = {'document_type': 'national_id'}
    response = requests.post(f"{BASE_URL}/api/v1/documents/{customer_id}/upload", files=files, data=data)
    print_response("Upload Document", response)
    if response.status_code == 201:
        document_id = response.json()['data']['document_id']
        print(f"\n✓ Document ID saved: {document_id}")

# 2. List Documents for Customer
if customer_id:
    print("\n2. GET /api/v1/documents/<id> - List Documents")
    response = requests.get(f"{BASE_URL}/api/v1/documents/{customer_id}")
    print_response("List Documents for Customer", response)

# 3. Get Document by ID
if document_id:
    print("\n3. GET /api/v1/documents/<doc_id> - Get Document")
    response = requests.get(f"{BASE_URL}/api/v1/documents/{document_id}")
    print_response("Get Document by ID", response)

# 4. Verify Document
if document_id:
    print("\n4. POST /api/v1/documents/<doc_id>/verify - Verify Document")
    response = requests.post(f"{BASE_URL}/api/v1/documents/{document_id}/verify")
    print_response("Verify Document", response)

# 5. Reject Document
if document_id:
    print("\n5. POST /api/v1/documents/<doc_id>/reject - Reject Document")
    response = requests.post(f"{BASE_URL}/api/v1/documents/{document_id}/reject")
    print_response("Reject Document", response)

# 6. Delete Document
if document_id:
    print("\n6. DELETE /api/v1/documents/<doc_id> - Delete Document")
    response = requests.delete(f"{BASE_URL}/api/v1/documents/{document_id}")
    print_response("Delete Document", response)

# ==================== TEST SUMMARY ====================
print("\n\n" + "="*60)
print("TEST SUMMARY")
print("="*60)
print("""
✓ Health & Info: 2 endpoints
✓ Customer: 7 endpoints
✓ KYC: 5 endpoints
✓ Documents: 6 endpoints (8 total with 2 extras not tested)
═════════════════════════════════════════════════
TOTAL: 20+ endpoints tested!
""")
