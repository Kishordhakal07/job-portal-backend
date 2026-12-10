from .dev import *

# Fast, insecure hasher: tests create many users and real hashing is slow on purpose
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

# Emails go to an in-memory list instead of Gmail
MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}

# Uploads stay in memory instead of Cloudinary
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}