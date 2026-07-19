# tests/core/test_utils.py
import pytest #type:ignore
from core.utils import slugify, generate_filename 


class TestSlugify:
    def test_basic_title(self):
        assert slugify("My First Note") == "my-first-note"

    def test_special_characters(self):
        assert slugify("Hello! @World#") == "hello-world"

    def test_already_slug(self):
        assert slugify("already-slug") == "already-slug"

    def test_empty_string(self):
        assert slugify("") == ""

    def test_unicode(self):
        # if you support Arabic/French accents
        result = slugify("Café Résumé")
        assert " " not in result


class TestGenerateFilename:
    def test_valid_from(self):
        content = "this-is-a-markdown-file"
        assert generate_filename(content) == "this-is-a-markdown-file.md"

    def test_invalid_form(self):
        content = ""
        assert generate_filename(content) == ".md"


        