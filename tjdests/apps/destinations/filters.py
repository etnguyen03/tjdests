from django import forms
from django.db.models import Count, Exists, OuterRef, Q

from .models import College, Decision, TestScore


class StudentFilters(forms.Form):
    college = forms.ModelChoiceField(
        queryset=College.objects.none(), empty_label="Any college", required=False
    )
    decision_type = forms.ChoiceField(
        choices=[("", "Any round"), *Decision.DECISION_TYPE_CHOICES], required=False
    )
    admission_type = forms.ChoiceField(
        choices=[("", "Any outcome"), ("attending", "Attending"), *Decision.ADMIT_TYPE_CHOICES],
        required=False,
    )

    def __init__(self, data, year):
        super().__init__(data)
        published = Q(decision__user__graduation_year=year, decision__user__publish_data=True)
        self.fields["college"].queryset = (
            College.objects.annotate(popularity=Count("decision", filter=published))
            .order_by("-popularity", "name", "pk")
        )
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-select"
        for key, label, minimum, maximum, field_type in (
            ("gpa", "GPA", 0, None, forms.DecimalField),
            ("sat", "SAT total", 400, 1600, forms.IntegerField),
            ("act", "ACT composite", 1, 36, forms.IntegerField),
        ):
            for bound in ("min", "max"):
                self.fields[f"{key}_{bound}"] = field_type(
                    label=f"{label} {bound}", required=False, min_value=minimum,
                    max_value=maximum,
                    widget=forms.NumberInput(attrs={
                        "class": "form-control", "placeholder": bound.title(),
                        "step": "any" if key == "gpa" else "1",
                    }),
                )

    def apply(self, queryset):
        values = self.cleaned_data
        decisions = Decision.objects.filter(user_id=OuterRef("pk"))
        if values.get("college"):
            decisions = decisions.filter(college=values["college"])
        if values.get("decision_type"):
            decisions = decisions.filter(decision_type=values["decision_type"])
        outcome = values.get("admission_type")
        if outcome == "attending":
            decisions = decisions.filter(attending_college=OuterRef("pk"))
        elif outcome:
            decisions = decisions.filter(admission_status=outcome)
        if any(values.get(key) for key in ("college", "decision_type", "admission_type")):
            queryset = queryset.filter(Exists(decisions))

        for key, exam_type in (("gpa", None), ("sat", TestScore.SAT_TOTAL), ("act", TestScore.ACT_COMP)):
            bounds = {
                lookup: values[f"{key}_{bound}"]
                for bound, lookup in (("min", "gte"), ("max", "lte"))
                if values.get(f"{key}_{bound}") is not None
            }
            if not bounds:
                continue
            if exam_type:
                scores = TestScore.objects.filter(user_id=OuterRef("pk"), exam_type=exam_type)
                queryset = queryset.filter(Exists(scores.filter(
                    **{f"exam_score__{lookup}": value for lookup, value in bounds.items()}
                )))
            else:
                queryset = queryset.filter(
                    **{f"GPA__{lookup}": value for lookup, value in bounds.items()}
                )
        return queryset
