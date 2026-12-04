import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "techgear_web.settings")
application = get_wsgi_application()

# Alias requerido por el runtime Python de Vercel
app = application
