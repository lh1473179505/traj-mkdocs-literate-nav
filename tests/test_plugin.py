import pathlib

import pytest
from mkdocs.structure.files import File, Files

from mkdocs_literate_nav import exceptions, plugin


@pytest.mark.golden_test("nav/**/*.yml")
def test_nav(tmp_path_factory, golden):
    src_dir, dest_dir = map(tmp_path_factory.mktemp, ["src", "dest"])

    files = []
    for fn, content in (golden.get("files") or {}).items():
        path = src_dir / fn
        path.parent.mkdir(parents=True, exist_ok=True)
        if content is not None:
            path.write_text(content, encoding="utf-8")
        files.append(File(fn, src_dir, dest_dir, use_directory_urls=len(golden.path.name) % 2))
    assert [f.src_path for f in sorted(files, key=file_sort_key)] == [f.src_path for f in files]
    files = Files(files)

    output = None
    with golden.may_raise(exceptions.LiterateNavError):
        with golden.capture_logs("mkdocs.plugins.mkdocs_literate_nav"):
            output = plugin.resolve_directories_in_nav(
                golden.get("nav"),
                files,
                nav_file_name=golden.get("nav_file_name") or "SUMMARY.md",
                implicit_index=golden.get("implicit_index"),
            )
    assert output == golden.out.get("output")


def test_wildcard_fallback_resolves_relative_path(tmp_path_factory):
    """When a wildcard has no matches, its fallback string must be resolved via
    _resolve_string_item so that relative paths are normalised against the current root.

    The markdown parser stores the raw glob token (e.g. "nonexistent/*.md") as the
    Wildcard's fallback.  Without the fix this raw string is emitted verbatim;
    with the fix it is joined with the active root ("docs") and normalised to
    "docs/nonexistent/*.md".
    """
    src_dir, dest_dir = map(tmp_path_factory.mktemp, ["src", "dest"])

    files = []
    for fn, content in {
        "docs/SUMMARY.md": "- nonexistent/*.md\n",
        "docs/index.md": "",
    }.items():
        path = src_dir / fn
        path.parent.mkdir(parents=True, exist_ok=True)
        if content is not None:
            path.write_text(content, encoding="utf-8")
        files.append(File(fn, src_dir, dest_dir, use_directory_urls=False))
    files = Files(files)

    # docs/SUMMARY.md is discovered via get_nav_for_dir("docs") during recursive
    # resolution of the [Section](docs/) directory wildcard.  The bare wildcard
    # "nonexistent/*.md" has no matches, so its fallback fires.
    output = plugin.resolve_directories_in_nav(
        [{"Section": "docs/"}],
        files,
        nav_file_name="SUMMARY.md",
        implicit_index=False,
    )

    # Without the fix the fallback is the raw string "nonexistent/*.md";
    # with the fix it is normalised against root "docs" → "docs/nonexistent/*.md".
    assert output == [{"Section": ["docs/nonexistent/*.md"]}]


# https://github.com/oprypin/mkdocs-gen-files/blob/71a4825d5c/mkdocs_gen_files/editor.py#L16
def file_sort_key(f: File):
    parts = pathlib.PurePath(f.src_path).parts
    return tuple(
        chr(f.name != "index" if i == len(parts) - 1 else 2) + p for i, p in enumerate(parts)
    )
