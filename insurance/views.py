from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User, Group
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Count
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from customer.models import Customer
from customer import forms as CF
from . import forms, models as M

def is_customer(u): return u.groups.filter(name='CUSTOMER').exists()

def admin_only(view):
    @login_required(login_url='adminlogin')
    @wraps(view)
    def inner(request, *a, **k):
        if not request.user.is_staff: return redirect('afterlogin')
        return view(request, *a, **k)
    return inner

def table(request, title, heads, rows, add=None):
    return render(request, 'table.html', dict(title=title, heads=heads, rows=rows, add=add))

def form(request, title, fs, button='Save', intro=''):
    return render(request, 'form.html', dict(title=title, forms=fs, button=button, intro=intro))

def edit(request, cls, title, to, obj=None):
    f = cls(request.POST or None, instance=obj)
    if f.is_valid():
        o = f.save(commit=False)
        if 'category' in f.cleaned_data: o.category = f.cleaned_data['category']
        o.save(); messages.success(request, 'Saved.'); return redirect(to)
    if obj and 'category' in f.fields: f.initial['category'] = obj.category_id
    return form(request, title, [f])

def home_view(request):
    if request.user.is_authenticated: return redirect('afterlogin')
    return render(request, 'home.html', {'policies': M.Policy.objects.select_related('category')[:6]})

@login_required(login_url='adminlogin')
def afterlogin_view(request):
    if is_customer(request.user): return redirect('customer-dashboard')
    if request.user.is_staff: return redirect('admin-dashboard')
    return redirect('/')

def dashboard(request, title, stats, records):
    c = dict(records.values_list('status').annotate(n=Count('id')))
    total = sum(c.values()) or 1
    bars = [(s, c.get(s, 0), round(c.get(s, 0)*100/total)) for s in ('Approved','Pending','Disapproved')]
    return render(request, 'dashboard.html', dict(title=title, stats=stats, bars=bars))

@admin_only
def admin_dashboard_view(request):
    return dashboard(request, 'Overview', [
        ('Customers', Customer.objects.count(), '/admin-view-customer'),
        ('Policies', M.Policy.objects.count(), '/admin-view-policy'),
        ('Categories', M.Category.objects.count(), '/admin-view-category'),
        ('Applications', M.PolicyRecord.objects.count(), '/admin-view-policy-holder'),
        ('Questions', M.Question.objects.count(), '/admin-question')], M.PolicyRecord.objects)

@admin_only
def admin_view_customer_view(request):
    return table(request, 'Customers', ['Name','Mobile','Address'], [
        ([c.get_name, c.mobile, c.address], [('Edit', f'/update-customer/{c.id}', False), ('Delete', f'/delete-customer/{c.id}', True)])
        for c in Customer.objects.select_related('user')])

@admin_only
def update_customer_view(request, pk):
    c = get_object_or_404(Customer, id=pk)
    u = CF.CustomerUserForm(request.POST or None, instance=c.user)
    f = CF.CustomerForm(request.POST or None, instance=c)
    u.fields['password'].required = False
    u.fields['password'].help_text = 'Leave blank to keep the current password.'
    old = c.user.password
    if u.is_valid() and f.is_valid():
        user = u.save(commit=False)
        new = u.cleaned_data['password']
        if new: user.set_password(new)
        else: user.password = old
        user.save(); f.save(); return redirect('admin-view-customer')
    return form(request, 'Edit customer', [u, f])

def remove(model, to):
    @admin_only
    @require_POST
    def view(request, pk):
        o = get_object_or_404(model, id=pk)
        (o.user if model is Customer else o).delete()
        messages.success(request, 'Deleted.'); return redirect(to)
    return view

delete_customer_view = remove(Customer, 'admin-view-customer')
delete_category_view = remove(M.Category, 'admin-view-category')
delete_policy_view = remove(M.Policy, 'admin-view-policy')

@admin_only
def admin_view_category_view(request):
    return table(request, 'Categories', ['Category','Updated'], [
        ([c.category_name, c.creation_date], [('Edit', f'/update-category/{c.id}', False), ('Delete', f'/delete-category/{c.id}', True)])
        for c in M.Category.objects.all()], '/admin-add-category')

@admin_only
def admin_view_policy_view(request):
    return table(request, 'Policies', ['Policy','Category','Cover','Premium','Tenure'], [
        ([p.policy_name, p.category, p.sum_assurance, p.premium, p.tenure], [('Edit', f'/update-policy/{p.id}', False), ('Delete', f'/delete-policy/{p.id}', True)])
        for p in M.Policy.objects.select_related('category')], '/admin-add-policy')

admin_category_view = admin_update_category_view = admin_delete_category_view = admin_view_category_view
admin_policy_view = admin_update_policy_view = admin_delete_policy_view = admin_view_policy_view

@admin_only
def admin_add_category_view(request): return edit(request, forms.CategoryForm, 'Add category', 'admin-view-category')
@admin_only
def update_category_view(request, pk): return edit(request, forms.CategoryForm, 'Edit category', 'admin-view-category', get_object_or_404(M.Category, id=pk))
@admin_only
def admin_add_policy_view(request): return edit(request, forms.PolicyForm, 'Add policy', 'admin-view-policy')
@admin_only
def update_policy_view(request, pk): return edit(request, forms.PolicyForm, 'Edit policy', 'admin-view-policy', get_object_or_404(M.Policy, id=pk))

def holders(title, status=None):
    @admin_only
    def view(request):
        q = M.PolicyRecord.objects.select_related('customer__user','Policy')
        if status: q = q.filter(status=status)
        return table(request, title, ['Customer','Policy','Date','Status'], [
            ([r.customer.get_name, r.Policy.policy_name, r.creation_date, r.status],
             [('Approve', f'/approve-request/{r.id}', True), ('Reject', f'/reject-request/{r.id}', True)] if r.status == 'Pending' else [])
            for r in q])
    return view

admin_view_policy_holder_view = holders('Applications')
admin_view_approved_policy_holder_view = holders('Approved', 'Approved')
admin_view_disapproved_policy_holder_view = holders('Rejected', 'Disapproved')
admin_view_waiting_policy_holder_view = holders('Pending', 'Pending')

def decide(status):
    @admin_only
    @require_POST
    def view(request, pk):
        r = get_object_or_404(M.PolicyRecord, id=pk); r.status = status; r.save()
        messages.success(request, 'Application updated.'); return redirect('admin-view-policy-holder')
    return view

approve_request_view = decide('Approved')
disapprove_request_view = decide('Disapproved')

@admin_only
def admin_question_view(request):
    return table(request, 'Questions', ['Customer','Question','Reply'], [
        ([q.customer.get_name, q.description, q.admin_comment], [('Reply', f'/update-question/{q.id}', False)])
        for q in M.Question.objects.select_related('customer__user')])

@admin_only
def update_question_view(request, pk):
    q = get_object_or_404(M.Question, id=pk)
    if request.method == 'POST' and request.POST.get('admin_comment'):
        q.admin_comment = request.POST['admin_comment'][:200]; q.save(); return redirect('admin-question')
    return render(request, 'form.html', {'title':'Reply', 'intro':q.description, 'button':'Send reply', 'reply':True})

def aboutus_view(request):
    return form(request, 'About', [], None, 'An insurance management system built with Django: customers apply for policies, administrators review them.')

def contactus_view(request):
    f = forms.ContactusForm(request.POST or None)
    if f.is_valid():
        d = f.cleaned_data
        try:
            send_mail(f"{d['Name']} <{d['Email']}>", d['Message'], settings.EMAIL_HOST_USER, settings.EMAIL_RECEIVING_USER)
            messages.success(request, 'Message sent.')
        except Exception:
            messages.error(request, 'The message could not be sent. Try again later.')
        return redirect('/contactus')
    return form(request, 'Contact us', [f], 'Send message')
