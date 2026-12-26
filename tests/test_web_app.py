import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class NamedUserAndInvestigationApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tempdir = tempfile.TemporaryDirectory()
        cls.suffix = uuid4().hex[:8]
        env = os.environ.copy()
        if not env.get("DATABASE_URL"):
            env["DATABASE_URL"] = "sqlite:///" + str(Path(cls.tempdir.name) / "rise-test.db")
        env.setdefault("RISE_JWT_SECRET", "rise-test-secret-material-not-for-deployment-2026")
        env.setdefault("RISE_ALLOWED_HOSTS", "127.0.0.1,localhost,testserver")
        env["RISE_LOGIN_MAX_FAILURES"] = "5"
        cls.database_url = env["DATABASE_URL"]

        migration = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=ROOT, env=env, capture_output=True, text=True, check=False,
        )
        if migration.returncode != 0:
            raise RuntimeError("Database migration failed: " + migration.stderr)

        from sqlalchemy import select
        from rise_api.db import make_engine, make_session_factory
        from rise_api.models import Role, User
        from rise_api.security import hash_password

        cls.engine = make_engine(cls.database_url)
        cls.session_factory = make_session_factory(cls.engine)
        cls.users = {}
        cls.passwords = {}
        password = "RISE-Test-Password#2026"
        role_names = ["administrator", "case_manager", "investigator", "analyst", "viewer"]
        with cls.session_factory() as session:
            roles = {role.slug: role for role in session.scalars(select(Role)).all()}
            for role_slug in role_names:
                username = role_slug + "_" + cls.suffix
                user = User(
                    id=uuid4(),
                    username=username,
                    email=username + "@example.test",
                    full_name=role_slug.replace("_", " ").title() + " Test",
                    password_hash=hash_password(password),
                    is_active=True,
                    must_change_password=False,
                    roles=[roles[role_slug]],
                )
                session.add(user)
                cls.users[role_slug] = user.id
                cls.passwords[role_slug] = password
            session.commit()

        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            cls.port = listener.getsockname()[1]
        env["DATABASE_URL"] = cls.database_url
        cls.jwt_secret = env["RISE_JWT_SECRET"]
        cls.server_env = env
        cls.server = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", "app:app",
                "--host", "127.0.0.1", "--port", str(cls.port),
                "--log-level", "warning", "--limit-concurrency", "24",
            ],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        for _ in range(120):
            if cls.server.poll() is not None:
                raise RuntimeError("RISE API process exited before becoming ready.")
            try:
                with urlopen(cls.base_url + "/healthz", timeout=1) as response:
                    if response.status == 200:
                        break
            except (URLError, TimeoutError, OSError):
                time.sleep(0.1)
        else:
            cls.server.terminate()
            raise RuntimeError("RISE API process did not become ready within 12 seconds.")

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "server", None) is not None and cls.server.poll() is None:
            cls.server.terminate()
            try:
                cls.server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls.server.kill()
                cls.server.wait(timeout=5)
        if getattr(cls, "engine", None) is not None:
            cls.engine.dispose()
        if getattr(cls, "tempdir", None) is not None:
            cls.tempdir.cleanup()

    def tearDown(self):
        # Tests that exercise lockout and role changes restore their fixture accounts,
        # so test order cannot leak authorization state into later scenarios.
        from sqlalchemy import select
        from sqlalchemy.orm import selectinload
        from rise_api.models import Role, User
        with self.session_factory() as session:
            investigator = session.scalar(
                select(User).where(User.username == "investigator_" + self.suffix)
            )
            if investigator is not None:
                investigator.failed_login_attempts = 0
                investigator.locked_until = None
            analyst = session.scalar(
                select(User).options(selectinload(User.roles)).where(
                    User.username == "analyst_" + self.suffix
                )
            )
            if analyst is not None and "analyst" not in {role.slug for role in analyst.roles}:
                analyst.roles = [session.scalar(select(Role).where(Role.slug == "analyst"))]
                analyst.auth_version += 1
            session.commit()

    def request(self, method, path, payload=None, token=None):
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = "Bearer " + token
        request = Request(self.base_url + path, data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=8) as response:
                return response.status, response.headers, response.read()
        except HTTPError as error:
            return error.code, error.headers, error.read()

    def token_for(self, role):
        status, _, body = self.request(
            "POST", "/api/auth/token",
            {
                "username": role + "_" + self.suffix,
                "password": self.passwords[role],
            },
        )
        self.assertEqual(status, 200, body.decode("utf-8"))
        return json.loads(body)["access_token"]

    def create_case(self, token, *, title, classification="internal", assignee=None):
        payload = {
            "title": title,
            "summary": "Synthetic case summary for API integration testing.",
            "category": "integration-test",
            "priority": "high",
            "classification": classification,
            "assigned_to_user_id": str(assignee) if assignee else None,
        }
        return self.request("POST", "/api/cases", payload, token)

    def test_health_readiness_static_console_and_security_headers(self):
        status, headers, body = self.request("GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["status"], "ok")
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertIn("default-src 'self'", headers["Content-Security-Policy"])

        ready_status, _, ready_body = self.request("GET", "/readyz")
        self.assertEqual(ready_status, 200, ready_body.decode("utf-8"))
        self.assertTrue(json.loads(ready_body)["database_connected"])

        ui_status, _, ui_body = self.request("GET", "/")
        self.assertEqual(ui_status, 200)
        self.assertIn(b"Investigation cases", ui_body)
        self.assertIn(b"usernameInput", ui_body)

    def test_named_login_and_authenticated_identity(self):
        status, _, body = self.request("GET", "/api/config")
        self.assertEqual(status, 401)
        self.assertIn(b"bearer access token", body)

        token = self.token_for("investigator")
        status, _, body = self.request("GET", "/api/auth/me", token=token)
        self.assertEqual(status, 200)
        identity = json.loads(body)
        self.assertEqual(identity["username"], "investigator_" + self.suffix)
        self.assertIn("investigator", identity["roles"])
        self.assertIn("cases:read:assigned", identity["permissions"])

        status, _, _ = self.request("GET", "/api/config", token=token)
        self.assertEqual(status, 200)

    def test_role_permissions_protect_simulation_and_user_administration(self):
        viewer = self.token_for("viewer")
        status, _, body = self.request("GET", "/api/scenarios", token=viewer)
        self.assertEqual(status, 403)
        self.assertIn(b"simulations:run", body)

        status, _, _ = self.request("GET", "/api/users", token=viewer)
        self.assertEqual(status, 403)

        analyst = self.token_for("analyst")
        status, _, body = self.request("GET", "/api/scenarios", token=analyst)
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(body)["items"]), 2)

        manager = self.token_for("case_manager")
        status, _, body = self.request("GET", "/api/users", token=manager)
        self.assertEqual(status, 200)
        self.assertGreaterEqual(json.loads(body)["total"], 5)

    def test_case_creation_assignment_classification_and_notes(self):
        admin = self.token_for("administrator")
        investigator_id = self.users["investigator"]
        status, _, body = self.create_case(
            admin, title="Restricted infrastructure inquiry " + self.suffix,
            classification="restricted", assignee=investigator_id,
        )
        self.assertEqual(status, 201, body.decode("utf-8"))
        case = json.loads(body)["case"]
        self.assertTrue(case["case_number"].startswith("RISE-"))
        self.assertEqual(case["version"], 1)

        investigator = self.token_for("investigator")
        status, _, body = self.request("GET", "/api/cases/" + case["id"], token=investigator)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["case"]["classification"], "restricted")

        denied_classification, _, _ = self.request(
            "PATCH", "/api/cases/" + case["id"],
            {"expected_version": 1, "classification": "internal"},
            investigator,
        )
        self.assertEqual(denied_classification, 403)
        denied_archive, _, _ = self.request(
            "PATCH", "/api/cases/" + case["id"],
            {"expected_version": 1, "status": "archived"},
            investigator,
        )
        self.assertEqual(denied_archive, 403)

        analyst = self.token_for("analyst")
        status, _, _ = self.request("GET", "/api/cases/" + case["id"], token=analyst)
        self.assertEqual(status, 404)

        status, _, body = self.request(
            "POST", "/api/cases/" + case["id"] + "/notes",
            {"body": "Initial verification note. No real infrastructure identifiers."},
            investigator,
        )
        self.assertEqual(status, 201, body.decode("utf-8"))
        note = json.loads(body)["note"]
        self.assertEqual(note["author_user_id"], str(self.users["investigator"]))

        status, _, body = self.request(
            "PATCH", "/api/cases/" + case["id"],
            {"expected_version": 1, "status": "in_progress"},
            investigator,
        )
        self.assertEqual(status, 200, body.decode("utf-8"))
        updated = json.loads(body)["case"]
        self.assertEqual(updated["status"], "in_progress")
        self.assertEqual(updated["version"], 2)

        stale_status, _, _ = self.request(
            "PATCH", "/api/cases/" + case["id"],
            {"expected_version": 1, "status": "closed"},
            investigator,
        )
        self.assertEqual(stale_status, 409)

        status, _, body = self.request(
            "GET", "/api/cases/" + case["id"] + "/notes", token=investigator
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["total"], 1)

        audit_status, _, audit_body = self.request("GET", "/api/audit-events?limit=100", token=admin)
        self.assertEqual(audit_status, 200)
        actions = [item["action"] for item in json.loads(audit_body)["items"]]
        self.assertIn("case.created", actions)
        self.assertIn("case.note_added", actions)
        self.assertIn("case.updated", actions)

    def test_internal_case_viewer_scope_and_assignment_boundary(self):
        admin = self.token_for("administrator")
        status, _, body = self.create_case(
            admin, title="Internal viewer case " + self.suffix,
            classification="internal", assignee=self.users["viewer"],
        )
        self.assertEqual(status, 201, body.decode("utf-8"))
        case = json.loads(body)["case"]

        viewer = self.token_for("viewer")
        status, _, body = self.request("GET", "/api/cases/" + case["id"], token=viewer)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["case"]["classification"], "internal")

        denied, _, _ = self.request(
            "POST", "/api/cases/" + case["id"] + "/notes",
            {"body": "Viewer cannot add notes."}, viewer,
        )
        self.assertEqual(denied, 403)

        investigator = self.token_for("investigator")
        status, _, _ = self.request("GET", "/api/cases/" + case["id"], token=investigator)
        self.assertEqual(status, 404)

    def test_user_provisioning_requires_first_login_password_change(self):
        admin = self.token_for("administrator")
        username = "onboard_" + self.suffix
        status, _, body = self.request(
            "POST", "/api/users",
            {
                "username": username,
                "email": username + "@example.test",
                "full_name": "Onboarded Test User",
                "role_slugs": ["viewer"],
            },
            admin,
        )
        self.assertEqual(status, 201, body.decode("utf-8"))
        provision = json.loads(body)
        temporary_password = provision["temporary_password"]
        self.assertGreaterEqual(len(temporary_password), 24)
        self.assertTrue(provision["user"]["must_change_password"])

        login_status, _, login_body = self.request(
            "POST", "/api/auth/token",
            {"username": username, "password": temporary_password},
        )
        self.assertEqual(login_status, 200)
        old_token = json.loads(login_body)["access_token"]

        blocked, _, _ = self.request("GET", "/api/cases", token=old_token)
        self.assertEqual(blocked, 403)

        changed, _, changed_body = self.request(
            "POST", "/api/auth/change-password",
            {"current_password": temporary_password, "new_password": "New-Long-Password#2026"},
            old_token,
        )
        self.assertEqual(changed, 200, changed_body.decode("utf-8"))

        revoked, _, _ = self.request("GET", "/api/auth/me", token=old_token)
        self.assertEqual(revoked, 401)

        new_status, _, new_body = self.request(
            "POST", "/api/auth/token",
            {"username": username, "password": "New-Long-Password#2026"},
        )
        self.assertEqual(new_status, 200, new_body.decode("utf-8"))
        new_token = json.loads(new_body)["access_token"]
        status, _, body = self.request("GET", "/api/auth/me", token=new_token)
        self.assertEqual(status, 200)
        self.assertFalse(json.loads(body)["must_change_password"])

    def test_role_change_and_logout_revoke_existing_tokens(self):
        admin = self.token_for("administrator")
        analyst = self.token_for("analyst")
        target_id = self.users["analyst"]
        status, _, body = self.request(
            "PUT", "/api/users/" + str(target_id) + "/roles",
            {"role_slugs": ["viewer"]}, admin,
        )
        self.assertEqual(status, 200, body.decode("utf-8"))
        revoked, _, _ = self.request("GET", "/api/auth/me", token=analyst)
        self.assertEqual(revoked, 401)

        viewer_password = self.passwords["analyst"]
        status, _, body = self.request(
            "POST", "/api/auth/token",
            {"username": "analyst_" + self.suffix, "password": viewer_password},
        )
        self.assertEqual(status, 200)
        fresh = json.loads(body)["access_token"]
        self.assertNotIn("simulations:run", json.loads(body)["user"]["permissions"])

        status, _, body = self.request("POST", "/api/auth/logout", token=fresh)
        self.assertEqual(status, 200, body.decode("utf-8"))
        revoked, _, _ = self.request("GET", "/api/auth/me", token=fresh)
        self.assertEqual(revoked, 401)

    def test_administrator_password_reset_revokes_sessions_and_requires_change(self):
        admin = self.token_for("administrator")
        analyst = self.token_for("analyst")
        target_id = self.users["analyst"]

        status, _, body = self.request(
            "POST", "/api/users/" + str(target_id) + "/reset-password", token=admin
        )
        self.assertEqual(status, 200, body.decode("utf-8"))
        result = json.loads(body)
        temporary_password = result["temporary_password"]
        self.assertGreaterEqual(len(temporary_password), 24)
        self.assertTrue(result["user"]["must_change_password"])

        revoked, _, _ = self.request("GET", "/api/auth/me", token=analyst)
        self.assertEqual(revoked, 401)

        login_status, _, login_body = self.request(
            "POST", "/api/auth/token",
            {"username": "analyst_" + self.suffix, "password": temporary_password},
        )
        self.assertEqual(login_status, 200, login_body.decode("utf-8"))
        temporary_token = json.loads(login_body)["access_token"]
        blocked, _, _ = self.request("GET", "/api/cases", token=temporary_token)
        self.assertEqual(blocked, 403)

    def test_case_fields_notes_and_patch_nulls_reject_blank_values(self):
        admin = self.token_for("administrator")
        status, _, body = self.create_case(
            admin, title="Input validation case " + self.suffix,
            classification="internal", assignee=self.users["investigator"],
        )
        self.assertEqual(status, 201, body.decode("utf-8"))
        case = json.loads(body)["case"]
        investigator = self.token_for("investigator")

        blank_note, _, _ = self.request(
            "POST", "/api/cases/" + case["id"] + "/notes",
            {"body": "   "}, investigator,
        )
        self.assertEqual(blank_note, 422)

        null_summary, _, _ = self.request(
            "PATCH", "/api/cases/" + case["id"],
            {"expected_version": 1, "summary": None}, investigator,
        )
        self.assertEqual(null_summary, 422)

        blank_title, _, _ = self.request(
            "PATCH", "/api/cases/" + case["id"],
            {"expected_version": 1, "title": "   "}, investigator,
        )
        self.assertEqual(blank_title, 422)

    def test_login_lockout_and_last_administrator_protection(self):
        username = "investigator_" + self.suffix
        for _ in range(5):
            status, _, _ = self.request(
                "POST", "/api/auth/token",
                {"username": username, "password": "incorrect-password"},
            )
            self.assertEqual(status, 401)
        locked, _, _ = self.request(
            "POST", "/api/auth/token",
            {"username": username, "password": self.passwords["investigator"]},
        )
        self.assertEqual(locked, 401)

        admin = self.token_for("administrator")
        status, _, body = self.request(
            "PATCH", "/api/users/" + str(self.users["administrator"]) + "/status",
            {"is_active": False}, admin,
        )
        self.assertEqual(status, 409)
        self.assertIn(b"last active administrator", body)

    def test_invalid_login_and_invalid_case_payloads_are_rejected(self):
        status, _, _ = self.request(
            "POST", "/api/auth/token",
            {"username": "nobody_" + self.suffix, "password": "non-matching-password"},
        )
        self.assertEqual(status, 401)

        admin = self.token_for("administrator")
        status, _, body = self.create_case(admin, title="x")
        self.assertEqual(status, 422)

        status, _, body = self.request(
            "POST", "/api/cases",
            {
                "title": "Confidential case without manager authority",
                "summary": "Restricted creation must be role-controlled.",
                "category": "test",
                "classification": "confidential",
            },
            self.token_for("investigator"),
        )
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
