import tempfile
from pathlib import Path

from django import forms
from django.contrib import admin, messages
from django.shortcuts import redirect, render
from django.urls import path

from nexse.core.admin_audit import AuditedAdmin, log
from nexse.prompts.importer import PromptImportError, activate_set, import_prompt_set
from nexse.prompts.models import Concept, FreeSpeechTopic, PictureAsset, Prompt, PromptSet


class ImportForm(forms.Form):
    file = forms.FileField(help_text="Prompt set as YAML or CSV (see prompts/README.md)")
    activate = forms.BooleanField(required=False, help_text="Make this the active set for its variety")


class PromptInline(admin.TabularInline):
    model = Prompt
    extra = 0
    fields = ["position", "code", "type", "text", "concept", "tags"]
    can_delete = False

    def has_change_permission(self, request, obj=None):  # type: ignore[no-untyped-def]
        # Imported sets are immutable: changes mean a new version.
        return obj is not None and obj.status == PromptSet.Status.DRAFT and not obj.source_checksum_sha256

    def has_add_permission(self, request, obj=None):  # type: ignore[no-untyped-def]
        return self.has_change_permission(request, obj)


@admin.register(PromptSet)
class PromptSetAdmin(AuditedAdmin, admin.ModelAdmin):
    list_display = ["variety", "version", "status", "prompt_count", "imported_at"]
    list_filter = ["variety", "status"]
    readonly_fields = ["source_file", "source_checksum_sha256", "imported_at", "status"]
    inlines = [PromptInline]
    actions = ["activate", "retire"]
    change_list_template = "admin/prompts/promptset/change_list.html"

    @admin.display(description="Prompts")
    def prompt_count(self, obj):  # type: ignore[no-untyped-def]
        return obj.prompts.count()

    def get_urls(self):  # type: ignore[no-untyped-def]
        return [
            path("import/", self.admin_site.admin_view(self.import_view), name="prompts_import")
        ] + super().get_urls()

    def import_view(self, request):  # type: ignore[no-untyped-def]
        form = ImportForm(request.POST or None, request.FILES or None)
        if request.method == "POST" and form.is_valid():
            up = form.cleaned_data["file"]
            suffix = Path(up.name).suffix.lower()
            if suffix not in (".yaml", ".yml", ".csv"):
                form.add_error("file", "Use a .yaml, .yml or .csv file.")
            else:
                with tempfile.TemporaryDirectory() as d:
                    p = Path(d) / Path(up.name).name
                    p.write_bytes(up.read())
                    try:
                        pset = import_prompt_set(p, activate=form.cleaned_data["activate"])
                    except PromptImportError as e:
                        form.add_error("file", str(e))
                    else:
                        log(request, "prompts.import", pset, activated=form.cleaned_data["activate"])
                        self.message_user(request, f"Imported {pset} ({pset.prompts.count()} prompts).")
                        return redirect("admin:prompts_promptset_change", pset.pk)
        ctx = {**self.admin_site.each_context(request), "form": form, "title": "Import prompt set"}
        return render(request, "admin/prompts/import.html", ctx)

    @admin.action(description="Activate selected set (retires the previous one)")
    def activate(self, request, queryset):  # type: ignore[no-untyped-def]
        for pset in queryset:
            activate_set(pset)
            log(request, "prompts.activate", pset)
        self.message_user(request, "Activated.", messages.SUCCESS)

    @admin.action(description="Retire selected sets")
    def retire(self, request, queryset):  # type: ignore[no-untyped-def]
        for pset in queryset:
            log(request, "prompts.retire", pset)
        queryset.update(status=PromptSet.Status.RETIRED)


@admin.register(Concept)
class ConceptAdmin(AuditedAdmin, admin.ModelAdmin):
    search_fields = ["code"]


@admin.register(PictureAsset)
class PictureAssetAdmin(AuditedAdmin, admin.ModelAdmin):
    pass


@admin.register(FreeSpeechTopic)
class FreeSpeechTopicAdmin(AuditedAdmin, admin.ModelAdmin):
    pass
