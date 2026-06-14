import pathlib

import pytest
from mkdocs.structure.files import File, Files

from mkdocs_literate_nav import exceptions, parser, plugin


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


# https://github.com/oprypin/mkdocs-gen-files/blob/71a4825d5c/mkdocs_gen_files/editor.py#L16
def file_sort_key(f: File):
    parts = pathlib.PurePath(f.src_path).parts
    return tuple(
        chr(f.name != "index" if i == len(parts) - 1 else 2) + p for i, p in enumerate(parts)
    )


def test_fragment_href_not_treated_as_page_path(tmp_path):
    src_dir = tmp_path / "src"
    dest_dir = tmp_path / "dest"
    src_dir.mkdir()
    dest_dir.mkdir()

    for fn in ("index.md", "guide.md"):
        (src_dir / fn).write_text("")

    files = Files([
        File(fn, str(src_dir), str(dest_dir), use_directory_urls=False)
        for fn in ("index.md", "guide.md")
    ])

    globber = plugin.MkDocsGlobber(files)
    nav_parser = parser.NavParser(lambda _: None, globber)

    result = nav_parser.resolve_yaml_nav([
        {"Intro": "#intro"},
        {"Setup": "guide.md#setup"},
        {"Home": "index.md"},
    ])

    # Fragment-only href preserved as-is
    assert result[0] == {"Intro": "#intro"}
    # Page+fragment href: path resolved, fragment preserved
    assert result[1] == {"Setup": "guide.md#setup"}
    # Normal path still works
    assert result[2] == {"Home": "index.md"}

    # Pure fragment must NOT appear in seen_items
    assert "#intro" not in nav_parser.seen_items
    # Path part of page+fragment IS tracked (without fragment)
    assert "guide.md" in nav_parser.seen_items
