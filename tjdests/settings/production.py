"""Production settings for the Director deployment."""

import os
from urllib.parse import unquote, urlparse

from dotenv import load_dotenv

from . import *  # noqa: F403

load_dotenv('/site/private/tjdests.env')

DEBUG = False
SECRET_KEY = os.environ['DJANGO_SECRET_KEY']
ALLOWED_HOSTS = [
    'destinations.sites.tjhsst.edu',
    'tjdestinations.sites.tjhsst.edu',
]
CSRF_TRUSTED_ORIGINS = [f'https://{host}' for host in ALLOWED_HOSTS]
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SOCIAL_AUTH_REDIRECT_IS_HTTPS = True
SOCIAL_AUTH_ION_KEY = os.environ['CLIENT_ID']
SOCIAL_AUTH_ION_SECRET = os.environ['SECRET']
BRANDING_NAME = 'TJ Destinations'

database_url = urlparse(os.environ['DIRECTOR_DATABASE_URL'])
if database_url.scheme not in ('postgres', 'postgresql'):
    raise ValueError('Director must provide a PostgreSQL database URL')
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': unquote(database_url.path.lstrip('/')),
        'USER': unquote(database_url.username or ''),
        'PASSWORD': unquote(database_url.password or ''),
        'HOST': database_url.hostname,
        'PORT': database_url.port or 5432,
    }
}
