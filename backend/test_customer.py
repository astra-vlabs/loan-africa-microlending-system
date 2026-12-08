import requests
import json

url = "http://localhost:5000/api/v1/customers"
data = {
    "first_name": "John",
    "last_name": "Doe",
    "email": "john@example.com",
    "phone_number": "+263777123456"
}

response = requests.post(url, json=data)
print(json.dumps(response.json(), indent=2))