from django.contrib.auth.models import User
from django.test import TestCase
from customer.models import Customer
from .models import Category, Policy, PolicyRecord

class Flow(TestCase):
    def test_signup_apply_approve(self):
        p = Policy.objects.create(category=Category.objects.create(category_name='Life'), policy_name='Term', sum_assurance=1000, premium=10, tenure=5)
        for url in ('/', '/aboutus', '/contactus', '/adminlogin', '/customer/customerlogin', '/customer/customersignup'):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get('/admin-view-category').status_code, 302)
        self.client.post('/customer/customersignup', dict(first_name='A', last_name='B', username='ab', password='Zx9!longpass', address='x', mobile='1'))
        self.client.login(username='ab', password='Zx9!longpass')
        self.assertEqual(self.client.get('/admin-dashboard').status_code, 302)
        for _ in range(2): self.client.post(f'/customer/apply/{p.id}')
        self.assertEqual(PolicyRecord.objects.count(), 1)
        for url in ('customer-dashboard', 'apply-policy', 'history', 'ask-question', 'question-history'):
            self.assertEqual(self.client.get('/customer/' + url).status_code, 200, url)
        User.objects.create_superuser('boss', 'b@x.com', 'pw'); self.client.login(username='boss', password='pw')
        for url in ('dashboard', 'view-customer', 'view-category', 'view-policy', 'view-policy-holder', 'question', 'add-policy'):
            self.assertEqual(self.client.get('/admin-' + url).status_code, 200, url)
        r = PolicyRecord.objects.get()
        self.assertEqual(self.client.get(f'/approve-request/{r.id}').status_code, 405)
        self.client.post(f'/approve-request/{r.id}'); r.refresh_from_db()
        self.assertEqual(r.status, 'Approved')
        self.assertEqual(self.client.get(f'/update-policy/{p.id}').status_code, 200)
        self.assertEqual(self.client.get(f'/update-customer/{Customer.objects.get().id}').status_code, 200)
