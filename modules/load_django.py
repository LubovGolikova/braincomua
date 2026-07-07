import sys
import os
import django

# path to the Django project folder (next to the modules folder),
# computed from this file location so it works both locally and in Docker
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'braincomua_project'))
os.environ['DJANGO_SETTINGS_MODULE'] = 'braincomua_project.settings'
django.setup()
