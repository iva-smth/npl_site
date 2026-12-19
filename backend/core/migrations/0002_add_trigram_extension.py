# backend/core/migrations/0002_add_trigram_extension.py
from django.contrib.postgres.operations import TrigramExtension
from django.db import migrations

class Migration(migrations.Migration):
    dependencies = [
        ('core', '0001_initial'),
    ]
    
    operations = [
        TrigramExtension(),  # CREATE EXTENSION IF NOT EXISTS pg_trgm
    ]