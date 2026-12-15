import json
from typing import Dict, List, Optional

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q, QuerySet
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.generic import ListView, TemplateView

from ..authentication.models import User
from .models import College, Decision, TestScore
from .forms import FilterForm


def get_current_academic_year() -> int:
    """Get the current academic year."""
    now = timezone.now()
    current_year = now.year
    if now.month >= 8:  # Aug-Dec
        return current_year + 1
    else:  # Jan-Jul
        return current_year


def get_available_graduation_years() -> List[int]:
    """Get list of available graduation years from published user data."""
    current_year = get_current_academic_year()

    years = (
        User.objects.filter(publish_data=True, graduation_year__gt=0)
        .values_list("graduation_year", flat=True)
        .distinct()
        .order_by("-graduation_year")
    )

    years_list = list(years)

    # Ensure current senior class is always included as first option
    if current_year not in years_list:
        years_list.insert(0, current_year)
    else:
        # Move current year to first position if it's not already there
        years_list.remove(current_year)
        years_list.insert(0, current_year)

    return years_list


class StudentDestinationListView(
    LoginRequiredMixin, UserPassesTestMixin, ListView
):  # pylint: disable=too-many-ancestors
    model = User
    paginate_by = 20
    
    def get_queryset(self):
        # Superusers can use the "all" GET parameter to see all data
        form = FilterForm(self.request.GET or None)

        # A malformed or unknown college id is a 404, not a silently ignored filter
        college_id = self.request.GET.get("college", "")
        if college_id:
            if not college_id.isdigit():
                raise Http404()
            get_object_or_404(College, id=college_id)

        # Getting Queryset
        if self.request.GET.get("all", None) is not None:
            if self.request.user.is_superuser and self.request.user.is_staff:
                queryset = User.objects.all()
            else:
                raise PermissionDenied()
        else:
            queryset = User.objects.filter(publish_data=True)

        # Filter by graduation year
        graduation_year = self.request.GET.get("year", None)
        if graduation_year is not None:
            if not graduation_year.isdigit() or int(graduation_year) == 0:
                raise Http404()
            queryset = queryset.filter(graduation_year=int(graduation_year))
        else:
            # Default to current academic year
            current_academic_year = get_current_academic_year()
            queryset = queryset.filter(graduation_year=current_academic_year)

        queryset = queryset.prefetch_related("testscore_set")

        search_query = self.request.GET.get("q", None)
        if search_query is not None:
            queryset = queryset.filter(
                Q(first_name__icontains=search_query)
                | Q(last_name__icontains=search_query)
                | Q(nickname__icontains=search_query)
                | Q(biography__icontains=search_query)
            )

        #  Populate the form dynamically
        colleges = College.objects.all()
        decisions = Decision.DECISION_TYPE_CHOICES
        admissions = [("ATTEND", "Attending")] + Decision.ADMIT_TYPE_CHOICES
        form = FilterForm(self.request.GET or None)
        form.fields['college'].choices = [("", "Select a College")] + [(college.id, f"{college.name} - {college.location}") for college in colleges]
        form.fields['decision'].choices = decisions
        form.fields['admission'].choices = admissions

        # Filtering 
        if form.is_valid():
            data = form.cleaned_data
            if data['gpa_min']:
                queryset = queryset.filter(GPA__gte=data['gpa_min'])
            if data['gpa_max']:
                queryset = queryset.filter(GPA__lte=data['gpa_max'])
            if data['college']:
                college_filter = Q(decision__college__id=data['college'])
                if data['decision']:
                    decisions = self.request.GET.getlist('decision')
                    college_filter &= Q(decision__decision_type__in=decisions)
                if data['admission']:
                    admissions = self.request.GET.getlist('admission')
                    if "ATTEND" in admissions:
                        college_filter &= Q(attending_decision__college__id=data['college']) | Q(decision__admission_status__in=admissions)
                    else:
                        college_filter &= Q(decision__admission_status__in=admissions)
                queryset = queryset.filter(college_filter)
            # SAT Filters
            sat_min = self.request.GET.get("sat_min", '').strip()
            sat_max = self.request.GET.get("sat_max", '').strip()
            if sat_max != '' and sat_min == '':
                sat_min = "0"
            if sat_min != '' and sat_max == '':
                sat_max = "1600"
            if sat_min != '' or sat_max != '':
                if int(sat_min) > int(sat_max):
                    raise Http404("Invalid SAT score range")
                sat_min = int(sat_min)
                sat_max = int(sat_max)

                sat_filter = Q(testscore__exam_type="SAT_TOTAL")
                if sat_min:
                    sat_filter &= Q(testscore__exam_score__gte=sat_min)
                if sat_max:
                    sat_filter &= Q(testscore__exam_score__lte=sat_max)
                queryset = queryset.filter(sat_filter)

            # ACT Filters
            act_min = self.request.GET.get("act_min", '').strip()
            act_max = self.request.GET.get("act_max", '').strip()
            if act_max != '' and act_min == '':
                act_min = "0"
            if act_min != '' and act_max == '':
                act_max = "36"
            if act_min != '' or act_max != '':
                if int(act_min) > int(act_max):
                    raise Http404("Invalid ACT score range")
                act_min = int(act_min)
                act_max = int(act_max)

                act_filter = Q(testscore__exam_type="ACT_COMP")
                if act_min:
                    act_filter &= Q(testscore__exam_score__gte=act_min)
                if act_max:
                    act_filter &= Q(testscore__exam_score__lte=act_max)
                queryset = queryset.filter(act_filter)
        
        return queryset.order_by("last_name", "preferred_name")

    def get_context_data(
        self, *, object_list=None, **kwargs
    ):  # pylint: disable=unused-argument
        context = super().get_context_data(**kwargs)
    
        # Fetch dynamic choices
        colleges = College.objects.all()
        decisions = Decision.DECISION_TYPE_CHOICES
        admissions = [("ATTEND", "Attending")] + Decision.ADMIT_TYPE_CHOICES

        # Populate the form dynamically
        form = FilterForm(self.request.GET or None)
        form.fields['college'].choices = [("", "Select a College")] + [(college.id, f"{college.name} - {college.location}") for college in colleges]
        form.fields['decision'].choices = decisions
        form.fields['admission'].choices = admissions

        college_id = self.request.GET.get("college", None)
        context |= {
            "form": form,
            "college": get_object_or_404(College, id=college_id) if college_id else None,
            "DECISION": ', '.join(self.request.GET.getlist("decision", [])),
            "ADMISSION": ', '.join(self.request.GET.getlist("admission", [])),
            "search_query": self.request.GET.get("q", ""),
            "GPA_MIN": self.request.GET.get("gpa_min", "0") or "0",
            "GPA_MAX": self.request.GET.get("gpa_max", "5") or "5",
            "SAT_MIN": self.request.GET.get("sat_min", "0") or "0",
            "SAT_MAX": self.request.GET.get("sat_max", "1600") or "1600",
            "ACT_MIN": self.request.GET.get("act_min", "0") or "0",
            "ACT_MAX": self.request.GET.get("act_max", "36") or "36",
            "COLLEGES": colleges,
            "DECISIONS": decisions,
            "ADMISSIONS": admissions,
        }

        # Add graduation year context
        graduation_year = self.request.GET.get("year", None)
        if graduation_year is not None:
            context["selected_year"] = int(graduation_year)
        else:
            context["selected_year"] = get_current_academic_year()

        context["available_years"] = get_available_graduation_years()
        context["current_academic_year"] = get_current_academic_year()

        return context

    def test_func(self):
        assert self.request.user.is_authenticated
        return self.request.user.accepted_terms and not self.request.user.is_banned

    template_name = "destinations/student_list.html"


class CollegeDestinationListView(
    LoginRequiredMixin, UserPassesTestMixin, ListView
):  # pylint: disable=too-many-ancestors
    model = College
    paginate_by = 20

    def get_queryset(self) -> QuerySet:
        search_query = self.request.GET.get("q", None)
        if search_query is not None:
            queryset = College.objects.filter(
                Q(name__icontains=search_query) | Q(location__icontains=search_query)
            )
        else:
            queryset = College.objects.all()

        # Get graduation year filter
        graduation_year = self.request.GET.get("year", None)
        if graduation_year is not None:
            if not graduation_year.isdigit() or int(graduation_year) == 0:
                raise Http404()
            year_filter = Q(decision__user__graduation_year=int(graduation_year))
        else:
            # Default to current academic year
            current_academic_year = get_current_academic_year()
            year_filter = Q(decision__user__graduation_year=current_academic_year)

        queryset = (
            queryset.annotate(  # type: ignore  # mypy is annoying
                count_decisions=Count(
                    "decision",
                    filter=Q(decision__user__publish_data=True) & year_filter,
                ),
                count_attending=Count(
                    "decision",
                    filter=Q(
                        decision__in=Decision.objects.filter(
                            attending_college__isnull=False
                        ),
                        decision__user__publish_data=True,
                    )
                    & year_filter,
                ),
                count_admit=Count(
                    "decision",
                    filter=Q(
                        decision__admission_status=Decision.ADMIT,
                        decision__user__publish_data=True,
                    )
                    & year_filter,
                ),
                count_waitlist=Count(
                    "decision",
                    filter=Q(
                        decision__admission_status=Decision.WAITLIST,
                        decision__user__publish_data=True,
                    )
                    & year_filter,
                ),
                count_waitlist_admit=Count(
                    "decision",
                    filter=Q(
                        decision__admission_status=Decision.WAITLIST_ADMIT,
                        decision__user__publish_data=True,
                    )
                    & year_filter,
                ),
                count_waitlist_deny=Count(
                    "decision",
                    filter=Q(
                        decision__admission_status=Decision.WAITLIST_DENY,
                        decision__user__publish_data=True,
                    )
                    & year_filter,
                ),
                count_defer=Count(
                    "decision",
                    filter=Q(
                        decision__admission_status=Decision.DEFER,
                        decision__user__publish_data=True,
                    )
                    & year_filter,
                ),
                count_defer_admit=Count(
                    "decision",
                    filter=Q(
                        decision__admission_status=Decision.DEFER_ADMIT,
                        decision__user__publish_data=True,
                    )
                    & year_filter,
                ),
                count_defer_deny=Count(
                    "decision",
                    filter=Q(
                        decision__admission_status=Decision.DEFER_DENY,
                        decision__user__publish_data=True,
                    )
                    & year_filter,
                ),
                count_defer_wl=Count(
                    "decision",
                    filter=Q(
                        decision__admission_status=Decision.DEFER_WL,
                        decision__user__publish_data=True,
                    )
                    & year_filter,
                ),
                count_defer_wl_admit=Count(
                    "decision",
                    filter=Q(
                        decision__admission_status=Decision.DEFER_WL_A,
                        decision__user__publish_data=True,
                    )
                    & year_filter,
                ),
                count_defer_wl_deny=Count(
                    "decision",
                    filter=Q(
                        decision__admission_status=Decision.DEFER_WL_D,
                        decision__user__publish_data=True,
                    )
                    & year_filter,
                ),
                count_deny=Count(
                    "decision",
                    filter=Q(
                        decision__admission_status=Decision.DENY,
                        decision__user__publish_data=True,
                    )
                    & year_filter,
                ),
            )
            .filter(count_decisions__gte=1)
            .order_by("name")
        )

        return queryset

    def get_context_data(
        self, *, object_list=None, **kwargs
    ):  # pylint: disable=unused-argument
        context = super().get_context_data(**kwargs)

        search_query = self.request.GET.get("q", None)
        if search_query is not None:
            context["search_query"] = search_query

        # Add graduation year context
        graduation_year = self.request.GET.get("year", None)
        if graduation_year is not None:
            context["selected_year"] = int(graduation_year)
        else:
            context["selected_year"] = get_current_academic_year()

        context["available_years"] = get_available_graduation_years()
        context["current_academic_year"] = get_current_academic_year()

        return context

    def test_func(self):
        assert self.request.user.is_authenticated
        return self.request.user.accepted_terms and not self.request.user.is_banned

    template_name = "destinations/college_list.html"


class ScattergramView(
    LoginRequiredMixin, UserPassesTestMixin, TemplateView
):  # pylint: disable=too-many-ancestors
    template_name = "destinations/scattergrams.html"

    ACCEPTED_STATUSES = {
        Decision.ADMIT,
        Decision.WAITLIST_ADMIT,
        Decision.DEFER_ADMIT,
        Decision.DEFER_WL_A,
    }
    REJECTED_STATUSES = {
        Decision.DENY,
        Decision.WAITLIST_DENY,
        Decision.DEFER_DENY,
        Decision.DEFER_WL_D,
    }

    @staticmethod
    def _get_axis_choices() -> List[tuple]:
        return [("GPA", "GPA")] + list(TestScore.TEST_TYPES)

    @staticmethod
    def _get_user_field_value(
        user: User, field: str, scores_by_type: Dict[str, int]
    ) -> Optional[float]:
        if field == "GPA":
            return float(user.GPA) if user.GPA is not None else None
        score = scores_by_type.get(field)
        return float(score) if score is not None else None

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        axis_choices = self._get_axis_choices()
        axis_labels = dict(axis_choices)

        x_field = self.request.GET.get("x", TestScore.SAT_TOTAL)
        if x_field not in axis_labels:
            x_field = TestScore.SAT_TOTAL

        y_field = self.request.GET.get("y", "GPA")
        if y_field not in axis_labels:
            y_field = "GPA"

        available_years = get_available_graduation_years()
        year_param = self.request.GET.get("year")
        if year_param and year_param.isdigit() and int(year_param) > 0:
            selected_year: Optional[int] = int(year_param)
        elif available_years:
            selected_year = available_years[0]
        else:
            selected_year = None

        college_id = self.request.GET.get("college")
        selected_college: Optional[College] = None
        if college_id and college_id.isdigit():
            selected_college = get_object_or_404(College, id=int(college_id))

        points = []
        if selected_college is not None and selected_year is not None:
            decisions = (
                Decision.objects.filter(
                    college=selected_college,
                    user__publish_data=True,
                    user__graduation_year=selected_year,
                )
                .select_related("user")
                .prefetch_related("user__testscore_set")
            )

            for decision in decisions:
                scores_by_type: Dict[str, int] = {}
                for ts in decision.user.testscore_set.all():
                    prev = scores_by_type.get(ts.exam_type)
                    if prev is None or ts.exam_score > prev:
                        scores_by_type[ts.exam_type] = ts.exam_score

                x_val = self._get_user_field_value(
                    decision.user, x_field, scores_by_type
                )
                y_val = self._get_user_field_value(
                    decision.user, y_field, scores_by_type
                )
                if x_val is None or y_val is None:
                    continue

                if decision.admission_status in self.ACCEPTED_STATUSES:
                    status = "accepted"
                elif decision.admission_status in self.REJECTED_STATUSES:
                    status = "rejected"
                else:
                    status = "other"

                points.append(
                    {
                        "x": x_val,
                        "y": y_val,
                        "status": status,
                        "status_display": decision.get_admission_status_display(),
                        "decision_type": decision.get_decision_type_display() or "",
                        "year": decision.user.graduation_year,
                    }
                )

        context.update(
            {
                "colleges": College.objects.all(),
                "available_years": available_years,
                "axis_choices": axis_choices,
                "selected_college": selected_college,
                "selected_year": selected_year,
                "x_field": x_field,
                "y_field": y_field,
                "x_label": axis_labels[x_field],
                "y_label": axis_labels[y_field],
                "points_json": json.dumps(points),
                "has_points": len(points) > 0,
            }
        )
        return context

    def test_func(self):
        assert self.request.user.is_authenticated
        return self.request.user.accepted_terms and not self.request.user.is_banned

