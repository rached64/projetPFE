#!/usr/bin/env python3
"""
Backend API Testing for Security Dashboard
Tests authentication, dashboard endpoints, and mock data validation
"""

import requests
import json
import sys
from datetime import datetime
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv('/app/frontend/.env')

# Get backend URL from frontend environment
BACKEND_URL = os.getenv('REACT_APP_BACKEND_URL', 'https://safeguardpro-6.preview.emergentagent.com')
API_BASE = f"{BACKEND_URL}/api"

# Demo credentials as specified in the review request
DEMO_USERNAME = "admin"
DEMO_PASSWORD = "securedemo123"

class SecurityDashboardTester:
    def __init__(self):
        self.session = requests.Session()
        self.auth_token = None
        self.test_results = []
        
    def log_test(self, test_name, success, message, details=None):
        """Log test results"""
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {message}")
        if details:
            print(f"   Details: {details}")
        
        self.test_results.append({
            'test': test_name,
            'success': success,
            'message': message,
            'details': details
        })
    
    def test_user_registration(self):
        """Test user registration endpoint"""
        try:
            # First try to register the demo user
            register_data = {
                "username": DEMO_USERNAME,
                "email": "admin@securitydashboard.com",
                "password": DEMO_PASSWORD
            }
            
            response = self.session.post(f"{API_BASE}/auth/register", json=register_data)
            
            if response.status_code == 200:
                self.log_test("User Registration", True, "Demo user registered successfully")
                return True
            elif response.status_code == 400 and "already registered" in response.text:
                self.log_test("User Registration", True, "Demo user already exists (expected)")
                return True
            else:
                self.log_test("User Registration", False, f"Registration failed with status {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("User Registration", False, f"Registration request failed: {str(e)}")
            return False
    
    def test_user_login(self):
        """Test user login with demo credentials"""
        try:
            login_data = {
                "username": DEMO_USERNAME,
                "password": DEMO_PASSWORD
            }
            
            response = self.session.post(f"{API_BASE}/auth/login", json=login_data)
            
            if response.status_code == 200:
                data = response.json()
                if 'access_token' in data and 'token_type' in data:
                    self.auth_token = data['access_token']
                    self.log_test("User Login", True, "Login successful, JWT token received")
                    return True
                else:
                    self.log_test("User Login", False, "Login response missing token fields", data)
                    return False
            else:
                self.log_test("User Login", False, f"Login failed with status {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("User Login", False, f"Login request failed: {str(e)}")
            return False
    
    def test_jwt_token_validation(self):
        """Test JWT token validation on protected endpoint"""
        if not self.auth_token:
            self.log_test("JWT Token Validation", False, "No auth token available for testing")
            return False
            
        try:
            headers = {"Authorization": f"Bearer {self.auth_token}"}
            response = self.session.get(f"{API_BASE}/auth/me", headers=headers)
            
            if response.status_code == 200:
                user_data = response.json()
                if user_data.get('username') == DEMO_USERNAME:
                    self.log_test("JWT Token Validation", True, "Token validation successful, user data retrieved")
                    return True
                else:
                    self.log_test("JWT Token Validation", False, "Token valid but wrong user data", user_data)
                    return False
            else:
                self.log_test("JWT Token Validation", False, f"Token validation failed with status {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("JWT Token Validation", False, f"Token validation request failed: {str(e)}")
            return False
    
    def test_protected_endpoint_without_token(self):
        """Test that protected endpoints reject requests without tokens"""
        try:
            response = self.session.get(f"{API_BASE}/dashboard")
            
            if response.status_code == 401 or response.status_code == 403:
                self.log_test("Protected Endpoint Security", True, "Correctly rejected request without authentication")
                return True
            else:
                self.log_test("Protected Endpoint Security", False, f"Should have rejected unauthenticated request, got status {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Protected Endpoint Security", False, f"Request failed: {str(e)}")
            return False
    
    def test_dashboard_endpoint(self):
        """Test GET /api/dashboard endpoint"""
        if not self.auth_token:
            self.log_test("Dashboard Endpoint", False, "No auth token available")
            return False
            
        try:
            headers = {"Authorization": f"Bearer {self.auth_token}"}
            response = self.session.get(f"{API_BASE}/dashboard", headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                required_fields = ['security_score', 'active_incidents', 'system_status', 'top_threats']
                
                missing_fields = [field for field in required_fields if field not in data]
                if missing_fields:
                    self.log_test("Dashboard Endpoint", False, f"Missing required fields: {missing_fields}")
                    return False
                
                # Validate security score
                security_score = data.get('security_score', {})
                if security_score.get('score') != 78 or security_score.get('status') != 'warning':
                    self.log_test("Dashboard Endpoint", False, f"Incorrect security score data: {security_score}")
                    return False
                
                # Validate incidents count
                incidents = data.get('active_incidents', [])
                if len(incidents) != 5:
                    self.log_test("Dashboard Endpoint", False, f"Expected 5 incidents, got {len(incidents)}")
                    return False
                
                # Validate system status count
                system_status = data.get('system_status', [])
                if len(system_status) != 4:
                    self.log_test("Dashboard Endpoint", False, f"Expected 4 system status items, got {len(system_status)}")
                    return False
                
                self.log_test("Dashboard Endpoint", True, "Dashboard data retrieved successfully with correct structure")
                return True
            else:
                self.log_test("Dashboard Endpoint", False, f"Request failed with status {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Dashboard Endpoint", False, f"Request failed: {str(e)}")
            return False
    
    def test_security_score_endpoint(self):
        """Test GET /api/security-score endpoint"""
        if not self.auth_token:
            self.log_test("Security Score Endpoint", False, "No auth token available")
            return False
            
        try:
            headers = {"Authorization": f"Bearer {self.auth_token}"}
            response = self.session.get(f"{API_BASE}/security-score", headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                
                if data.get('score') == 78 and data.get('status') == 'warning':
                    self.log_test("Security Score Endpoint", True, "Security score endpoint returned correct mock data (78/100, warning)")
                    return True
                else:
                    self.log_test("Security Score Endpoint", False, f"Incorrect security score data: {data}")
                    return False
            else:
                self.log_test("Security Score Endpoint", False, f"Request failed with status {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Security Score Endpoint", False, f"Request failed: {str(e)}")
            return False
    
    def test_incidents_endpoint(self):
        """Test GET /api/incidents endpoint"""
        if not self.auth_token:
            self.log_test("Incidents Endpoint", False, "No auth token available")
            return False
            
        try:
            headers = {"Authorization": f"Bearer {self.auth_token}"}
            response = self.session.get(f"{API_BASE}/incidents", headers=headers)
            
            if response.status_code == 200:
                incidents = response.json()
                
                if len(incidents) != 5:
                    self.log_test("Incidents Endpoint", False, f"Expected 5 incidents, got {len(incidents)}")
                    return False
                
                # Check for expected severity levels
                severities = [incident.get('severity') for incident in incidents]
                expected_severities = ['critical', 'high', 'medium', 'low', 'high']
                
                # Validate critical ransomware alert exists
                critical_incidents = [i for i in incidents if i.get('severity') == 'critical']
                if not any('ransomware' in i.get('title', '').lower() for i in critical_incidents):
                    self.log_test("Incidents Endpoint", False, "Missing expected critical ransomware alert")
                    return False
                
                # Validate high severity login attempts
                high_incidents = [i for i in incidents if i.get('severity') == 'high']
                if not any('login' in i.get('title', '').lower() for i in high_incidents):
                    self.log_test("Incidents Endpoint", False, "Missing expected high severity login attempts incident")
                    return False
                
                self.log_test("Incidents Endpoint", True, "Incidents endpoint returned correct mock data with expected severity levels")
                return True
            else:
                self.log_test("Incidents Endpoint", False, f"Request failed with status {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Incidents Endpoint", False, f"Request failed: {str(e)}")
            return False
    
    def test_system_status_endpoint(self):
        """Test GET /api/system-status endpoint"""
        if not self.auth_token:
            self.log_test("System Status Endpoint", False, "No auth token available")
            return False
            
        try:
            headers = {"Authorization": f"Bearer {self.auth_token}"}
            response = self.session.get(f"{API_BASE}/system-status", headers=headers)
            
            if response.status_code == 200:
                status_items = response.json()
                
                if len(status_items) != 4:
                    self.log_test("System Status Endpoint", False, f"Expected 4 system status items, got {len(status_items)}")
                    return False
                
                # Check for expected status types
                statuses = [item.get('status') for item in status_items]
                if 'healthy' not in statuses or 'warning' not in statuses or 'critical' not in statuses:
                    self.log_test("System Status Endpoint", False, f"Missing expected status types: {statuses}")
                    return False
                
                # Validate expected system names
                system_names = [item.get('name') for item in status_items]
                expected_systems = ['Endpoint Protection', 'Firewall Monitoring', 'Threat Intelligence', 'Backup Status']
                
                for expected_system in expected_systems:
                    if expected_system not in system_names:
                        self.log_test("System Status Endpoint", False, f"Missing expected system: {expected_system}")
                        return False
                
                self.log_test("System Status Endpoint", True, "System status endpoint returned correct mock data with mixed health states")
                return True
            else:
                self.log_test("System Status Endpoint", False, f"Request failed with status {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("System Status Endpoint", False, f"Request failed: {str(e)}")
            return False
    
    def test_help_request_endpoint(self):
        """Test POST /api/help-request endpoint"""
        if not self.auth_token:
            self.log_test("Help Request Endpoint", False, "No auth token available")
            return False
            
        try:
            headers = {"Authorization": f"Bearer {self.auth_token}"}
            help_data = {
                "incident_id": "test-incident-123",
                "message": "Need immediate assistance with critical security incident"
            }
            
            response = self.session.post(f"{API_BASE}/help-request", json=help_data, headers=headers)
            
            if response.status_code == 200:
                data = response.json()
                required_fields = ['message', 'ticket_id', 'status', 'estimated_response']
                
                missing_fields = [field for field in required_fields if field not in data]
                if missing_fields:
                    self.log_test("Help Request Endpoint", False, f"Missing required fields: {missing_fields}")
                    return False
                
                if data.get('status') != 'pending':
                    self.log_test("Help Request Endpoint", False, f"Expected status 'pending', got '{data.get('status')}'")
                    return False
                
                self.log_test("Help Request Endpoint", True, "Help request endpoint created SOC ticket successfully")
                return True
            else:
                self.log_test("Help Request Endpoint", False, f"Request failed with status {response.status_code}", response.text)
                return False
                
        except Exception as e:
            self.log_test("Help Request Endpoint", False, f"Request failed: {str(e)}")
            return False
    
    def run_all_tests(self):
        """Run all backend API tests"""
        print(f"🚀 Starting Security Dashboard Backend API Tests")
        print(f"📡 Backend URL: {API_BASE}")
        print(f"👤 Demo Credentials: {DEMO_USERNAME}/{DEMO_PASSWORD}")
        print("=" * 60)
        
        # Authentication tests
        print("\n🔐 AUTHENTICATION TESTS")
        self.test_user_registration()
        login_success = self.test_user_login()
        
        if login_success:
            self.test_jwt_token_validation()
        
        self.test_protected_endpoint_without_token()
        
        # Dashboard API tests
        if login_success:
            print("\n📊 DASHBOARD API TESTS")
            self.test_dashboard_endpoint()
            self.test_security_score_endpoint()
            self.test_incidents_endpoint()
            self.test_system_status_endpoint()
            self.test_help_request_endpoint()
        else:
            print("\n❌ Skipping dashboard tests - authentication failed")
        
        # Summary
        print("\n" + "=" * 60)
        print("📋 TEST SUMMARY")
        print("=" * 60)
        
        passed = sum(1 for result in self.test_results if result['success'])
        total = len(self.test_results)
        
        print(f"✅ Passed: {passed}/{total}")
        print(f"❌ Failed: {total - passed}/{total}")
        
        if total - passed > 0:
            print("\n🔍 FAILED TESTS:")
            for result in self.test_results:
                if not result['success']:
                    print(f"   • {result['test']}: {result['message']}")
        
        return passed == total

if __name__ == "__main__":
    tester = SecurityDashboardTester()
    success = tester.run_all_tests()
    sys.exit(0 if success else 1)