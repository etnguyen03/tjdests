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
from .filters import StudentFilters
from .models import College, Decision, TestScore


def get_current_academic_year() -> int:
    """Get the current academic year."""
    now = timezone.now()
    current_year = now.year
    if now.month >= 8:  # Aug-Dec
        return current_year + 1
    else:  # Jan-Jul
        return current_year


def get_available_graduation_years(user: User) -> List[int]:
    """Get list of available graduation years from published user data."""
    current_year = get_current_academic_year()

    years = (
        User.objects.filter(
            publish_data=True,
            graduation_year__gt=0,
            graduation_year__lte=user.graduation_year,
        )
        .values_list("graduation_year", flat=True)
        .distinct()
        .order_by("-graduation_year")
    )

    years_list = list(years)

    # Include the default year even if it has no published data yet.
    default_year = min(current_year, user.graduation_year)
    if default_year and default_year not in years_list:
        years_list.append(default_year)

    return sorted(years_list, reverse=True)


def get_selected_year(request) -> int:
    """Resolve the requested year and enforce the viewer's class boundary."""
    year = request.GET.get("year")
    if year is not None:
        if not year.isascii() or not year.isdigit() or int(year) == 0:
            raise Http404()
        selected_year = int(year)
        if selected_year > request.user.graduation_year:
            raise PermissionDenied()
        request.session["graduation_year"] = selected_year
        return selected_year
    saved_year = request.session.get("graduation_year")
    if isinstance(saved_year, int) and 0 < saved_year <= request.user.graduation_year:
        return saved_year
    return min(get_current_academic_year(), request.user.graduation_year)


class StudentDestinationListView(
    LoginRequiredMixin, UserPassesTestMixin, ListView
):  # pylint: disable=too-many-ancestors
    model = User
    paginate_by = 20

    def get_queryset(self):
        # Superusers can use the "all" GET parameter to see all data
        if self.request.GET.get("all", None) is not None:
            if self.request.user.is_superuser and self.request.user.is_staff:
                queryset = User.objects.all()
            else:
                raise PermissionDenied()
        else:
            queryset = User.objects.filter(publish_data=True)

        # Filter by graduation year
        year = get_selected_year(self.request)
        queryset = queryset.filter(graduation_year=year)
        if not self.request.user.graduation_year:
            queryset = queryset.none()

        queryset = queryset.order_by("last_name", "preferred_name").prefetch_related(
            "testscore_set", "decision_set__college"
        )

        self.filters = StudentFilters(self.request.GET, year)
        if not self.filters.is_valid():
            raise Http404()
        queryset = self.filters.apply(queryset)

        search_query = self.request.GET.get("q", None)
        if search_query is not None:
            queryset = queryset.filter(
                Q(  # pylint: disable=unsupported-binary-operation
                    first_name__icontains=search_query
                )
                | Q(last_name__icontains=search_query)
                | Q(nickname__icontains=search_query)
                | Q(biography__icontains=search_query)
            )

        return queryset

    def get_context_data(
        self, *, object_list=None, **kwargs
    ):  # pylint: disable=unused-argument
        context = super().get_context_data(**kwargs)

        context["filters"] = self.filters
        context["active_filter_count"] = sum(
            value is not None and value != "" for value in self.filters.cleaned_data.values()
        )

        search_query = self.request.GET.get("q", None)
        if search_query is not None:
            context["search_query"] = search_query

        # Add graduation year context
        context["selected_year"] = get_selected_year(self.request)

        context["available_years"] = get_available_graduation_years(self.request.user)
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
        year_filter = Q(decision__user__graduation_year=get_selected_year(self.request))
        if not self.request.user.graduation_year:
            return queryset.none()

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

        )

        sort = self.request.GET.get("sort", "applications")
        column = sort.removesuffix("_reverse")
        fields = {
            "name": "name",
            "applications": "count_decisions",
            "attending": "count_attending",
            "admitted": "count_admit",
            "waitlisted": "count_waitlist",
            "denied": "count_deny",
        }
        if column not in fields:
            sort = column = "applications"
        descending = (column != "name") != sort.endswith("_reverse")
        direction = "-" if descending else ""
        return queryset.order_by(direction + fields[column], "name", "pk")

    def get_context_data(
        self, *, object_list=None, **kwargs
    ):  # pylint: disable=unused-argument
        context = super().get_context_data(**kwargs)

        search_query = self.request.GET.get("q", None)
        if search_query is not None:
            context["search_query"] = search_query

        # Add graduation year context
        context["selected_year"] = get_selected_year(self.request)

        context["available_years"] = get_available_graduation_years(self.request.user)
        context["current_academic_year"] = get_current_academic_year()

        colleges = list(context["object_list"])
        decisions = Decision.objects.filter(
            college__in=colleges,
            user__publish_data=True,
            user__graduation_year=context["selected_year"],
            user__GPA__isnull=False,
        ).select_related("user").prefetch_related("user__testscore_set")
        points_by_college = {college.id: [] for college in colleges}
        for decision in decisions:
            for score in decision.user.testscore_set.all():
                if score.exam_type != "SAT_TOTAL" or not 400 <= score.exam_score <= 1600:
                    continue
                gpa = float(decision.user.GPA)
                if not 0 <= gpa <= 5:
                    continue
                status = decision.admission_status
                if "ADMIT" in status:
                    color = "#198754"
                elif "DENY" in status:
                    color = "#dc3545"
                else:
                    color = "#b7791f"
                points_by_college[decision.college_id].append({
                    "x": 50 + (score.exam_score - 400) / 1200 * 500,
                    "y": 230 - gpa / 5 * 200,
                    "gpa": gpa,
                    "sat": score.exam_score,
                    "status": decision.get_admission_status_display(),
                    "color": color,
                })
        for college in colleges:
            college.scatter_points = points_by_college[college.id]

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

        available_years = get_available_graduation_years(self.request.user)
        selected_year = get_selected_year(self.request)

        college_id = self.request.GET.get("college")
        selected_college: Optional[College] = None
        if college_id and college_id.isdigit():
            selected_college = get_object_or_404(College, id=int(college_id))

        points = []
        if selected_college is not None and selected_year:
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
