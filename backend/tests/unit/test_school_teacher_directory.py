"""School directory isolation, pagination and pending membership checks."""
import unittest
from types import SimpleNamespace
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sketch2life.application.ports.identity import IdentityAccountProfile, VerifiedPrincipal
from sketch2life.infrastructure.persistence.be1_models import AdultIdentityModel, ClassroomModel, OrganizationAssignmentModel, OrganizationModel
from sketch2life.interfaces.http.be1_runtime import get_db, get_verified_adult
from sketch2life.interfaces.http.routers.teacher_invitations import router


class SchoolTeacherDirectoryTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        for model in (OrganizationModel, AdultIdentityModel, OrganizationAssignmentModel, ClassroomModel):
            model.__table__.create(self.engine)
        self.db = Session(self.engine)
        self.db.add_all([OrganizationModel(organization_id=org, display_name=org) for org in ("school-a", "school-b")])
        for subject, role, state in (("manager", "school_manager", "active"), ("t1", "teacher", "active"), ("t2", "teacher", "pending_verification"), ("foreign", "teacher", "active")):
            self.db.add(AdultIdentityModel(subject=subject, account_id=subject, issuer="test", account_role=role, state=state, email_verification_required=state != "active"))
        self.db.flush()
        for subject, org, role, pending in (("manager", "school-a", "school_admin", False), ("t1", "school-a", "teacher", False), ("t2", "school-a", "teacher", True), ("foreign", "school-b", "teacher", False)):
            self.db.add(OrganizationAssignmentModel(assignment_id=subject, subject=subject, organization_id=org, role=role, active=not pending, pending_activation=pending))
        self.db.add(ClassroomModel(class_id="class-a", organization_id="school-a", display_name="Lớp Mầm", created_by="manager"))
        self.db.add(OrganizationAssignmentModel(assignment_id="class-teacher", subject="t1", organization_id="school-a", class_id="class-a", role="teacher", active=True))
        self.db.commit()
        self.profile_subjects = []
        def profiles(subjects):
            self.profile_subjects.extend(subjects)
            return {subject: IdentityAccountProfile(subject, subject + "@example.test", "Teacher " + subject) for subject in subjects}
        app = FastAPI()
        app.include_router(router)
        app.state.identity_account_provisioner = SimpleNamespace(get_account_profiles=profiles)
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_verified_adult] = lambda: VerifiedPrincipal("manager", "test", frozenset({"school_manager"}), email_verified=True)
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.db.close()
        self.engine.dispose()

    def test_pending_membership_and_pagination_are_school_scoped(self):
        first = self.client.get("/api/be1/v1/organizations/school-a/teachers?limit=1")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.headers["cache-control"], "private, no-store")
        self.assertEqual(first.json()["items"][0]["classes"][0]["display_name"], "Lớp Mầm")
        second = self.client.get("/api/be1/v1/organizations/school-a/teachers?limit=1&cursor=" + first.json()["next_cursor"])
        self.assertEqual(second.json()["items"][0]["state"], "pending_verification")
        self.assertIsNone(second.json()["next_cursor"])
        self.assertNotIn("foreign", self.profile_subjects)
        self.assertNotIn("t1@example.test", first.text)
        self.assertNotIn('"subject"', first.text)

    def test_manager_cannot_read_other_school(self):
        response = self.client.get("/api/be1/v1/organizations/school-b/teachers")
        self.assertIn(response.status_code, (403, 404))
        self.assertEqual(self.profile_subjects, [])

    def test_page_limit_is_validated(self):
        self.assertEqual(self.client.get("/api/be1/v1/organizations/school-a/teachers?limit=101").status_code, 422)


if __name__ == "__main__":
    unittest.main()
