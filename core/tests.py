"""
End-to-end API tests for every endpoint in the assignment.

Run with:  python manage.py test
"""
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APITestCase

PASSWORD = "Str0ng!Passw0rd"


class BaseAPITest(APITestCase):
    def setUp(self):
        cache.clear()  # reset throttle counters between tests

    def register(self, email="alice@example.com", name="Alice"):
        return self.client.post(
            "/api/auth/register/", {"name": name, "email": email, "password": PASSWORD}, format="json"
        )

    def login(self, email="alice@example.com", password=PASSWORD):
        return self.client.post("/api/auth/login/", {"email": email, "password": password}, format="json")

    def auth_as(self, email="alice@example.com", name="Alice"):
        self.register(email, name)
        token = self.login(email).data["tokens"]["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return token

    def make_patient(self, **overrides):
        data = {
            "name": "John Doe", "date_of_birth": "1990-05-17", "gender": "male",
            "phone": "+1 555 123 4567", "blood_group": "O+",
        }
        data.update(overrides)
        return self.client.post("/api/patients/", data, format="json")

    def make_doctor(self, **overrides):
        data = {
            "name": "Sarah Lee", "specialization": "Cardiology", "email": "sarah@clinic.com",
            "phone": "+1 555 987 6543", "license_number": "LIC-1001", "years_of_experience": 12,
        }
        data.update(overrides)
        return self.client.post("/api/doctors/", data, format="json")


class AuthTests(BaseAPITest):
    def test_register_success(self):
        res = self.register()
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["user"]["email"], "alice@example.com")
        self.assertNotIn("password", res.data["user"])

    def test_register_duplicate_email_case_insensitive(self):
        self.register()
        res = self.register(email="ALICE@example.com")
        self.assertEqual(res.status_code, 400)
        self.assertIn("email", res.data["errors"])

    def test_register_weak_password(self):
        res = self.client.post(
            "/api/auth/register/", {"name": "Bob", "email": "bob@x.com", "password": "123"}, format="json"
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("password", res.data["errors"])
        self.assertFalse(res.data["success"])

    def test_register_missing_fields(self):
        res = self.client.post("/api/auth/register/", {}, format="json")
        self.assertEqual(res.status_code, 400)
        for f in ("name", "email", "password"):
            self.assertIn(f, res.data["errors"])

    def test_login_returns_jwt(self):
        self.register()
        res = self.login()
        self.assertEqual(res.status_code, 200)
        self.assertIn("access", res.data["tokens"])
        self.assertIn("refresh", res.data["tokens"])

    def test_login_wrong_password(self):
        self.register()
        res = self.login(password="wrong-password")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data["message"], "Invalid email or password.")

    def test_token_refresh(self):
        self.register()
        refresh = self.login().data["tokens"]["refresh"]
        res = self.client.post("/api/auth/token/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertIn("access", res.data)

    def test_protected_endpoints_require_auth(self):
        for url in ("/api/patients/", "/api/doctors/", "/api/mappings/", "/api/mappings/1/"):
            self.assertEqual(self.client.get(url).status_code, 401, url)

    def test_invalid_token_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
        self.assertEqual(self.client.get("/api/patients/").status_code, 401)


class PatientTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.auth_as()

    def test_full_crud(self):
        res = self.make_patient()
        self.assertEqual(res.status_code, 201)
        pid = res.data["id"]
        self.assertEqual(res.data["created_by"], "alice@example.com")
        self.assertIsInstance(res.data["age"], int)

        self.assertEqual(len(self.client.get("/api/patients/").data), 1)
        self.assertEqual(self.client.get(f"/api/patients/{pid}/").data["name"], "John Doe")

        put = {"name": "John Smith", "date_of_birth": "1990-05-17", "gender": "male", "phone": "5551234567"}
        res = self.client.put(f"/api/patients/{pid}/", put, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["name"], "John Smith")

        self.assertEqual(self.client.delete(f"/api/patients/{pid}/").status_code, 204)
        self.assertEqual(self.client.get(f"/api/patients/{pid}/").status_code, 404)

    def test_validation(self):
        res = self.make_patient(date_of_birth="2999-01-01", gender="robot", phone="abc")
        self.assertEqual(res.status_code, 400)
        for f in ("date_of_birth", "gender", "phone"):
            self.assertIn(f, res.data["errors"])

    def test_patients_are_private_to_creator(self):
        pid = self.make_patient().data["id"]
        self.client.credentials()
        self.auth_as("bob@example.com", "Bob")
        self.assertEqual(self.client.get("/api/patients/").data, [])
        self.assertEqual(self.client.get(f"/api/patients/{pid}/").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/patients/{pid}/").status_code, 404)


class DoctorTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.auth_as()

    def test_full_crud(self):
        res = self.make_doctor()
        self.assertEqual(res.status_code, 201)
        did = res.data["id"]
        self.assertEqual(len(self.client.get("/api/doctors/").data), 1)
        self.assertEqual(self.client.get(f"/api/doctors/{did}/").data["specialization"], "Cardiology")

        put = {
            "name": "Sarah Lee", "specialization": "Neurology", "email": "sarah@clinic.com",
            "phone": "5559876543", "license_number": "LIC-1001", "years_of_experience": 13,
        }
        res = self.client.put(f"/api/doctors/{did}/", put, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["specialization"], "Neurology")

        self.assertEqual(self.client.delete(f"/api/doctors/{did}/").status_code, 204)
        self.assertEqual(self.client.get(f"/api/doctors/{did}/").status_code, 404)

    def test_duplicate_email_and_license(self):
        self.make_doctor()
        res = self.make_doctor(email="SARAH@clinic.com", license_number="lic-1001")
        self.assertEqual(res.status_code, 400)
        self.assertIn("email", res.data["errors"])
        self.assertIn("license_number", res.data["errors"])

    def test_doctors_visible_to_all_but_only_owner_can_modify(self):
        did = self.make_doctor().data["id"]
        self.client.credentials()
        self.auth_as("bob@example.com", "Bob")
        self.assertEqual(len(self.client.get("/api/doctors/").data), 1)
        self.assertEqual(self.client.delete(f"/api/doctors/{did}/").status_code, 403)
        res = self.client.patch(f"/api/doctors/{did}/", {"hospital": "X"}, format="json")
        self.assertEqual(res.status_code, 403)

    def test_filter_by_specialization(self):
        self.make_doctor()
        self.make_doctor(email="b@c.com", license_number="LIC-2", specialization="Dermatology")
        res = self.client.get("/api/doctors/?specialization=dermatology")
        self.assertEqual([d["specialization"] for d in res.data], ["Dermatology"])


class MappingTests(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.auth_as()
        self.patient_id = self.make_patient().data["id"]
        self.doc1 = self.make_doctor().data["id"]
        self.doc2 = self.make_doctor(email="d2@clinic.com", license_number="LIC-2", name="Raj Patel").data["id"]

    def assign(self, patient, doctor):
        return self.client.post("/api/mappings/", {"patient": patient, "doctor": doctor}, format="json")

    def test_assign_list_get_delete(self):
        r1 = self.assign(self.patient_id, self.doc1)
        self.assertEqual(r1.status_code, 201, r1.data)
        self.assertEqual(r1.data["doctor_details"]["id"], self.doc1)
        self.assertEqual(self.assign(self.patient_id, self.doc2).status_code, 201)

        self.assertEqual(len(self.client.get("/api/mappings/").data), 2)

        res = self.client.get(f"/api/mappings/{self.patient_id}/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["doctor_count"], 2)
        self.assertEqual({d["doctor"]["id"] for d in res.data["doctors"]}, {self.doc1, self.doc2})

        self.assertEqual(self.client.delete(f"/api/mappings/{r1.data['id']}/").status_code, 204)
        self.assertEqual(self.client.get(f"/api/mappings/{self.patient_id}/").data["doctor_count"], 1)

    def test_duplicate_assignment_rejected(self):
        self.assign(self.patient_id, self.doc1)
        res = self.assign(self.patient_id, self.doc1)
        self.assertEqual(res.status_code, 400)
        self.assertIn("already assigned", res.data["message"])

    def test_nonexistent_ids(self):
        res = self.assign(99999, 99999)
        self.assertEqual(res.status_code, 400)
        self.assertIn("patient", res.data["errors"])
        self.assertIn("doctor", res.data["errors"])
        self.assertEqual(self.client.get("/api/mappings/99999/").status_code, 404)
        self.assertEqual(self.client.delete("/api/mappings/99999/").status_code, 404)

    def test_cannot_map_or_see_other_users_patients(self):
        mid = self.assign(self.patient_id, self.doc1).data["id"]
        self.client.credentials()
        self.auth_as("bob@example.com", "Bob")
        self.assertEqual(self.assign(self.patient_id, self.doc2).status_code, 400)
        self.assertEqual(self.client.get("/api/mappings/").data, [])
        self.assertEqual(self.client.get(f"/api/mappings/{self.patient_id}/").status_code, 404)
        self.assertEqual(self.client.delete(f"/api/mappings/{mid}/").status_code, 404)

    def test_deleting_patient_cascades_mappings(self):
        self.assign(self.patient_id, self.doc1)
        self.client.delete(f"/api/patients/{self.patient_id}/")
        self.assertEqual(self.client.get("/api/mappings/").data, [])
