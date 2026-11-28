from django.test import TestCase
from django.contrib.auth import get_user_model
from .models import County, SubCounty, Facility
from .access import facilities_for_user

User = get_user_model()

class FacilityScopeTests(TestCase):
    def setUp(self):
        self.c1 = County.objects.create(name="County One", code="C1")
        self.c2 = County.objects.create(name="County Two", code="C2")
        self.sc1 = SubCounty.objects.create(name="Sub One", code="C1-S1", county=self.c1)
        self.sc2 = SubCounty.objects.create(name="Sub Two", code="C2-S1", county=self.c2)
        self.f1 = Facility.objects.create(name="Facility One", code="F1", sub_county=self.sc1)
        self.f2 = Facility.objects.create(name="Facility Two", code="F2", sub_county=self.sc2)
    def test_county_admin_is_scoped_to_county(self):
        user = User.objects.create_user(username="county", password="test-pass", role=User.Role.COUNTY_ADMIN, county=self.c1)
        self.assertEqual(list(facilities_for_user(user)), [self.f1])
    def test_missing_scope_fails_closed(self):
        user = User.objects.create_user(username="unscoped", password="test-pass", role=User.Role.COUNTY_ADMIN)
        self.assertEqual(facilities_for_user(user).count(), 0)
