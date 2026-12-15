import json
from unittest.mock import mock_open, patch

from django.core.management import CommandError, call_command
from django.http import HttpResponseRedirect
from django.urls import reverse

from ...test import TJDestsTestCase
from ..authentication.models import User
from .models import College, Decision, TestScore


class DestinationsTest(TJDestsTestCase):
    """Tests the destinations app."""

    @patch("tjdests.apps.destinations.views.get_current_academic_year", return_value=2029)
    def test_class_year_access(self, _current_year):
        viewer = self.login(make_student=True, accept_tos=True)
        viewer.graduation_year = 2028
        viewer.save()
        college = College.objects.create(name="Class year university")
        for year in (2027, 2028, 2029):
            student = User.objects.create(
                username=f"student{year}", graduation_year=year, publish_data=True
            )
            Decision.objects.create(
                college=college, user=student, decision_type="ED", admission_status="ADMIT"
            )

        for page in ("students", "colleges"):
            url = reverse(f"destinations:{page}")
            for year in (2027, 2028):
                response = self.client.get(url, {"year": year})
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["object_list"])
                self.assertNotIn(2029, response.context["available_years"])
            self.assertEqual(self.client.get(url, {"year": 2029}).status_code, 403)
            response = self.client.get(url)
            self.assertEqual(response.context["selected_year"], 2028)
            self.assertTrue(response.context["object_list"])

        viewer.graduation_year = 0
        viewer.save()
        for page in ("students", "colleges"):
            response = self.client.get(reverse(f"destinations:{page}"))
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.context["object_list"])
            self.assertEqual(response.context["available_years"], [])
            self.assertEqual(
                self.client.get(reverse(f"destinations:{page}"), {"year": 2027}).status_code,
                403,
            )

    def test_destinations_list(self):
        """Tests the destinations list page."""
        # Test as an unauthenticated user.
        response = self.client.get(reverse("destinations:students"))
        self.assertEqual(302, response.status_code)
        assert isinstance(response, HttpResponseRedirect)
        self.assertEqual(
            reverse("authentication:login")
            + f"?next={reverse('destinations:students')}",
            response.url,
        )

        self.login(make_student=True, accept_tos=True)

        # Load the page
        response = self.client.get(reverse("destinations:students"))
        self.assertEqual(200, response.status_code)

        # Make us a senior
        user = self.login(make_student=True, make_senior=True, accept_tos=True)
        user.publish_data = True
        user.save()

        # Add a destination
        college = College.objects.get_or_create(name="test college")[0]
        Decision.objects.get_or_create(
            college=college, user=user, decision_type="ED", admission_status="ADMIT"
        )

        response = self.client.get(reverse("destinations:students"))
        self.assertEqual(200, response.status_code)
        self.assertIn(user, response.context["object_list"])
        self.assertIn(college.name, response.content.decode("UTF-8"))
        self.assertIn("ED", response.content.decode("UTF-8"))
        self.assertIn("fa-check", response.content.decode("UTF-8"))

        # Add another user, but add us a name first
        user.first_name = "Angela"
        user.last_name = "William"
        user.save()

        user2 = self.login(
            make_student=True,
            username="2021awilliam",
            make_senior=True,
            accept_tos=True,
        )
        user2.first_name = "Adam"
        user2.last_name = "William"
        user2.nickname = "John"
        user2.save()

        college2 = College.objects.get_or_create(name="university of test")[0]
        Decision.objects.get_or_create(
            college=college2, user=user2, decision_type="ED", admission_status="DENY"
        )

        response = self.client.get(reverse("destinations:students"))
        self.assertEqual(200, response.status_code)
        self.assertIn(user, response.context["object_list"])
        self.assertNotIn(
            user2, response.context["object_list"]
        )  # haven't published data

        # Check superuser "all" get parameter
        # We are not a superuser, so this should 403.
        response = self.client.get(reverse("destinations:students"), data={"all": True})
        self.assertEqual(403, response.status_code)

        # Make us a superuser.
        user2.is_superuser = True
        user2.is_staff = True
        user2.save()

        response = self.client.get(reverse("destinations:students"))
        self.assertEqual(200, response.status_code)
        self.assertIn(user, response.context["object_list"])
        self.assertNotIn(user2, response.context["object_list"])

        # with the "all" parameter, this should return with user2 and user
        response = self.client.get(reverse("destinations:students"), data={"all": True})
        self.assertEqual(200, response.status_code)
        self.assertIn(user, response.context["object_list"])
        self.assertIn(user2, response.context["object_list"])
        self.assertIn(user, response.context["object_list"])

        user2.is_superuser = False
        user2.is_staff = False
        user2.save()

        user2.publish_data = True
        user2.save()

        response = self.client.get(reverse("destinations:students"))
        self.assertEqual(200, response.status_code)
        self.assertIn(user, response.context["object_list"])
        self.assertIn(user2, response.context["object_list"])

        # Now, test searching
        response = self.client.get(
            reverse("destinations:students"), data={"q": "Angela"}
        )
        self.assertEqual(200, response.status_code)
        self.assertIn(user, response.context["object_list"])
        self.assertNotIn(user2, response.context["object_list"])

        # Adam "John" William should show up when searching "Adam", his first name...
        response = self.client.get(reverse("destinations:students"), data={"q": "Adam"})
        self.assertEqual(200, response.status_code)
        self.assertNotIn(user, response.context["object_list"])
        self.assertIn(user2, response.context["object_list"])

        # ...and he should show up when searching "John", his middle name
        response = self.client.get(reverse("destinations:students"), data={"q": "John"})
        self.assertEqual(200, response.status_code)
        self.assertNotIn(user, response.context["object_list"])
        self.assertIn(user2, response.context["object_list"])

        response = self.client.get(
            reverse("destinations:students"), data={"q": "William"}
        )
        self.assertEqual(200, response.status_code)
        self.assertIn(user, response.context["object_list"])
        self.assertIn(user2, response.context["object_list"])

        # Test filtering by college
        response = self.client.get(
            reverse("destinations:students"), data={"college": college.id}
        )
        self.assertEqual(200, response.status_code)
        self.assertIn(user, response.context["object_list"])
        self.assertNotIn(user2, response.context["object_list"])

        # Non alphanumeric should 404
        response = self.client.get(
            reverse("destinations:students"), data={"college": str(college.id) + "f"}
        )
        self.assertEqual(404, response.status_code)

        # Non existent should 404
        # sanity check
        assert College.objects.filter(id=college.id + 5).count() == 0

        response = self.client.get(
            reverse("destinations:students"), data={"college": college.id + 5}
        )
        self.assertEqual(404, response.status_code)

        response = self.client.get(
            reverse("destinations:students"), data={"college": college2.id}
        )
        self.assertEqual(200, response.status_code)
        self.assertNotIn(user, response.context["object_list"])
        self.assertIn(user2, response.context["object_list"])

        # nonexist should 404
        response = self.client.get(
            reverse("destinations:students"), data={"college": "9999"}
        )
        self.assertEqual(404, response.status_code)

        # Test filtering with both at the same time
        response = self.client.get(
            reverse("destinations:students"),
            data={"college": str(college.id), "q": "Angela"},
        )
        self.assertEqual(200, response.status_code)
        self.assertIn(user, response.context["object_list"])
        self.assertNotIn(user2, response.context["object_list"])

        response = self.client.get(
            reverse("destinations:students"),
            data={"college": str(college.id), "q": "Adam"},
        )
        self.assertEqual(200, response.status_code)
        self.assertNotIn(user, response.context["object_list"])
        self.assertNotIn(user2, response.context["object_list"])

    def test_colleges_list(self):
        """Tests the view to list colleges."""

        response = self.client.get(reverse("destinations:colleges"))
        self.assertEqual(302, response.status_code)
        assert isinstance(response, HttpResponseRedirect)
        self.assertEqual(
            reverse("authentication:login")
            + f"?next={reverse('destinations:colleges')}",
            response.url,
        )

        user = self.login(make_student=True, accept_tos=True, make_senior=True)

        # Delete all the decisions
        Decision.objects.all().delete()
        College.objects.all().delete()

        # Load the page
        response = self.client.get(reverse("destinations:colleges"))
        self.assertEqual(200, response.status_code)
        self.assertEqual(0, response.context["object_list"].count())

        # Add a decision, try again
        college = College.objects.get_or_create(
            name="test college", location="Arlington, VA"
        )[0]
        Decision.objects.get_or_create(
            college=college, user=user, decision_type="ED", admission_status="ADMIT"
        )

        response = self.client.get(reverse("destinations:colleges"))
        self.assertEqual(200, response.status_code)
        self.assertEqual(
            0, response.context["object_list"].count()
        )  # because data not public

        user.publish_data = True
        user.save()

        response = self.client.get(reverse("destinations:colleges"))
        self.assertEqual(200, response.status_code)
        self.assertEqual(1, response.context["object_list"].count())
        self.assertIn(college, response.context["object_list"])
        self.assertEqual(1, response.context["object_list"][0].count_decisions)
        self.assertEqual(0, response.context["object_list"][0].count_attending)
        self.assertEqual(1, response.context["object_list"][0].count_admit)
        self.assertEqual(0, response.context["object_list"][0].count_waitlist)
        self.assertEqual(0, response.context["object_list"][0].count_waitlist_admit)
        self.assertEqual(0, response.context["object_list"][0].count_waitlist_deny)
        self.assertEqual(0, response.context["object_list"][0].count_defer)
        self.assertEqual(0, response.context["object_list"][0].count_defer_admit)
        self.assertEqual(0, response.context["object_list"][0].count_defer_deny)
        self.assertEqual(0, response.context["object_list"][0].count_defer_wl)
        self.assertEqual(0, response.context["object_list"][0].count_defer_wl_admit)
        self.assertEqual(0, response.context["object_list"][0].count_defer_wl_deny)
        self.assertEqual(0, response.context["object_list"][0].count_deny)

        # Add another decision under a different user but the same college
        user2 = self.login(
            username="2021awilliam",
            make_student=True,
            accept_tos=True,
            make_senior=True,
            publish_data=True,
        )
        decision = Decision.objects.get_or_create(
            college=college,
            user=user2,
            decision_type="ED",
            admission_status="WAITLIST_DENY",
        )[0]

        response = self.client.get(reverse("destinations:colleges"))
        self.assertEqual(200, response.status_code)
        self.assertEqual(1, response.context["object_list"].count())
        self.assertIn(college, response.context["object_list"])
        self.assertEqual(0, response.context["object_list"][0].count_attending)
        self.assertEqual(2, response.context["object_list"][0].count_decisions)
        self.assertEqual(1, response.context["object_list"][0].count_admit)
        self.assertEqual(0, response.context["object_list"][0].count_waitlist)
        self.assertEqual(0, response.context["object_list"][0].count_waitlist_admit)
        self.assertEqual(1, response.context["object_list"][0].count_waitlist_deny)
        self.assertEqual(0, response.context["object_list"][0].count_defer)
        self.assertEqual(0, response.context["object_list"][0].count_defer_admit)
        self.assertEqual(0, response.context["object_list"][0].count_defer_deny)
        self.assertEqual(0, response.context["object_list"][0].count_defer_wl)
        self.assertEqual(0, response.context["object_list"][0].count_defer_wl_admit)
        self.assertEqual(0, response.context["object_list"][0].count_defer_wl_deny)
        self.assertEqual(0, response.context["object_list"][0].count_deny)

        # make user2 attend this college
        user2.attending_decision = decision
        user2.save()

        response = self.client.get(reverse("destinations:colleges"))
        self.assertEqual(200, response.status_code)
        self.assertEqual(1, response.context["object_list"].count())
        self.assertIn(college, response.context["object_list"])
        self.assertEqual(1, response.context["object_list"][0].count_attending)
        self.assertEqual(2, response.context["object_list"][0].count_decisions)
        self.assertEqual(1, response.context["object_list"][0].count_admit)
        self.assertEqual(0, response.context["object_list"][0].count_waitlist)
        self.assertEqual(0, response.context["object_list"][0].count_waitlist_admit)
        self.assertEqual(1, response.context["object_list"][0].count_waitlist_deny)
        self.assertEqual(0, response.context["object_list"][0].count_defer)
        self.assertEqual(0, response.context["object_list"][0].count_defer_admit)
        self.assertEqual(0, response.context["object_list"][0].count_defer_deny)
        self.assertEqual(0, response.context["object_list"][0].count_defer_wl)
        self.assertEqual(0, response.context["object_list"][0].count_defer_wl_admit)
        self.assertEqual(0, response.context["object_list"][0].count_defer_wl_deny)
        self.assertEqual(0, response.context["object_list"][0].count_deny)

        # Add another decision for user2 under a different college
        college2 = College.objects.get_or_create(
            name="university of test", location="Alexandria, VA"
        )[0]
        Decision.objects.get_or_create(
            college=college2, user=user2, decision_type="RD", admission_status="DENY"
        )

        response = self.client.get(reverse("destinations:colleges"))
        self.assertEqual(200, response.status_code)
        self.assertEqual(2, response.context["object_list"].count())

        # Test filtering
        response = self.client.get(reverse("destinations:colleges"), data={"q": "VA"})
        self.assertEqual(200, response.status_code)
        self.assertEqual(2, response.context["object_list"].count())
        self.assertIn(college, response.context["object_list"])
        self.assertIn(college2, response.context["object_list"])

    def test_import_ceeb_command(self):
        # First, just call the command
        with self.assertRaises(CommandError):
            call_command("import_ceeb")

        College.objects.all().delete()

        file_contents = (
            "Country,College,City,State\n"
            "UNITED STATES,Test University,Alexandria,VA\n"
            "UNITED STATES,University of Test,Arlington,VA\n"
            "RANDOMCOUNTRY,University of Abroad,ExampleCity,Example"
        )
        with patch(
            "tjdests.apps.destinations.management.commands.import_ceeb.open",
            mock_open(read_data=file_contents),
        ) as mock_obj:
            call_command("import_ceeb", "foo.csv")

        mock_obj.assert_called_with("foo.csv", "r", encoding="utf-8")

        self.assertEqual(
            1,
            College.objects.filter(
                name="Test University", location="Alexandria, VA"
            ).count(),
        )
        self.assertEqual(
            1,
            College.objects.filter(
                name="University of Test", location="Arlington, VA"
            ).count(),
        )
        self.assertEqual(
            1,
            College.objects.filter(
                name="University of Abroad",
                location="ExampleCity, Example, RANDOMCOUNTRY",
            ).count(),
        )

        # Doing it again should have no duplicates
        # But let's add a few more...

        file_contents = (
            "Country,College,City,State\n"
            "UNITED STATES,Test University,Alexandria,VA\n"
            "UNITED STATES,University of Test,Arlington,VA\n"
            "RANDOMCOUNTRY,University of Abroad,ExampleCity,RANDOM\n"
            "RANDOMCOUNTRY,University of Abroad in CityTwo,CityTwo,RANDOM\n"
        )

        with patch(
            "tjdests.apps.destinations.management.commands.import_ceeb.open",
            mock_open(read_data=file_contents),
        ) as mock_obj:
            call_command("import_ceeb", "foo.csv")

        mock_obj.assert_called_with("foo.csv", "r", encoding="utf-8")

        self.assertEqual(
            1,
            College.objects.filter(
                name="Test University", location="Alexandria, VA"
            ).count(),
        )
        self.assertEqual(
            1,
            College.objects.filter(
                name="University of Test", location="Arlington, VA"
            ).count(),
        )
        self.assertEqual(
            1,
            College.objects.filter(
                name="University of Abroad",
                location="ExampleCity, RANDOM, RANDOMCOUNTRY",
            ).count(),
        )
        self.assertEqual(
            1,
            College.objects.filter(
                name="University of Abroad in CityTwo",
                location="CityTwo, RANDOM, RANDOMCOUNTRY",
            ).count(),
        )

    def test_scattergrams(self):
        """Tests the scattergrams view."""
        response = self.client.get(reverse("destinations:scattergrams"))
        self.assertEqual(302, response.status_code)

        user = self.login(make_student=True, accept_tos=True, make_senior=True)
        user.GPA = 4.25
        user.publish_data = True
        user.save()

        college = College.objects.create(name="Scatter U", location="Test, VA")
        Decision.objects.create(
            college=college,
            user=user,
            decision_type=Decision.EARLY_ACTION,
            admission_status=Decision.ADMIT,
        )
        TestScore.objects.create(
            user=user, exam_type=TestScore.SAT_TOTAL, exam_score=1550
        )

        # Rejected user in same graduating class
        user2 = User.objects.create(
            username="rejected_student",
            graduation_year=user.graduation_year,
            GPA=3.80,
            publish_data=True,
        )
        Decision.objects.create(
            college=college,
            user=user2,
            decision_type=Decision.REGULAR_DECISION,
            admission_status=Decision.DENY,
        )
        TestScore.objects.create(
            user=user2, exam_type=TestScore.SAT_TOTAL, exam_score=1400
        )

        # Unpublished user should be excluded
        user3 = User.objects.create(
            username="private_student",
            graduation_year=user.graduation_year,
            GPA=4.50,
            publish_data=False,
        )
        Decision.objects.create(
            college=college,
            user=user3,
            decision_type=Decision.REGULAR_DECISION,
            admission_status=Decision.ADMIT,
        )
        TestScore.objects.create(
            user=user3, exam_type=TestScore.SAT_TOTAL, exam_score=1600
        )

        response = self.client.get(
            reverse("destinations:scattergrams"),
            data={
                "college": str(college.id),
                "year": str(user.graduation_year),
                "x": TestScore.SAT_TOTAL,
                "y": "GPA",
            },
        )
        self.assertEqual(200, response.status_code)
        points = json.loads(response.context["points_json"])
        self.assertEqual(2, len(points))

        statuses = {p["x"]: p["status"] for p in points}
        self.assertEqual("accepted", statuses[1550.0])
        self.assertEqual("rejected", statuses[1400.0])

        response = self.client.get(
            reverse("destinations:scattergrams"),
            data={"college": college.id, "year": user.graduation_year + 1},
        )
        self.assertEqual(403, response.status_code)
