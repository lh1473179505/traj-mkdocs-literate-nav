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


def test_fragment_href_not_treated_as_page_path(tmp_path_factory):
    from mkdocs_literate_nav.parser import NavParser

    src_dir, dest_dir = map(tmp_path_factory.mktemp, ["src", "dest"])
    (src_dir / "guide.md").write_text("# Guide", encoding="utf-8")

    files = Files([
        File("guide.md", src_dir, dest_dir, use_directory_urls=False),
    ])
    globber = plugin.MkDocsGlobber(files)

    nav_parser = NavParser(
        get_nav_for_dir=lambda path: None,
        globber=globber,
    )

    # Pure fragment link: should be returned as-is, not added to seen_items.
    result = nav_parser._resolve_string_item(".", "#intro")
    assert result == "#intro"
    assert not any("#intro" in item for item in nav_parser.seen_items)

    # Page path with fragment: path part resolved, fragment preserved.
    result = nav_parser._resolve_string_item(".", "guide.md#setup")
    assert result == "guide.md#setup"
    assert "guide.md" in nav_parser.seen_items
    assert "guide.md#setup" not in nav_parser.seen_items


# https://github.com/oprypin/mkdocs-gen-files/blob/71a4825d5c/mkdocs_gen_files/editor.py#L16
def file_sort_key(f: File):
    parts = pathlib.PurePath(f.src_path).parts
    return tuple(
        chr(f.name != "index" if i == len(parts) - 1 else 2) + p for i, p in enumerate(parts)
    )
