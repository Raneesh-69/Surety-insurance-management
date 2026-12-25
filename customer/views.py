from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from insurance import models as M
from insurance.forms import QuestionForm
from insurance.views import table, form, dashboard
from . import forms, models

def customer_only(view):
    @login_required(login_url='customerlogin')
    @wraps(view)
    def inner(request, *a, **k):
        c = models.Customer.objects.filter(user=request.user).first()
        return view(request, c, *a, **k) if c else redirect('afterlogin')
    return inner

def customerclick_view(request): return redirect('afterlogin' if request.user.is_authenticated else 'customerlogin')

def customer_signup_view(request):
    u = forms.CustomerUserForm(request.POST or None)
    c = forms.CustomerForm(request.POST or None)
    del c.fields['profile_pic']
    if u.is_valid() and c.is_valid():
        try: validate_password(u.cleaned_data['password'])
        except ValidationError as e: u.add_error('password', e)
        else:
            user = u.save(commit=False); user.set_password(u.cleaned_data['password']); user.save()
            cust = c.save(commit=False); cust.user = user; cust.save()
            Group.objects.get_or_create(name='CUSTOMER')[0].user_set.add(user)
            messages.success(request, 'Account created. Log in to continue.'); return redirect('customerlogin')
    return form(request, 'Create your account', [u, c], 'Sign up')

@customer_only
def customer_dashboard_view(request, c):
    r = M.PolicyRecord.objects.filter(customer=c)
    return dashboard(request, f'Hello, {request.user.first_name}', [
        ('Available policies', M.Policy.objects.count(), '/customer/apply-policy'),
        ('Your applications', r.count(), '/customer/history'),
        ('Your questions', M.Question.objects.filter(customer=c).count(), '/customer/question-history')], r)

@customer_only
def apply_policy_view(request, c):
    taken = set(M.PolicyRecord.objects.filter(customer=c).exclude(status='Disapproved').values_list('Policy_id', flat=True))
    return table(request, 'Apply for a policy', ['Policy','Category','Cover','Premium','Tenure'], [
        ([p.policy_name, p.category, p.sum_assurance, p.premium, p.tenure],
         [] if p.id in taken else [('Apply', f'/customer/apply/{p.id}', True)])
        for p in M.Policy.objects.select_related('category')])

@customer_only
@require_POST
def apply_view(request, c, pk):
    p = get_object_or_404(M.Policy, id=pk)
    if not M.PolicyRecord.objects.filter(customer=c, Policy=p).exclude(status='Disapproved').exists():
        M.PolicyRecord.objects.create(customer=c, Policy=p); messages.success(request, 'Application sent.')
    return redirect('history')

@customer_only
def history_view(request, c):
    return table(request, 'Your applications', ['Policy','Date','Status'], [
        ([r.Policy.policy_name, r.creation_date, r.status], [])
        for r in M.PolicyRecord.objects.filter(customer=c).select_related('Policy')])

@customer_only
def ask_question_view(request, c):
    f = QuestionForm(request.POST or None)
    if f.is_valid():
        q = f.save(commit=False); q.customer = c; q.save(); return redirect('question-history')
    return form(request, 'Ask a question', [f], 'Send question')

@customer_only
def question_history_view(request, c):
    return table(request, 'Your questions', ['Question','Reply','Date'], [
        ([q.description, q.admin_comment, q.asked_date], []) for q in M.Question.objects.filter(customer=c)], '/customer/ask-question')
