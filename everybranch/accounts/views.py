from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_http_methods

from everybranch.audit.models import Category
from everybranch.audit.services import record
from everybranch.policy import ROLE_DESCRIPTIONS
from everybranch.policy.decorators import require_signed_in

from .forms import AccountDetailsForm, SignInForm


class SignInView(auth_views.LoginView):
    template_name = "accounts/sign_in.html"
    authentication_form = SignInForm
    redirect_authenticated_user = True


class SignOutView(auth_views.LogoutView):
    pass


class PasswordResetView(auth_views.PasswordResetView):
    template_name = "accounts/password_reset_form.html"
    email_template_name = "accounts/emails/password_reset.txt"
    subject_template_name = "accounts/emails/password_reset_subject.txt"
    success_url = reverse_lazy("accounts:password_reset_done")


class PasswordResetDoneView(auth_views.PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class PasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    success_url = reverse_lazy("accounts:password_reset_complete")

    def form_valid(self, form):
        response = super().form_valid(form)
        record(
            actor=None,
            category=Category.ACCOUNT,
            action="account.password_reset",
            entity=form.user,
            summary=f"{form.user.display_name} reset their password using an emailed link",
        )
        return response


class PasswordResetCompleteView(auth_views.PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"


class PasswordChangeView(auth_views.PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("accounts:settings")

    def form_valid(self, form):
        response = super().form_valid(form)
        record(
            actor=self.request.user,
            category=Category.ACCOUNT,
            action="account.password_changed",
            entity=self.request.user,
            summary=f"{self.request.user.display_name} changed their password",
        )
        messages.success(self.request, "Your password has been changed.")
        return response


@require_signed_in
@require_http_methods(["GET", "POST"])
def account_settings(request):
    form = AccountDetailsForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your details have been saved.")
        return redirect("accounts:settings")
    roles = [
        {"name": role.get_role_display(), "description": ROLE_DESCRIPTIONS.get(role.role, "")}
        for role in request.user.roles.order_by("role")
    ]
    return render(request, "accounts/settings.html", {"form": form, "roles": roles})
