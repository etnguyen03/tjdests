from typing import Any, Dict

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, UpdateView

from tjdests.apps.authentication.decorators import require_accept_tos
from tjdests.apps.destinations.models import Decision, TestScore
from tjdests.apps.destinations.templatetags.markdown import convert_markdown

from .forms import DecisionForm, ProfilePublishForm, TestScoreForm


@login_required
@require_accept_tos
def profile_view(request: HttpRequest):
    # mypy is annoying.
    test_scores = TestScore.objects.filter(user=request.user)  # type: ignore
    decisions = Decision.objects.filter(user=request.user)  # type: ignore

    # A POST request would mean that the user is saving their profile publication status
    if request.method == "POST":
        if not request.user.can_update_profile:
            raise PermissionDenied()
        profile_form = ProfilePublishForm(request.POST, instance=request.user)
        if profile_form.is_valid():
            profile_form.save()

            messages.success(request, "Your preferences have been changed.")
    else:
        profile_form = ProfilePublishForm(instance=request.user)

    context = {
        "test_scores_list": test_scores,
        "decisions_list": decisions,
        "profile_form": profile_form,
    }
    if not request.user.can_update_profile:
        context.update(
            draft_decision_form=DecisionForm(auto_id="draft_%s", request=request),
            draft_score_form=TestScoreForm(auto_id="draft_%s"),
        )

    return render(request, "profile/profile.html", context=context)


class ProfilePasswordChangeView(
    LoginRequiredMixin, SuccessMessageMixin, PasswordChangeView
):
    template_name = "profile/password_change.html"
    success_url = reverse_lazy("profile:index")
    success_message = "Your password has been changed."


@login_required
@require_accept_tos
@require_POST
def biography_preview(request: HttpRequest):
    if not request.user.can_update_profile:
        raise PermissionDenied()
    return HttpResponse(convert_markdown(request.POST.get("biography", "")[:1500]))


class TestScoreCreateView(
    LoginRequiredMixin, SuccessMessageMixin, UserPassesTestMixin, CreateView
):
    model = TestScore
    form_class = TestScoreForm
    template_name = "profile/testscore_form.html"
    success_message = "Test score created successfully."

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)

    def test_func(self):
        assert self.request.user.is_authenticated
        return self.request.user.can_update_profile and self.request.user.accepted_terms

    def get_success_url(self):
        return reverse("profile:index")


class TestScoreUpdateView(
    LoginRequiredMixin, SuccessMessageMixin, UserPassesTestMixin, UpdateView
):
    model = TestScore
    form_class = TestScoreForm
    template_name = "profile/testscore_form.html"
    success_message = "Test score updated successfully."

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)

    def get_queryset(self):
        assert self.request.user.is_authenticated
        owner = self.request.user
        return self.model.objects.filter(user=owner)

    def test_func(self):
        assert self.request.user.is_authenticated
        return self.request.user.can_update_profile and self.request.user.accepted_terms

    def get_success_url(self):
        return reverse("profile:index")


class TestScoreDeleteView(
    LoginRequiredMixin, SuccessMessageMixin, UserPassesTestMixin, DeleteView
):
    object: TestScore
    model = TestScore
    template_name = "profile/testscore_delete.html"
    success_message = "Test score deleted successfully."

    def get_queryset(self):
        assert self.request.user.is_authenticated
        owner = self.request.user
        return self.model.objects.filter(user=owner)

    def test_func(self):
        assert self.request.user.is_authenticated
        return self.request.user.can_update_profile and self.request.user.accepted_terms

    def get_success_url(self):
        return reverse("profile:index")


class DecisionCreateView(
    LoginRequiredMixin, SuccessMessageMixin, UserPassesTestMixin, CreateView
):
    model = Decision
    form_class = DecisionForm
    template_name = "profile/decision_form.html"
    success_message = "Decision created successfully."

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)

    def get_form_kwargs(self) -> Dict[str, Any]:
        form_kwargs = super().get_form_kwargs()
        form_kwargs["request"] = self.request
        return form_kwargs

    def test_func(self):
        assert self.request.user.is_authenticated
        return self.request.user.can_update_profile and self.request.user.accepted_terms

    def get_success_url(self):
        if "add_another" in self.request.POST:
            return reverse("profile:decision_add")
        return reverse("profile:index")


class DecisionUpdateView(
    LoginRequiredMixin, SuccessMessageMixin, UserPassesTestMixin, UpdateView
):
    model = Decision
    form_class = DecisionForm
    template_name = "profile/decision_form.html"
    success_message = "Decision created successfully."

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)

    def get_form_kwargs(self) -> Dict[str, Any]:
        form_kwargs = super().get_form_kwargs()
        form_kwargs["request"] = self.request
        form_kwargs["edit"] = True
        return form_kwargs

    def get_queryset(self):
        assert self.request.user.is_authenticated
        owner = self.request.user
        return self.model.objects.filter(user=owner)

    def test_func(self):
        assert self.request.user.is_authenticated
        return self.request.user.can_update_profile and self.request.user.accepted_terms

    def get_success_url(self):
        return reverse("profile:index")


class DecisionDeleteView(
    LoginRequiredMixin, SuccessMessageMixin, UserPassesTestMixin, DeleteView
):
    object: Decision
    model = Decision
    template_name = "profile/decision_delete.html"
    success_message = "Decision deleted successfully."

    def get_queryset(self):
        assert self.request.user.is_authenticated
        owner = self.request.user
        return self.model.objects.filter(user=owner)

    def test_func(self):
        assert self.request.user.is_authenticated
        return self.request.user.can_update_profile and self.request.user.accepted_terms

    def get_success_url(self):
        return reverse("profile:index")
