# --- Example -------------------------------------------------------------------
# admin.site.register([ModelExample, OtherModel])          # shows them in /admin/
# -------------------------------------------------------------------------------
from django.contrib import admin
from .models import Concept, Conversation, Message, Record

admin.site.register([Concept, Conversation, Message, Record])