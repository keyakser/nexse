from django.contrib import admin

from nexse.prompts.models import Concept, PictureAsset, Prompt, PromptSet


class PromptInline(admin.TabularInline):
    model = Prompt
    extra = 0
    fields = ["position", "code", "type", "text", "concept"]


@admin.register(PromptSet)
class PromptSetAdmin(admin.ModelAdmin):
    list_display = ["variety", "version", "status", "imported_at"]
    inlines = [PromptInline]


admin.site.register(Concept)
admin.site.register(PictureAsset)
