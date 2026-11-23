"""Tests for utility functions."""

from e621_downloader.utils import (
    format_folder_name,
    format_tags_list,
    format_upload_tag_string,
    parse_tags_from_list,
)


class TestFormatFolderName:
    def test_simple(self):
        assert format_folder_name("kate_fox") == "kate_fox"

    def test_spaces(self):
        assert format_folder_name("kate fox") == "kate_fox"

    def test_special_chars(self):
        assert format_folder_name('kate"fox') == "katefox"

    def test_empty(self):
        assert format_folder_name("") == "untitled"

    def test_whitespace_only(self):
        assert format_folder_name("   ") == "untitled"


class TestFormatTagsList:
    def test_artist_prefix(self):
        tags = {"artist": ["artist1", "artist2"], "general": ["tag1"], "copyright": [], "character": [], "species": []}
        result = format_tags_list(tags)
        assert "artist:artist1" in result
        assert "artist:artist2" in result
        assert "tag1" in result

    def test_no_prefix_for_general(self):
        tags = {"general": ["fox", "kate"], "artist": [], "copyright": [], "character": [], "species": []}
        result = format_tags_list(tags)
        assert "fox" in result
        assert "kate" in result

    def test_all_categories(self):
        tags = {
            "artist": ["a1"],
            "copyright": ["c1"],
            "character": ["ch1"],
            "species": ["s1"],
            "general": ["g1"],
            "meta": ["m1"],
            "lore": ["l1"],
        }
        result = format_tags_list(tags)
        assert "artist:a1" in result
        assert "copyright:c1" in result
        assert "character:ch1" in result
        assert "species:s1" in result
        assert "g1" in result
        assert "m1" in result
        assert "l1" in result

    def test_empty(self):
        assert format_tags_list({}) == []


class TestFormatUploadTagString:
    def test_space_separated(self):
        tags = {"artist": ["a1"], "general": ["g1"]}
        result = format_upload_tag_string(tags)
        assert result == "artist:a1 g1"

    def test_empty(self):
        assert format_upload_tag_string({}) == ""


class TestParseTagsFromList:
    def test_with_prefixes(self):
        tags_list = ["artist:a1", "character:ch1", "g1", "meta:m1"]
        result = parse_tags_from_list(tags_list)
        assert result["artist"] == ["a1"]
        assert result["character"] == ["ch1"]
        assert result["general"] == ["g1"]
        assert result["meta"] == ["m1"]

    def test_roundtrip(self):
        original = {"artist": ["a1"], "general": ["g1", "g2"]}
        formatted = format_tags_list(original)
        parsed = parse_tags_from_list(formatted)
        assert parsed["artist"] == ["a1"]
        assert set(parsed["general"]) == {"g1", "g2"}
