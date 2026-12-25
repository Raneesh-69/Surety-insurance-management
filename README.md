# Surety: insurance management system
Django 5.2 app with customer and admin roles: policy catalogue, applications with approval, support questions.

## Run locally
    pip install -r requirements.txt
    export DEBUG=1
    python manage.py migrate && python manage.py createsuperuser
    python manage.py runserver

## Deploy on Render
Push this folder to GitHub, then on Render choose New > Blueprint and pick the repository.
Create the admin with `createsuperuser`, run from your computer with DEBUG=1 and DATABASE_URL set to the database's external URL.
Optional email settings: EMAIL_USER, EMAIL_PASSWORD, EMAIL_TO.

## Resume bullets
- Upgraded a Django insurance app to 5.2 with role-based access control and CSRF-protected actions.
- Rebuilt the responsive UI on shared templates without a CSS framework.
- Added an end-to-end test of the signup, application and approval flow, and a Render deployment blueprint.
