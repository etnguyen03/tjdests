from decimal import Decimal
from typing import Any, Dict

from crispy_forms.helper import FormHelper
from crispy_forms.layout import Submit

from django import forms
from django.contrib import messages
from django.db.models import Count, Q

from tjdests.apps.authentication.models import User
from tjdests.apps.destinations.models import Decision, TestScore
from tjdests.apps.destinations.views import get_current_academic_year


class ProfilePublishForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = "post"

        self.helper.add_input(Submit("submit", "Submit"))

        self.fields["attending_decision"].queryset = Decision.objects.filter(  # type: ignore
            user=self.instance, admission_status__contains="ADMIT"
        )

    def clean(self) -> Dict[str, Any]:
        data = self.data.copy()  # type: ignore

        # Remove carriage returns from biography
        if data.get("biography"):
            data["biography"] = data["biography"].replace("\r", "")
            self.instance.biography = data["biography"]
            biography_field = self.fields["biography"]
            max_length = getattr(biography_field, "max_length", None)
            if max_length is not None and len(data["biography"]) <= max_length:
                if self.errors.get("biography"):
                    del self.errors["biography"]

        self.data = data
        cleaned_data = super().clean()

        assert cleaned_data is not None

        # Check the GPA: 0.0 <= GPA <= 5.0
        if cleaned_data.get("GPA"):
            gpa = cleaned_data.get("GPA")
            assert isinstance(gpa, Decimal)
            if not 0.0 <= gpa <= 5.0:
                self.add_error("GPA", "This is not a valid GPA")

        return cleaned_data

    class Meta:
        model = User
        fields = [
            "nickname",
            "use_nickname",
            "publish_data",
            "GPA",
            "attending_decision",
            "biography",
        ]

        help_texts = {
            "biography": "ECs, intended major, advice, etc. Markdown is supported.",
        }


class DecisionForm(forms.ModelForm):
    class Meta:
        model = Decision
        fields = ["college", "decision_type", "admission_status"]

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        self.is_edit = kwargs.pop("edit", False)
        super().__init__(*args, **kwargs)
        college = self.fields["college"]
        if self.request is not None:
            last_class = min(get_current_academic_year() - 1, self.request.user.graduation_year)
            historical = Q(
                decision__user__publish_data=True,
                decision__user__graduation_year__gt=0,
                decision__user__graduation_year__lte=last_class,
            )
            college.queryset = college.queryset.annotate(
                past_applicants=Count("decision__user", distinct=True, filter=historical)
            ).order_by("-past_applicants", "name", "pk")

        college.empty_label = "Choose a college"
        self.fields["decision_type"].label = "Application round"
        self.fields["decision_type"].required = True
        self.fields["admission_status"].label = "Outcome"

    def clean(self) -> Dict[str, Any]:
        cleaned_data = super().clean()
        assert cleaned_data is not None

        # Ensure that the college is not a duplicate for this user
        # Yes, this is weird. Basically: if we are not editing
        # (i.e. creating a new one), we make sure that
        # the user does not have a Decision object with that college already.
        # If we are editing, then we ensure that the college
        # has not changed. If it has changed, then we
        # make sure that the user does not have a Decision object with that college already.
        if (
            not self.is_edit
            and Decision.objects.filter(
                user=self.request.user, college=cleaned_data.get("college")
            ).count()
            > 0
        ) or (
            self.is_edit
            and Decision.objects.filter(
                user=self.request.user,
                id=self.instance.id,
                college=cleaned_data.get("college"),
            ).count()
            != 1
            and Decision.objects.filter(
                user=self.request.user, college=cleaned_data.get("college")
            ).count()
            > 0
        ):
            self.add_error("college", "You cannot add a second entry for this college")

        # Rolling and RD decisions cannot be deferred
        if cleaned_data.get("decision_type") in [
            Decision.REGULAR_DECISION,
            Decision.ROLLING,
        ]:
            if "DEFER" in cleaned_data.get("admission_status", ""):
                self.add_error(
                    "admission_status",
                    "Regular Decision and Rolling decisions cannot result in a deferral",
                )

        return cleaned_data

    def save(self, commit: bool = True) -> Any:
        super().save(commit=commit)

        # Check if this is an early decision
        if self.instance.decision_type in [
            Decision.EARLY_DECISION,
            Decision.EARLY_DECISION_2,
        ]:
            if self.instance.admission_status == Decision.ADMIT:
                self.request.user.attending_decision = self.instance
                self.request.user.save()

                messages.info(
                    self.request,
                    "You have reported admission on an early decision application; "
                    "therefore, your profile has been updated to indicate "
                    f"that you are attending {self.instance.college}.",
                )


class TestScoreForm(forms.ModelForm):
    class Meta:
        model = TestScore
        fields = ["exam_type", "exam_score"]

    def clean(self) -> Dict[str, Any]:
        cleaned_data = super().clean()
        assert cleaned_data is not None

        exam_type = str(cleaned_data.get("exam_type"))

        # check if exam score is an integer
        try:
            exam_score = int(cleaned_data.get("exam_score"))  # type: ignore
        except (TypeError, ValueError):
            pass
        else:
            # ACT is 1-36
            if exam_type.startswith("ACT_"):
                if not 1 <= exam_score <= 36:
                    self.add_error("exam_score", "This is not a valid ACT exam score")

            # SAT2 and SAT EBRW/Math sections are 200-800 and mod 10
            elif exam_type.startswith("SAT2_") or cleaned_data.get("exam_type") in [
                "SAT_EBRW",
                "SAT_MATH",
            ]:
                if not 200 <= exam_score <= 800 or not exam_score % 10 == 0:
                    self.add_error(
                        "exam_score", "This is not a valid SAT section exam score"
                    )

            # SAT total is 400-1600 mod 10
            elif exam_type == "SAT_TOTAL":
                if not 400 <= exam_score <= 1600 or not exam_score % 10 == 0:
                    self.add_error("exam_score", "This is not a valid SAT exam score")

            # AP is 1-5
            elif exam_type.startswith("AP_"):
                if not 1 <= exam_score <= 5:
                    self.add_error("exam_score", "This is not a valid AP exam score")

        return cleaned_data
