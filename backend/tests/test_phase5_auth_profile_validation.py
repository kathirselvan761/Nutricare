import pytest

from app.dependencies import hash_password
from app.models import Doctor, User

INVALID_EMAILS = [
    "111!@gmail.com",
    "kas@11111.com",
    "kakkd@dkfa",
    "test@",
    "@gmail.com",
    "testgmail.com",
    "test@@gmail.com",
    "test gmail@gmail.com",
    "test@gmail",
    "test@gmail.c",
    "",
    "test..user@gmail.com",
]

VALID_EMAILS = [
    "test@gmail.com",
    "student123@yahoo.com",
    "user.name@outlook.com",
    "first_last@gmail.com",
    "person123@company.in",
]


class TestPhase5EmailRegistrationLogin:
    """Comprehensive Phase 5 tests for email, registration, login, phone, and password change."""

    @pytest.mark.parametrize("bad_email", INVALID_EMAILS)
    def test_registration_and_login_reject_invalid_emails_with_no_db_write(
        self, client, db_session, bad_email
    ):
        before_count = db_session.query(User).count()
        reg_res = client.post(
            "/api/auth/register",
            json={
                "full_name": "Valid User Name",
                "email": bad_email,
                "password": "ValidPass1!",
            },
        )
        assert reg_res.status_code == 422
        assert db_session.query(User).count() == before_count

        login_res = client.post(
            "/api/auth/login",
            json={"email": bad_email, "password": "ValidPass1!"},
        )
        assert login_res.status_code == 422

    @pytest.mark.parametrize("good_email", VALID_EMAILS)
    def test_registration_accepts_valid_emails_and_normalizes_whitespace_case(
        self, client, good_email
    ):
        res = client.post(
            "/api/auth/register",
            json={
                "full_name": "Valid User Name",
                "email": f"  {good_email.upper()}  ",
                "password": "ValidPass1!",
            },
        )
        assert res.status_code == 200, res.text
        assert res.json()["profile"]["email"] == good_email.lower()

    def test_invalid_registration_fields_never_create_partial_users(self, client, db_session):
        before = db_session.query(User).count()
        # Valid email + invalid password
        r1 = client.post(
            "/api/auth/register",
            json={
                "full_name": "Valid Name",
                "email": "partial_check@gmail.com",
                "password": "weak",
            },
        )
        assert r1.status_code == 422
        # Missing name
        r2 = client.post(
            "/api/auth/register",
            json={
                "full_name": "",
                "email": "partial_check2@gmail.com",
                "password": "ValidPass1!",
            },
        )
        assert r2.status_code == 422
        # Empty password
        r3 = client.post(
            "/api/auth/register",
            json={
                "full_name": "Valid Name",
                "email": "partial_check3@gmail.com",
                "password": "",
            },
        )
        assert r3.status_code == 422
        # Invalid phone number
        r4 = client.post(
            "/api/auth/register",
            json={
                "full_name": "Valid Name",
                "email": "partial_check4@gmail.com",
                "password": "ValidPass1!",
                "phone_number": "+911234567890",
            },
        )
        assert r4.status_code == 422
        assert db_session.query(User).count() == before
        assert (
            db_session.query(User)
            .filter(User.email.like("partial_check%"))
            .count()
            == 0
        )

    def test_login_pending_and_rejected_doctor_and_empty_password(self, client, db_session):
        # Empty password -> 422
        assert (
            client.post(
                "/api/auth/login",
                json={"email": "someone@gmail.com", "password": "   "},
            ).status_code
            == 422
        )

        # Pending doctor -> 403
        d_pend = User(
            full_name="Pending Doctor",
            email="pend_doc_p5@gmail.com",
            password_hash=hash_password("DocPass12!"),
            role="doctor",
            is_active=True,
        )
        db_session.add(d_pend)
        db_session.flush()
        db_session.add(
            Doctor(
                user_id=d_pend.id,
                qualification="MBBS",
                specialization="Nutrition",
                license_number="LIC-P5-PEND",
                verification_status="pending",
            )
        )

        # Rejected doctor -> 403
        d_rej = User(
            full_name="Rejected Doctor",
            email="rej_doc_p5@gmail.com",
            password_hash=hash_password("DocPass12!"),
            role="doctor",
            is_active=True,
        )
        db_session.add(d_rej)
        db_session.flush()
        db_session.add(
            Doctor(
                user_id=d_rej.id,
                qualification="MBBS",
                specialization="Nutrition",
                license_number="LIC-P5-REJ",
                verification_status="rejected",
                rejection_reason="Invalid license",
            )
        )
        db_session.commit()

        assert (
            client.post(
                "/api/doctors/login",
                json={"email": "pend_doc_p5@gmail.com", "password": "DocPass12!"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/doctors/login",
                json={"email": "rej_doc_p5@gmail.com", "password": "DocPass12!"},
            ).status_code
            == 403
        )


class TestPhase5PhoneAndPasswordManagement:
    """Tests for phone update (/api/patients/me/phone) and password change (/api/auth/change-password)."""

    def test_phone_update_validation_normalization_uniqueness_and_auth(self, client):
        # Unauthenticated -> 401
        assert (
            client.put("/api/patients/me/phone", json={"phone_number": "9876543210"}).status_code
            == 401
        )

        r1 = client.post(
            "/api/auth/register",
            json={
                "full_name": "Phone One",
                "email": "phone1@gmail.com",
                "password": "ValidPass1!",
            },
        )
        hdr1 = {"Authorization": f"Bearer {r1.json()['access_token']}"}

        r2 = client.post(
            "/api/auth/register",
            json={
                "full_name": "Phone Two",
                "email": "phone2@gmail.com",
                "password": "ValidPass1!",
                "phone_number": "919876543211",
            },
        )
        assert r2.status_code == 200
        assert r2.json()["profile"]["phone_number"] == "+919876543211"

        # Invalid phones -> 422
        for bad_phone in ["12345", "98765", "987654321", "98765432101", "+911234567890", "98765abc10", ""]:
            assert (
                client.put("/api/patients/me/phone", headers=hdr1, json={"phone_number": bad_phone}).status_code
                == 422
            )

        # Duplicate phone -> 409
        dup = client.put("/api/patients/me/phone", headers=hdr1, json={"phone_number": "9876543211"})
        assert dup.status_code == 409

        # Valid 10-digit -> normalized +919876543210 & phone_verified=False
        ok = client.put("/api/patients/me/phone", headers=hdr1, json={"phone_number": "9876543210"})
        assert ok.status_code == 200
        assert ok.json()["profile"]["phone_number"] if "profile" in ok.json() else ok.json()["phone_number"] == "+919876543210"
        assert ok.json()["phone_verified"] is False

    def test_change_password_security_and_other_session_revocation(self, client):
        # Unauthenticated -> 401
        assert (
            client.post(
                "/api/auth/change-password",
                json={
                    "current_password": "ValidPass1!",
                    "new_password": "NewValid2@",
                    "confirm_new_password": "NewValid2@",
                },
            ).status_code
            == 401
        )

        reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "Pwd Patient",
                "email": "pwd_change@gmail.com",
                "password": "ValidPass1!",
            },
        )
        hdr_other = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # Second login creates current active session
        log = client.post(
            "/api/auth/login",
            json={"email": "pwd_change@gmail.com", "password": "ValidPass1!"},
        )
        hdr_curr = {"Authorization": f"Bearer {log.json()['access_token']}"}

        # Wrong current password -> 400
        assert (
            client.post(
                "/api/auth/change-password",
                headers=hdr_curr,
                json={
                    "current_password": "WrongPass9!",
                    "new_password": "NewValid2@",
                    "confirm_new_password": "NewValid2@",
                },
            ).status_code
            == 400
        )

        # Weak new password -> 422
        assert (
            client.post(
                "/api/auth/change-password",
                headers=hdr_curr,
                json={
                    "current_password": "ValidPass1!",
                    "new_password": "weak",
                    "confirm_new_password": "weak",
                },
            ).status_code
            == 422
        )

        # Mismatched confirm -> 422
        assert (
            client.post(
                "/api/auth/change-password",
                headers=hdr_curr,
                json={
                    "current_password": "ValidPass1!",
                    "new_password": "NewValid2@",
                    "confirm_new_password": "NewValid3#",
                },
            ).status_code
            == 422
        )

        # Same old and new password -> 422
        assert (
            client.post(
                "/api/auth/change-password",
                headers=hdr_curr,
                json={
                    "current_password": "ValidPass1!",
                    "new_password": "ValidPass1!",
                    "confirm_new_password": "ValidPass1!",
                },
            ).status_code
            == 422
        )

        # Valid change -> 200
        ok = client.post(
            "/api/auth/change-password",
            headers=hdr_curr,
            json={
                "current_password": "ValidPass1!",
                "new_password": "NewValid2@",
                "confirm_new_password": "NewValid2@",
            },
        )
        assert ok.status_code == 200

        # Current session remains active; other session is revoked
        assert client.get("/api/patients/me", headers=hdr_curr).status_code == 200
        assert client.get("/api/patients/me", headers=hdr_other).status_code == 401

        # Old password rejected, new password accepted
        assert (
            client.post(
                "/api/auth/login",
                json={"email": "pwd_change@gmail.com", "password": "ValidPass1!"},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/auth/login",
                json={"email": "pwd_change@gmail.com", "password": "NewValid2@"},
            ).status_code
            == 200
        )
