import requests
import sys
import json
from datetime import datetime

class SPKVikorAPITester:
    def __init__(self, base_url="https://best-employee-app.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.admin_token = None
        self.manajer_token = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, details=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name}")
        else:
            print(f"❌ {name} - {details}")
        
        self.test_results.append({
            "test": name,
            "success": success,
            "details": details
        })

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        test_headers = {'Content-Type': 'application/json'}
        if headers:
            test_headers.update(headers)

        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=test_headers)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=test_headers)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=test_headers)
            elif method == 'DELETE':
                response = requests.delete(url, headers=test_headers)

            success = response.status_code == expected_status
            details = f"Status: {response.status_code}"
            
            if not success:
                details += f" (Expected {expected_status})"
                try:
                    error_data = response.json()
                    details += f" - {error_data.get('detail', 'No error details')}"
                except:
                    details += f" - Response: {response.text[:200]}"

            self.log_test(name, success, details)
            
            if success:
                try:
                    return response.json()
                except:
                    return {"status": "success"}
            return None

        except Exception as e:
            self.log_test(name, False, f"Exception: {str(e)}")
            return None

    def test_auth_flow(self):
        """Test authentication flow"""
        print("\n=== TESTING AUTHENTICATION ===")
        
        # Test admin registration
        admin_data = {
            "username": f"admin_test_{datetime.now().strftime('%H%M%S')}",
            "password": "AdminPass123!",
            "nama_lengkap": "Admin Test User",
            "role": "admin"
        }
        
        result = self.run_test(
            "Admin Registration",
            "POST",
            "auth/register",
            200,
            data=admin_data
        )
        
        if result:
            # Test admin login
            login_result = self.run_test(
                "Admin Login",
                "POST",
                "auth/login",
                200,
                data={"username": admin_data["username"], "password": admin_data["password"]}
            )
            
            if login_result and 'access_token' in login_result:
                self.admin_token = login_result['access_token']
                
                # Test get current user
                self.run_test(
                    "Get Current User (Admin)",
                    "GET",
                    "auth/me",
                    200,
                    headers={"Authorization": f"Bearer {self.admin_token}"}
                )
        
        # Test manajer registration
        manajer_data = {
            "username": f"manajer_test_{datetime.now().strftime('%H%M%S')}",
            "password": "ManajerPass123!",
            "nama_lengkap": "Manajer Test User",
            "role": "manajer"
        }
        
        result = self.run_test(
            "Manajer Registration",
            "POST",
            "auth/register",
            200,
            data=manajer_data
        )
        
        if result:
            # Test manajer login
            login_result = self.run_test(
                "Manajer Login",
                "POST",
                "auth/login",
                200,
                data={"username": manajer_data["username"], "password": manajer_data["password"]}
            )
            
            if login_result and 'access_token' in login_result:
                self.manajer_token = login_result['access_token']

    def test_karyawan_crud(self):
        """Test employee CRUD operations"""
        print("\n=== TESTING KARYAWAN CRUD ===")
        
        if not self.admin_token:
            print("❌ Admin token not available, skipping karyawan tests")
            return
        
        headers = {"Authorization": f"Bearer {self.admin_token}"}
        
        # Test create karyawan
        karyawan_data = {
            "nama_karyawan": "John Doe Test",
            "departemen": "IT"
        }
        
        create_result = self.run_test(
            "Create Karyawan",
            "POST",
            "karyawan",
            200,
            data=karyawan_data,
            headers=headers
        )
        
        karyawan_id = None
        if create_result and 'id' in create_result:
            karyawan_id = create_result['id']
            
            # Test get all karyawan
            self.run_test(
                "Get All Karyawan",
                "GET",
                "karyawan",
                200,
                headers=headers
            )
            
            # Test update karyawan
            update_data = {
                "nama_karyawan": "John Doe Updated",
                "departemen": "HR"
            }
            
            self.run_test(
                "Update Karyawan",
                "PUT",
                f"karyawan/{karyawan_id}",
                200,
                data=update_data,
                headers=headers
            )
            
            # Test delete karyawan
            self.run_test(
                "Delete Karyawan",
                "DELETE",
                f"karyawan/{karyawan_id}",
                200,
                headers=headers
            )

    def test_kriteria_and_bobot(self):
        """Test criteria and weight management"""
        print("\n=== TESTING KRITERIA & BOBOT ===")
        
        if not self.manajer_token:
            print("❌ Manajer token not available, skipping kriteria tests")
            return
        
        headers = {"Authorization": f"Bearer {self.manajer_token}"}
        
        # Initialize data first
        self.run_test(
            "Initialize Default Data",
            "POST",
            "init-data",
            200
        )
        
        # Test get kriteria
        kriteria_result = self.run_test(
            "Get Kriteria",
            "GET",
            "kriteria",
            200,
            headers=headers
        )
        
        if kriteria_result:
            # Test update bobot
            bobot_data = {
                "kriteria": [
                    {"kode": "C1", "bobot": 30.0},
                    {"kode": "C2", "bobot": 25.0},
                    {"kode": "C3", "bobot": 25.0},
                    {"kode": "C4", "bobot": 20.0}
                ]
            }
            
            self.run_test(
                "Update Bobot Kriteria",
                "PUT",
                "kriteria/bobot",
                200,
                data=bobot_data,
                headers=headers
            )
            
            # Test invalid bobot (not 100%)
            invalid_bobot = {
                "kriteria": [
                    {"kode": "C1", "bobot": 30.0},
                    {"kode": "C2", "bobot": 25.0},
                    {"kode": "C3", "bobot": 25.0},
                    {"kode": "C4", "bobot": 15.0}  # Total = 95%
                ]
            }
            
            self.run_test(
                "Invalid Bobot (Not 100%)",
                "PUT",
                "kriteria/bobot",
                400,
                data=invalid_bobot,
                headers=headers
            )

    def test_penilaian_flow(self):
        """Test evaluation flow"""
        print("\n=== TESTING PENILAIAN FLOW ===")
        
        if not self.admin_token:
            print("❌ Admin token not available, skipping penilaian tests")
            return
        
        headers = {"Authorization": f"Bearer {self.admin_token}"}
        
        # First create a test karyawan
        karyawan_data = {
            "nama_karyawan": "Test Employee for Penilaian",
            "departemen": "Testing"
        }
        
        karyawan_result = self.run_test(
            "Create Test Karyawan for Penilaian",
            "POST",
            "karyawan",
            200,
            data=karyawan_data,
            headers=headers
        )
        
        if karyawan_result and 'id' in karyawan_result:
            karyawan_id = karyawan_result['id']
            
            # Test create penilaian
            penilaian_data = {
                "periode": "2024-12",
                "karyawan_id": karyawan_id,
                "C1_value": 2.0,
                "C2_value": 4.0,
                "C3_value": 3.5,
                "C4_value": 4.5
            }
            
            penilaian_result = self.run_test(
                "Create Penilaian",
                "POST",
                "penilaian",
                200,
                data=penilaian_data,
                headers=headers
            )
            
            if penilaian_result:
                # Test get penilaian
                self.run_test(
                    "Get All Penilaian",
                    "GET",
                    "penilaian",
                    200,
                    headers=headers
                )
                
                # Test get penilaian by periode
                self.run_test(
                    "Get Penilaian by Periode",
                    "GET",
                    "penilaian?periode=2024-12",
                    200,
                    headers=headers
                )
                
                # Test duplicate penilaian (should fail)
                self.run_test(
                    "Duplicate Penilaian (Should Fail)",
                    "POST",
                    "penilaian",
                    400,
                    data=penilaian_data,
                    headers=headers
                )

    def test_vikor_calculation(self):
        """Test VIKOR calculation and PDF generation"""
        print("\n=== TESTING VIKOR CALCULATION ===")
        
        if not self.manajer_token:
            print("❌ Manajer token not available, skipping VIKOR tests")
            return
        
        headers = {"Authorization": f"Bearer {self.manajer_token}"}
        
        # Test VIKOR calculation
        vikor_data = {"periode": "2024-12"}
        
        self.run_test(
            "Calculate VIKOR",
            "POST",
            "vikor/calculate",
            200,
            data=vikor_data,
            headers=headers
        )
        
        # Test get hasil VIKOR
        self.run_test(
            "Get VIKOR Results",
            "GET",
            "vikor/hasil?periode=2024-12",
            200,
            headers=headers
        )
        
        # Test PDF download
        print(f"\n🔍 Testing PDF Download...")
        try:
            url = f"{self.api_url}/vikor/download-pdf?periode=2024-12"
            response = requests.get(url, headers=headers)
            
            success = response.status_code == 200 and response.headers.get('content-type') == 'application/pdf'
            details = f"Status: {response.status_code}, Content-Type: {response.headers.get('content-type', 'unknown')}"
            
            self.log_test("Download PDF Report", success, details)
            
        except Exception as e:
            self.log_test("Download PDF Report", False, f"Exception: {str(e)}")

    def test_role_based_access(self):
        """Test role-based access control"""
        print("\n=== TESTING ROLE-BASED ACCESS CONTROL ===")
        
        if not self.admin_token or not self.manajer_token:
            print("❌ Tokens not available, skipping RBAC tests")
            return
        
        admin_headers = {"Authorization": f"Bearer {self.admin_token}"}
        manajer_headers = {"Authorization": f"Bearer {self.manajer_token}"}
        
        # Test admin trying to access manajer-only endpoints
        self.run_test(
            "Admin Access to Bobot Update (Should Fail)",
            "PUT",
            "kriteria/bobot",
            403,
            data={"kriteria": [{"kode": "C1", "bobot": 25.0}]},
            headers=admin_headers
        )
        
        # Test manajer trying to access admin-only endpoints
        self.run_test(
            "Manajer Access to Create Karyawan (Should Fail)",
            "POST",
            "karyawan",
            403,
            data={"nama_karyawan": "Test", "departemen": "Test"},
            headers=manajer_headers
        )

    def run_all_tests(self):
        """Run all tests"""
        print("🚀 Starting SPK VIKOR API Testing...")
        print(f"Backend URL: {self.base_url}")
        
        # Run test suites
        self.test_auth_flow()
        self.test_karyawan_crud()
        self.test_kriteria_and_bobot()
        self.test_penilaian_flow()
        self.test_vikor_calculation()
        self.test_role_based_access()
        
        # Print summary
        print(f"\n📊 TEST SUMMARY")
        print(f"Tests Run: {self.tests_run}")
        print(f"Tests Passed: {self.tests_passed}")
        print(f"Tests Failed: {self.tests_run - self.tests_passed}")
        print(f"Success Rate: {(self.tests_passed/self.tests_run*100):.1f}%")
        
        return self.tests_passed == self.tests_run

def main():
    tester = SPKVikorAPITester()
    success = tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())