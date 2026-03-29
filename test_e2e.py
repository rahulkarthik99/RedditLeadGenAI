import requests
import re
import time
import subprocess
import os

BASE_URL = "http://127.0.0.1:5000"

def run_tests():
    # Start server
    print("Starting server...")
    server = subprocess.Popen(["python3", "run.py"], cwd=".", stdout=open("test_server.log", "w"), stderr=subprocess.STDOUT)
    time.sleep(3) # Wait for server to boot

    try:
        session = requests.Session()

        # Get signup page to fetch csrf token
        r = session.get(f"{BASE_URL}/auth/signup")
        print(f"Signup page GET: {r.status_code}")

        csrf_token = ""
        match = re.search(r'name="csrf_token" value="([^"]+)"', r.text)
        if match:
            csrf_token = match.group(1)

        # Try Signup
        signup_data = {
            "email": "test2@example.com",
            "username": "testuser2",
            "password": "password123",
            "business_name": "Test SaaS",
            "csrf_token": csrf_token
        }
        r = session.post(f"{BASE_URL}/auth/signup", data=signup_data)
        print(f"Signup POST: {r.status_code}")

        # Get login page to fetch fresh csrf token
        r = session.get(f"{BASE_URL}/auth/login")
        match = re.search(r'name="csrf_token" value="([^"]+)"', r.text)
        if match:
            csrf_token = match.group(1)

        # Try Login
        login_data = {
            "email": "test2@example.com",
            "password": "password123",
            "csrf_token": csrf_token
        }
        r = session.post(f"{BASE_URL}/auth/login", data=login_data)
        print(f"Login POST: {r.status_code}")

        # Check dashboard access
        r = session.get(f"{BASE_URL}/dashboard")
        print(f"Dashboard GET: {r.status_code}")
        if r.status_code == 200:
            print("Logged in successfully.")

        # Check profile
        r = session.get(f"{BASE_URL}/profile")
        print(f"Profile GET: {r.status_code}")

        # Check settings
        r = session.get(f"{BASE_URL}/settings")
        print(f"Settings GET: {r.status_code}")

        # Start a search
        headers = {"X-CSRFToken": csrf_token}
        search_data = {
            "keywords": "saas, marketing",
            "subreddits": ["startups", "SaaS"],
            "depth": 10
        }
        r = session.post(f"{BASE_URL}/api/leads/search", json=search_data, headers=headers)
        print(f"Search API POST: {r.status_code} - {r.text}")

        # Test Export
        r = session.get(f"{BASE_URL}/api/leads/export")
        print(f"Export CSV GET: {r.status_code} - Size: {len(r.content)} bytes")

    finally:
        server.terminate()
        server.wait()

if __name__ == "__main__":
    run_tests()
